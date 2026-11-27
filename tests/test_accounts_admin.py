from conftest import Client, GOOD, sku_id
from shopline.db import query


def test_register_login_logout(client, app):
    assert b'Use at least 8' in client.post('/register', {'name': 'Sam', 'email': 'sam@example.com', 'password': 'short'}).data
    assert client.post('/register', {'name': 'Sam', 'email': 'sam@example.com', 'password': 'longenough1'}).status_code == 302
    assert b'Sam' in client.get('/').data
    client.post('/logout')
    assert b'Sign in' in client.get('/').data
    assert b'Already in use' in client.post('/register', {'name': 'Sam', 'email': 'SAM@example.com', 'password': 'longenough1'}).data
    assert b'Wrong email or password' in client.login('sam@example.com', 'bad').data
    assert client.login('sam@example.com', 'longenough1').status_code == 302


def test_login_redirect_blocks_open_redirects(client):
    r = client.post('/login?next=//evil.example', {'email': 'customer@shopline.test', 'password': 'shop12345'})
    assert r.headers['Location'] == '/'
    r = client.post('/login?next=/account', {'email': 'customer@shopline.test', 'password': 'shop12345'})
    assert r.headers['Location'] == '/account'


def test_account_requires_login_and_lists_own_orders(app):
    c = Client(app)
    assert c.get('/account').status_code == 302
    c.login('customer@shopline.test', 'shop12345')
    c.post(f"/cart/add/{sku_id(app, 'BK-001')}", {'qty': 1})
    c.post('/checkout', GOOD)
    assert b'SL-' in c.get('/account').data
    other = Client(app); other.login('admin@shopline.test', 'admin12345')
    assert b'SL-' not in other.get('/account').data


def test_admin_pages_are_protected(client, app):
    assert client.get('/admin/').status_code == 302
    client.login('customer@shopline.test', 'shop12345')
    for u in ['/admin/', '/admin/products', '/admin/orders', '/admin/coupons', '/admin/orders.csv']:
        assert client.get(u).status_code == 403, u


def test_dashboard_and_product_crud(admin, app):
    assert admin.get('/admin/').status_code == 200
    r = admin.post('/admin/products/new', {'sku': 'NEW-1', 'name_en': 'Lamp', 'name_ar': 'مصباح', 'price': '199.50', 'stock': '4', 'category_id': '2', 'hue': '100', 'active': 'on'})
    assert r.status_code == 302
    with app.app_context():
        p = query('SELECT * FROM products WHERE sku = ?', ('NEW-1',), one=True)
        assert p['price'] == 19950 and p['stock'] == 4
    bad = admin.post('/admin/products/new', {'sku': 'NEW-1', 'name_en': 'x', 'name_ar': 'x', 'price': 'abc', 'stock': '-1'})
    assert b'not valid' in bad.data
    dup = admin.post('/admin/products/new', {'sku': 'NEW-1', 'name_en': 'x', 'name_ar': 'x', 'price': '1', 'stock': '1'})
    assert b'Already in use' in dup.data
    assert admin.post(f"/admin/products/{p['id']}", {'sku': 'NEW-1', 'name_en': 'Lamp', 'name_ar': 'مصباح', 'price': '10', 'stock': '9', 'category_id': '2'}).status_code == 302
    with app.app_context():
        q = query('SELECT price, stock, active FROM products WHERE id = ?', (p['id'],), one=True)
        assert (q['price'], q['stock'], q['active']) == (1000, 9, 0)


def _order(app, qty=2):
    c = Client(app)
    c.post(f"/cart/add/{sku_id(app, 'EL-005')}", {'qty': qty})
    return c.post('/checkout', GOOD).headers['Location'].rsplit('/', 1)[1]


def test_order_status_machine_and_restock_on_cancel(admin, app):
    number = _order(app, 2)
    with app.app_context():
        o = query('SELECT id FROM orders WHERE number = ?', (number,), one=True)
        assert query('SELECT stock FROM products WHERE sku = ?', ('EL-005',), one=True)['stock'] == 1
    url = f"/admin/orders/{o['id']}"
    assert b'not allowed' in admin.post(url, {'status': 'delivered'}).data
    assert admin.post(url, {'status': 'paid'}).status_code == 302
    assert admin.post(url, {'status': 'cancelled'}).status_code == 302
    with app.app_context():
        assert query('SELECT stock FROM products WHERE sku = ?', ('EL-005',), one=True)['stock'] == 3
        assert query('SELECT status FROM orders WHERE id = ?', (o['id'],), one=True)['status'] == 'cancelled'
    assert b'not allowed' in admin.post(url, {'status': 'paid'}).data  # terminal state


def test_cancel_releases_coupon_use(admin, app):
    c = Client(app)
    c.post(f"/cart/add/{sku_id(app, 'HM-003')}", {'qty': 1})
    c.post('/cart/coupon', {'code': 'SAVE200'})
    number = c.post('/checkout', GOOD).headers['Location'].rsplit('/', 1)[1]
    with app.app_context():
        assert query('SELECT used FROM coupons WHERE code = ?', ('SAVE200',), one=True)['used'] == 1
        oid = query('SELECT id FROM orders WHERE number = ?', (number,), one=True)['id']
    admin.post(f'/admin/orders/{oid}', {'status': 'cancelled'})
    with app.app_context():
        assert query('SELECT used FROM coupons WHERE code = ?', ('SAVE200',), one=True)['used'] == 0


def test_orders_csv_export_neutralises_formulas(admin, app):
    c = Client(app)
    c.post(f"/cart/add/{sku_id(app, 'BK-001')}", {'qty': 1})
    c.post('/checkout', {**GOOD, 'name': '=cmd|calc'})
    r = admin.get('/admin/orders.csv')
    assert r.mimetype == 'text/csv'
    text = r.data.decode()
    assert "'=cmd|calc" in text and text.splitlines()[0].startswith('number,created_at')


def test_coupon_admin(admin, app):
    assert b'WELCOME10' in admin.get('/admin/coupons').data
    assert admin.post('/admin/coupons', {'action': 'create', 'code': 'x5', 'kind': 'percent', 'value': '5'}).status_code == 302
    assert b'already' in admin.post('/admin/coupons', {'action': 'create', 'code': 'X5', 'kind': 'percent', 'value': '5'}).data.lower()
    assert b'not valid' in admin.post('/admin/coupons', {'action': 'create', 'code': 'big', 'kind': 'percent', 'value': '150'}).data
    with app.app_context():
        cid = query('SELECT id FROM coupons WHERE code = ?', ('X5',), one=True)['id']
    admin.post('/admin/coupons', {'action': 'toggle', 'id': cid})
    with app.app_context():
        assert query('SELECT active FROM coupons WHERE id = ?', (cid,), one=True)['active'] == 0
