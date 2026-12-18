const API = '';

const state = { user: null, csrf: null, currentRestaurantId: null };

async function api(path, opts = {}) {
    const headers = Object.assign({ 'Accept': 'application/json' }, opts.headers || {});
    if (opts.body && typeof opts.body !== 'string') {
        headers['Content-Type'] = 'application/json';
        opts.body = JSON.stringify(opts.body);
    }
    if (opts.method && opts.method !== 'GET' && state.csrf) {
        headers['X-CSRF-Token'] = state.csrf;
    }
    const res = await fetch(API + path, Object.assign({}, opts, { headers, credentials: 'same-origin' }));
    let data = null;
    const text = await res.text();
    if (text) {
        try { data = JSON.parse(text); } catch { data = { error: text }; }
    }
    if (!res.ok) {
        const msg = (data && (data.error || data.detail)) || `Ошибка ${res.status}`;
        throw new Error(typeof msg === 'string' ? msg : JSON.stringify(msg));
    }
    return data;
}

function showToast(msg) {
    const t = document.getElementById('toast');
    t.textContent = msg;
    t.hidden = false;
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => { t.hidden = true; }, 3000);
}

function showError(elId, msg) {
    const el = document.getElementById(elId);
    el.textContent = msg;
    el.hidden = !msg;
}

function clearChildren(el) { while (el.firstChild) el.removeChild(el.firstChild); }

async function loadMe() {
    try {
        const me = await api('/auth/me');
        state.user = me;
        state.csrf = await fetchCsrf();
    } catch {
        state.user = null;
        state.csrf = null;
    }
    renderAuth();
}

async function fetchCsrf() {
    try {
        const r = await api('/auth/csrf');
        return r.csrf_token;
    } catch { return null; }
}

function renderAuth() {
    const loginForm = document.getElementById('login-form');
    const userInfo = document.getElementById('user-info');
    const createForm = document.getElementById('restaurant-create-form');
    const reviewForm = document.getElementById('review-create-form');
    const editForm = document.getElementById('restaurant-edit-form');
    if (state.user) {
        loginForm.hidden = true;
        userInfo.hidden = false;
        document.getElementById('user-name').textContent = state.user.username;
        createForm.hidden = false;
        if (reviewForm) reviewForm.hidden = false;
    } else {
        loginForm.hidden = false;
        userInfo.hidden = true;
        createForm.hidden = true;
        if (reviewForm) reviewForm.hidden = true;
    }
    editForm.hidden = true;
}

document.getElementById('login-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const username = document.getElementById('login-username').value;
    const password = document.getElementById('login-password').value;
    try {
        const r = await api('/auth/session', { method: 'POST', body: { username, password } });
        state.user = r.user;
        state.csrf = r.csrf_token;
        renderAuth();
        showToast('Вход выполнен');
        await loadRestaurants();
    } catch (err) {
        showToast('Ошибка входа: ' + err.message);
    }
});

document.getElementById('register-btn').addEventListener('click', async () => {
    const username = document.getElementById('login-username').value.trim();
    const password = document.getElementById('login-password').value;
    if (!username || !password) { showToast('Введите логин и пароль'); return; }
    try {
        await api('/auth/register', { method: 'POST', body: { username, password } });
        showToast('Зарегистрирован. Теперь войдите.');
    } catch (err) {
        showToast('Ошибка регистрации: ' + err.message);
    }
});

document.getElementById('logout-btn').addEventListener('click', async () => {
    try { await api('/auth/session', { method: 'DELETE' }); } catch {}
    state.user = null; state.csrf = null;
    renderAuth();
    await loadRestaurants();
});

async function loadRestaurants() {
    showError('restaurants-error', '');
    try {
        const list = await api('/api/restaurants');
        renderRestaurants(list);
    } catch (err) {
        showError('restaurants-error', 'Не удалось загрузить: ' + err.message);
    }
}

function renderRestaurants(list) {
    const ul = document.getElementById('restaurants-list');
    clearChildren(ul);
    if (!list.length) {
        const li = document.createElement('li');
        li.textContent = 'Пока пусто';
        ul.appendChild(li);
        return;
    }
    for (const r of list) {
        const li = document.createElement('li');
        const info = document.createElement('span');
        info.textContent = `${r.title} — ${r.address} (${r.cuisine})`;
        info.style.cursor = 'pointer';
        info.addEventListener('click', () => openRestaurant(r.id));
        li.appendChild(info);

        const actions = document.createElement('span');
        const canEdit = state.user && (state.user.role === 'admin' || state.user.id === r.owner_id);
        if (canEdit) {
            const edit = document.createElement('button');
            edit.textContent = 'Редактировать';
            edit.addEventListener('click', (e) => { e.stopPropagation(); startEditRestaurant(r); });
            actions.appendChild(edit);

            const del = document.createElement('button');
            del.textContent = 'Удалить';
            del.addEventListener('click', (e) => { e.stopPropagation(); deleteRestaurant(r.id); });
            actions.appendChild(del);
        }
        li.appendChild(actions);
        ul.appendChild(li);
    }
}

