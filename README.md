<!--
  Это шаблон README проекта. После создания своего репозитория:
  1. Переименовать репозиторий в backend-<фамилия>-<тема>, например backend-ivanova-library.
  2. Заполнить разделы ниже под свою тему и удалить этот комментарий.
  Задания лаб лежат в папке docs/, начинать с docs/README.md.
-->

# backend-restaurants

Тема №5: **Отзывы о ресторанах**. Каталог ресторанов с оценками посетителей — для тех, кто выбирает, куда пойти поесть, и для владельцев заведений, которым важна обратная связь.

| | |
| --- | --- |
| Главная сущность | Ресторан (id, title, address, cuisine) |
| Связанная сущность (1:N) | Отзыв (лаба 2) |
| Фишка | ★ валидация + фильтр/пагинация, ★★ Swagger + логи запросов |
| Стек | Python 3.11, FastAPI, Uvicorn, хранение в памяти |

## Как запустить

```bash
git clone <url-репозитория>
cd backend-restaurants
python -m venv .venv
source .venv/bin/activate    #Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --port 8000 --reload
```

Сервис работает на `http://localhost:8000`. Swagger UI — http://localhost:8000/docs

# 1. база
createdb -U postgres restaurants    # или через psql / pgAdmin

# 2. .env
cp .env.example .env
# отредактировать DATABASE_URL под свой пароль

# 3. схема из репозитория
alembic upgrade head

# 4. (опционально) тестовые данные
python seeds.py

# 5. сервер
uvicorn main:app --port 8000 --reload

## Эндпоинты

| Метод | Путь | Что делает | Ответ |
| --- | --- | --- | --- |
| GET | `/health` | Проверка, что сервис жив | 200 `{"status":"ok"}` |
| POST | `/api/restaurants` | Создать | 201 и объект с `id`; 400 при ошибке |
| GET | `/api/restaurants` | Список | 200 |
| GET | `/api/restaurants/{id}` | Получить одну запись | 200; 404 |
| PATCH | `/api/restaurants/{id}` | Изменить | 200; 400; 404 |
| PUT | `/api/restaurants/{id}` | Заменить | 200; 400; 404 |
| DELETE | `/api/restaurants/{id}` | Удалить | 204; 404 |

## ER-диаграмма

<!-- С лабы 2. Блок mermaid GitHub рисует сам. -->

```mermaid
erDiagram
    restaurants ||--o{ reviews : "имеет"
    restaurants {
        int id PK
        varchar title
        varchar address
        varchar cuisine
    }
    reviews {
        int id PK
        int restaurant_id FK
        varchar author
        int rating
        varchar text
        timestamptz created_at
    }
```
## Валидация и правила

- `title`, `address`, `cuisine` — обязательные непустые строки.
- `author`, `text` — обязательные непустые строки; `rating` — целое 1..5.
- Ошибки валидации: `400` и `{"error": "...", "field": "..."}`.
- **Правило темы:** один автор оставляет только один отзыв на ресторан.
  При нарушении — `409` и объяснение. Гарантируется `UNIQUE (restaurant_id, author)` в БД; проверка и запись — в одной транзакции.

  ## Миграции и сиды

```bash
alembic revision --autogenerate -m "описание"   # новая миграция
alembic upgrade head                            # применить
alembic downgrade -1                            # откатить
python seeds.py                                 # тестовые данные (идемпотентно)
```

Схема создаётся только из репозитория (`alembic upgrade head`), руками в `psql` ничего не создаётся.

## Индекс и EXPLAIN

Функциональный индекс на `lower(title)` с `text_pattern_ops`, создан миграцией Alembic:

```python
Index(
    "ix_restaurants_title_lower",
    func.lower(Restaurant.title),
    postgresql_ops={"lower": "text_pattern_ops"},
)
```

Поиск префиксный: `GET /api/restaurants?q=restoran 99` → `WHERE lower(title) LIKE 'restoran 99%'`.

Запрос:

```sql
EXPLAIN ANALYZE SELECT * FROM restaurants WHERE lower(title) LIKE 'restoran 99%';
```

Вывод:

```
Bitmap Heap Scan on restaurants  (cost=4.63..26.60 rows=18 width=47) (actual time=0.041..0.076 rows=22 loops=1)
  Filter: (lower((title)::text) ~~ 'restoran 99%'::text)
  Heap Blocks: exact=4
  ->  Bitmap Index Scan on ix_restaurants_title_lower  (cost=0.00..4.63 rows=35 width=0) (actual time=0.027..0.027 rows=22 loops=1)
        Index Cond: ((lower((title)::text) ~>=~ 'restoran 99'::text) AND (lower((title)::text) ~<~ 'restoran 9:'::text))
Planning Time: 2.376 ms
Execution Time: 0.161 ms
```

База использует индекс `ix_restaurants_title_lower` (`Bitmap Index Scan` вместо `Seq Scan`).

## Правило 409

