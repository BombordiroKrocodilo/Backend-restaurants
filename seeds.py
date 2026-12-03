from app.db import SessionLocal
from app.config import ADMIN_USERNAME, ADMIN_PASSWORD
from app.security import hash_password
from app.models import User, Restaurant, Review


def seed():
    db = SessionLocal()
    try:
        admin = db.query(User).filter_by(username=ADMIN_USERNAME).first()
        if admin is None:
            admin = User(
                username=ADMIN_USERNAME,
                password_hash=hash_password(ADMIN_PASSWORD),
                role="admin",
            )
            db.add(admin)
            db.commit()
            db.refresh(admin)
            print(f"Админ '{ADMIN_USERNAME}' создан (id={admin.id}).")
        else:
            print(f"Админ '{ADMIN_USERNAME}' уже есть (id={admin.id}).")

        if db.query(Restaurant).count() > 0:
            print("База не пустая — сиды ресторанов пропущены.")
            return

        r1 = Restaurant(title="Пушкин", address="Тверская 1", cuisine="русская", owner_id=admin.id)
        r2 = Restaurant(title="Марио", address="Арбат 10", cuisine="итальянская", owner_id=admin.id)
        r3 = Restaurant(title="Токио", address="Ленинский 20", cuisine="японская", owner_id=admin.id)
        db.add_all([r1, r2, r3])
        db.flush()

        db.add_all([
            Review(restaurant_id=r1.id, owner_id=admin.id, author="Иванов", rating=5, text="Отлично!"),
            Review(restaurant_id=r1.id, owner_id=admin.id, author="Петров", rating=4, text="Хорошо"),
            Review(restaurant_id=r2.id, owner_id=admin.id, author="Сидоров", rating=5, text="Паста супер"),
        ])
        db.commit()
        print("Сиды загружены: 3 ресторана, 3 отзыва.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()