// --- create ---
document.getElementById('restaurant-create-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const title = document.getElementById('r-title').value.trim();
    const address = document.getElementById('r-address').value.trim();
    const cuisine = document.getElementById('r-cuisine').value.trim();
    try {
        await api('/api/restaurants', { method: 'POST', body: { title, address, cuisine } });
        e.target.reset();
        showToast('Ресторан добавлен');
        await loadRestaurants();
    } catch (err) {
        showError('restaurants-error', err.message);
    }
});

// --- edit ---
function startEditRestaurant(r) {
    document.getElementById('edit-id').value = r.id;
    document.getElementById('edit-title').value = r.title;
    document.getElementById('edit-address').value = r.address;
    document.getElementById('edit-cuisine').value = r.cuisine;
    document.getElementById('restaurant-edit-form').hidden = false;
    document.getElementById('restaurant-create-form').hidden = true;
}

document.getElementById('edit-cancel').addEventListener('click', () => {
    document.getElementById('restaurant-edit-form').hidden = true;
    document.getElementById('restaurant-create-form').hidden = !state.user;
});

document.getElementById('restaurant-edit-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const id = document.getElementById('edit-id').value;
    const title = document.getElementById('edit-title').value.trim();
    const address = document.getElementById('edit-address').value.trim();
    const cuisine = document.getElementById('edit-cuisine').value.trim();
    try {
        await api(`/api/restaurants/${id}`, {
            method: 'PATCH',
            body: { title, address, cuisine }
        });
        document.getElementById('restaurant-edit-form').hidden = true;
        document.getElementById('restaurant-create-form').hidden = false;
        showToast('Сохранено');
        await loadRestaurants();
    } catch (err) {
        showError('restaurants-error', err.message);
    }
});

async function deleteRestaurant(id) {
    if (!confirm('Удалить ресторан?')) return;
    try {
        await api(`/api/restaurants/${id}`, { method: 'DELETE' });
        showToast('Удалён');
        await loadRestaurants();
    } catch (err) {
        showError('restaurants-error', err.message);
    }
}

// --- detail ---
async function openRestaurant(id) {
    try {
        const r = await api(`/api/restaurants/${id}`);
        state.currentRestaurantId = id;
        document.getElementById('detail-title').textContent = r.title;
        document.getElementById('detail-address').textContent = 'Адрес: ' + r.address;
        document.getElementById('detail-cuisine').textContent = 'Кухня: ' + r.cuisine;
        document.getElementById('restaurants-section').hidden = true;
        document.getElementById('restaurant-detail').hidden = false;
        await loadReviews(id);
        renderAuth();
    } catch (err) {
        showToast('Ошибка: ' + err.message);
    }
}

document.getElementById('detail-back').addEventListener('click', () => {
    document.getElementById('restaurant-detail').hidden = true;
    document.getElementById('restaurants-section').hidden = false;
    state.currentRestaurantId = null;
});

async function loadReviews(rid) {
    showError('reviews-error', '');
    try {
        const list = await api(`/api/restaurants/${rid}/reviews`);
        renderReviews(list);
    } catch (err) {
        showError('reviews-error', 'Не удалось загрузить отзывы: ' + err.message);
    }
}

function renderReviews(list) {
    const ul = document.getElementById('reviews-list');
    clearChildren(ul);
    if (!list.length) {
        const li = document.createElement('li');
        li.textContent = 'Отзывов пока нет';
        ul.appendChild(li);
        return;
    }
    for (const rv of list) {
        const li = document.createElement('li');
        const span = document.createElement('span');
        span.textContent = `${rv.author} (${rv.rating}/5): ${rv.text}`;
        li.appendChild(span);
        ul.appendChild(li);
    }
}

document.getElementById('review-create-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    if (!state.currentRestaurantId) return;
    const author = document.getElementById('rev-author').value.trim();
    const rating = parseInt(document.getElementById('rev-rating').value, 10);
    const text = document.getElementById('rev-text').value.trim();
    try {
        await api(`/api/restaurants/${state.currentRestaurantId}/reviews`, {
            method: 'POST', body: { author, rating, text }
        });
        e.target.reset();
        showToast('Отзыв добавлен');
        await loadReviews(state.currentRestaurantId);
    } catch (err) {
        showError('reviews-error', err.message);
    }
});

(async function init() {
    await loadMe();
    await loadRestaurants();
})();