Один автор оставляет только один отзыв на ресторан. Проверка реализована ограничением БД:

```sql
UNIQUE (restaurant_id, author)
```

при попытке вставить дубль SQLAlchemy получает `IntegrityError`, транзакция откатывается, сервер возвращает:

```http
HTTP/1.1 409 Conflict
{"error": "этот автор уже оставлял отзыв на этот ресторан", "field": "author"}
```

Проверка и запись выполняются в одной транзакции (`flush` + `commit` в одном блоке с `try/except IntegrityError`).

## Статистика

`GET /api/restaurants/stats` — один агрегатный SQL, считает база:

```sql
SELECT restaurants.id, restaurants.title,
       COUNT(reviews.id) AS reviews_count,
       AVG(reviews.rating) AS avg_rating
FROM restaurants
LEFT JOIN reviews ON reviews.restaurant_id = restaurants.id
GROUP BY restaurants.id, restaurants.title
ORDER BY restaurants.id;
```

Пример ответа:

```json
[
  {"restaurant_id": 1, "title": "Пушкин", "reviews_count": 2, "avg_rating": 4.5},
  {"restaurant_id": 2, "title": "Марио",  "reviews_count": 1, "avg_rating": 5.0}
]
```


## Интерфейс

![Интерфейс](docs/screenshot.png)
![Интерфейс](docs/screenshot2.png)
![Интерфейс](docs/screenshot3.png)
![Интерфейс](docs/screenshot4.png)

Страница отдаётся бэкендом по `/` (`FileResponse` + `StaticFiles` для `/static`), поэтому фронт и API на одном origin — CORS не требуется. Формы логина, создания, редактирования и удаления скрыты, пока пользователь не вошёл.

### Вход и сессия

- `POST /auth/session` (`username`, `password`) ставит две cookie:
  - `session` — JWT, `HttpOnly`, `SameSite=Lax` (JS не видит токен);
  - `csrf_token` — случайный токен, **не** `HttpOnly` (JS читает и кладёт в заголовок `X-CSRF-Token`).
- Токен **не** хранится в `localStorage` (требование ★★).
- `DELETE /auth/session` — выход, cookie удаляются.

### CSRF

Мутирующие эндпоинты (`POST/PATCH/PUT/DELETE`) при наличии cookie `session` требуют заголовок `X-CSRF-Token`, равный cookie `csrf_token` (`app/csrf.py::check_csrf`). Запрос с cookie `session` без заголовка → `403`. Это защищает от CSRF, потому что чужой сайт не может прочитать `csrf_token` (same-origin policy) и подставить его в заголовок.

### XSS

Весь текст из БД (`title`, `address`, `cuisine`, `author`, `text`) выводится через `textContent` / `createElement`, без `innerHTML`. Строка `<img src=x onerror=alert(1)>` отображается как текст и не выполняется.

### Заголовки безопасности

- Все ответы: `X-Content-Type-Options: nosniff`.
- Страница `/` и `/static/*`: `Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'`.
- `script-src` без `'unsafe-inline'` — инлайн-скрипты запрещены; `app.js` подключается как `/static/app.js`.

## Docker и соседние сервисы

Проект поднимается одной командой `docker compose up`: бэкенд, база, страница, второй сервис `reports`, Redis и Nginx. У бэкенда свой `Dockerfile`, данные базы — в именованном volume `pgdata`, настройки — из `.env`, в репозитории `.env.example`. Второй сервис работает в отдельном контейнере, основной обращается к нему по HTTP по имени сервиса. Если второй сервис недоступен, основной отвечает `503`. Каждый запрос пишет строку лога в stdout.

| | |
| --- | --- |
| Сервисы compose | `db`, `backend`, `reports`, `redis`, `notifier`, `nginx` |
| Второй сервис | `reports` — `POST /report`, отдельный контейнер |
| Брокер | Redis Streams `restaurant_events`, получатель `notifier` |
| Кэш | Redis, `/api/restaurants/stats`, заголовок `X-Cache` |
| Прокси | Nginx на `http://localhost:8080` |
| CI | `.github/workflows/ci.yml`, `.github/workflows/backcheck.yml` |

### Как запустить

```bash
# 1. .env
cp .env.example .env
# заполнить POSTGRES_PASSWORD, SECRET_KEY

# 2. собрать и поднять
docker compose build
docker compose up -d

# 3. проверить
curl http://localhost:8000/health
curl http://localhost:8080/health
```

Сайт: `http://localhost:8000/` напрямую или `http://localhost:8080/` через Nginx. Swagger UI — `http://localhost:8000/docs`. Backend при старте выполняет `alembic upgrade head && python seeds.py`, поэтому схема и админ создаются автоматически.

Остановка:

```bash
docker compose down        # volume pgdata сохраняется
docker compose down -v     # удалить и volume (данные пропадут)
```

### Dockerfile

```dockerfile
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends gcc libpq-dev curl
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

`COPY requirements.txt` идёт до `COPY . .` — слой с зависимостями кэшируется. `PYTHONUNBUFFERED=1` — `print` из middleware сразу идёт в stdout контейнера. Аналогичные Dockerfile есть у `reports/` и `notifier/`.

### docker-compose.yml

- `db` — `postgres:16-alpine`, volume `pgdata:/var/lib/postgresql/data`, healthcheck `pg_isready`.
- `backend` — `build: .`, `env_file: .env`, `DATABASE_URL` указывает на `db`, `REPORTS_URL=http://reports:8001`, `REDIS_URL=redis://redis:6379/0`; `depends_on`: `db` (healthy), `reports`, `redis`; `command` — миграции, сиды, uvicorn.
- `reports` — `build: ./reports`, порт `8001`.
- `redis` — `redis:7-alpine`, порт `6379`.
- `notifier` — `build: ./notifier`, `REDIS_URL`, `depends_on: redis`.
- `nginx` — `nginx:1.27-alpine`, монтирует `nginx/nginx.conf`, порт `8080:80`.

Контейнеры видят друг друга по именам сервисов в сети compose: `db:5432`, `reports:8001`, `redis:6379`, `backend:8000`.

### Второй сервис и 503

`app/services/reports_client.py`:

```python
REPORTS_URL = os.getenv("REPORTS_URL", "http://reports:8001")

def notify_report(restaurant_id: int) -> None:
    last_exc = None
    for attempt in range(10):
        try:
            r = httpx.post(f"{REPORTS_URL}/report", json={"restaurant_id": restaurant_id}, timeout=2.0)
            r.raise_for_status()
            return
        except Exception as exc:
            last_exc = exc
            time.sleep(0.5)
    raise ReportsUnavailable(str(last_exc)) from last_exc
```

Ретраи (10 × 0.5 с) покрывают старт `reports` после `docker compose start reports`. Если сервис реально лежит — `ReportsUnavailable`.

`app/routers/restaurants.py`, `create_restaurant`:

```python
try:
    notify_report(r.id)
except ReportsUnavailable:
    raise HTTPException(status_code=503, detail="reports service unavailable")
```

`503` — «сервис временно недоступен»: второй сервис — внешняя зависимость, её падение не внутренняя ошибка backend.

### Брокер: Redis Streams

`app/events.py` — публикация:

```python
STREAM = "restaurant_events"

def publish_restaurant_created(restaurant_id: int, title: str) -> None:
    payload = json.dumps({"event": "restaurant_created", "restaurant_id": restaurant_id, "title": title})
    _client.xadd(STREAM, {"payload": payload})
```

`notifier/main.py` — чтение:

```python
client.xgroup_create(STREAM, GROUP, id="$", mkstream=True)
entries = client.xreadgroup(GROUP, CONSUMER, {STREAM: ">"}, count=10, block=5000)
...
print(f"NOTIFY restaurant_created id={rid} title={title}", flush=True)
client.xack(STREAM, GROUP, msg_id)
```

Почему Streams, а не pub/sub: `PUBLISH` теряет сообщение, если подписчика нет; `XADD` хранит его в стриме до `XACK`. Событие, отправленное при остановленном `notifier`, доставляется после `docker compose start notifier` — это и проверяет чекер (★★.2).

### Кэш статистики

`app/cache.py` — `get_json` / `set_json` / `invalidate_stats` в Redis. `/api/restaurants/stats`:

```python
cached = get_json("stats:restaurants")
if cached is not None:
    response.headers["X-Cache"] = "HIT"
    return cached
...
set_json("stats:restaurants", result, ttl=60)
response.headers["X-Cache"] = "MISS"
```

После создания/изменения/удаления ресторана или отзыва вызывается `invalidate_stats()` → следующий запрос снова `MISS` с свежими данными.

### Nginx

`nginx/nginx.conf`: `location /`, `/api/`, `/auth/`, `/static/`, `/health` → `proxy_pass http://backend:8000`. Единая точка входа `http://localhost:8080`: страница и API на одном origin.

### Логи

`main.py`, middleware `log_requests`:

```python
print(f"{request.method} {request.url.path} {response.status_code} {elapsed:.1f}ms")
```

Строка видна в `docker compose logs backend`. Аналогично `reports` пишет `REPORT ...`, `notifier` — `NOTIFY ...`.

### CI

- `.github/workflows/backcheck.yml` — обязательный workflow чекера.
- `.github/workflows/ci.yml` — свой CI: сервис Postgres, `alembic upgrade head`, `python seeds.py`, `pytest -q`; тесты в `tests/test_api.py` (health, 401 без авторизации, 404).

### Проверка чекером

```bash
pip install "git+https://github.com/bozhedom/backcheck.git"
backcheck --lab 5 --stars
```

Перед прогоном Docker Desktop запущен, `docker compose up -d` работает. Чекер сам остановит `reports` и `notifier`, проверит 503 и доставку события по `second_service` и `broker` из `contract.json`.
