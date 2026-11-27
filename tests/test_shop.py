from conftest import sku_id, GOOD
from shopline.db import query


def test_catalog_search_filter_sort_and_pagination(client):
    assert b'Wireless Earbuds' in client.get('/?cat=electronics').data
    r = client.get('/?q=keyboard')
    assert b'Mechanical Keyboard' in r.data and b'Wireless Earbuds' not in r.data
    assert b'Hardcover Notebook' in client.get('/?cat=books').data
    page2 = client.get('/?page=2')
    assert page2.status_code == 200 and b'Page 2' in page2.data
    from shopline.db import query
    with client.app.app_context():
        cheapest = query('SELECT name_en FROM products WHERE active = 1 ORDER BY price, id', one=True)['name_en']
        priciest = query('SELECT name_en FROM products WHERE active = 1 ORDER BY price DESC, id', one=True)['name_en']
    assert cheapest in client.get('/?sort=price_low').data.decode()
    assert priciest in client.get('/?sort=price_high').data.decode()
    assert priciest not in client.get('/?sort=price_low').data.decode()
    assert b'No products found' in client.get('/?q=zzzzzz').data


def test_arabic_switch_sets_rtl_and_arabic_names(client):
    client.get('/lang/ar')
    html = client.get('/?cat=electronics').data.decode()
    assert 'dir="rtl"' in html and 'سماعات لاسلكية' in html and 'أضف إلى السلة' in html


def test_product_page_and_404(client, app):
    assert client.get(f"/p/{sku_id(app, 'EL-001')}").status_code == 200
    assert client.get('/p/9999').status_code == 404
    assert client.get('/img/1.svg').mimetype == 'image/svg+xml'


def test_cart_add_update_remove_and_stock_clamp(client, app):
    pid = sku_id(app, 'EL-005')  # stock 3
    client.post(f'/cart/add/{pid}', {'qty': 10})
    assert b'value="3"' in client.get('/cart').data
    client.post(f'/cart/set/{pid}', {'qty': 2})
    assert b'value="2"' in client.get('/cart').data
    client.post(f'/cart/set/{pid}', {'qty': 0})
    assert b'Your cart is empty' in client.get('/cart').data


def test_out_of_stock_cannot_be_added(client, app):
    client.post(f"/cart/add/{sku_id(app, 'FS-003')}", {'qty': 1})
    assert b'Your cart is empty' in client.get('/cart').data


def test_csrf_is_enforced(app):
    c = app.test_client()
    assert c.post('/cart/add/1', data={'qty': 1}).status_code == 400
    assert c.post('/cart/add/1', data={'qty': 1, '_csrf': 'wrong'}).status_code == 400


def test_coupon_flow_in_cart(client, app):
    client.post(f"/cart/add/{sku_id(app, 'HM-002')}", {'qty': 1})
    client.post('/cart/coupon', {'code': 'welcome10'})
    assert b'WELCOME10' in client.get('/cart').data
    client.post('/cart/coupon', {'code': 'OLDDEAL'})
    assert b'expired' in client.get('/cart').data
    client.post('/cart/coupon', {'code': 'SAVE200'})
    assert b'minimum' in client.get('/cart').data  # 499 EGP is below the 1,000 EGP minimum


def test_checkout_validation_errors(client, app):
    client.post(f"/cart/add/{sku_id(app, 'BK-001')}", {'qty': 1})
    r = client.post('/checkout', {**GOOD, 'phone': '123', 'email': 'nope', 'name': ''})
    html = r.data.decode()
    assert r.status_code == 200 and html.count('This field is required') >= 1 and 'This value is not valid' in html
    with app.app_context():
        assert query('SELECT COUNT(*) AS n FROM orders', one=True)['n'] == 0


def test_full_checkout_decrements_stock_and_snapshots_prices(client, app):
    pid = sku_id(app, 'EL-003')
    client.post(f'/cart/add/{pid}', {'qty': 2})
    client.post('/cart/coupon', {'code': 'WELCOME10'})
    r = client.post('/checkout', GOOD)
    assert r.status_code == 302 and '/order/SL-' in r.headers['Location']
    with app.app_context():
        assert query('SELECT stock FROM products WHERE id = ?', (pid,), one=True)['stock'] == 58
        o = query('SELECT * FROM orders', one=True)
        assert o['subtotal'] == 149800 and o['discount'] == 14980 and o['coupon_code'] == 'WELCOME10'
        assert o['total'] == o['subtotal'] - o['discount'] + o['shipping'] + o['tax']
        assert query('SELECT used FROM coupons WHERE code = ?', ('WELCOME10',), one=True)['used'] == 1
        # later price changes must not alter the stored order lines
        item = query('SELECT unit_price FROM order_items', one=True)
        assert item['unit_price'] == 74900
    assert b'Order number' in client.get(r.headers['Location']).data
    assert b'Your cart is empty' in client.get('/cart').data


def test_cart_clamps_to_live_stock_before_checkout(client, app):
    pid = sku_id(app, 'EL-005')  # stock 3
    client.post(f'/cart/add/{pid}', {'qty': 3})
    with app.app_context():
        from shopline.db import get_db
        get_db().execute('UPDATE products SET stock = 1 WHERE id = ?', (pid,)); get_db().commit()
    assert client.post('/checkout', GOOD).status_code == 302
    with app.app_context():
        assert query('SELECT stock FROM products WHERE id = ?', (pid,), one=True)['stock'] == 0
        assert query('SELECT SUM(qty) AS n FROM order_items', one=True)['n'] == 1


def test_place_order_refuses_to_oversell(app):
    from shopline.services import orders
    pid = sku_id(app, 'EL-005')
    with app.test_request_context():
        import pytest
        from shopline.db import query as q
        p = q('SELECT * FROM products WHERE id = ?', (pid,), one=True)
        with pytest.raises(orders.OrderError):
            orders.place_order([{'product': p, 'qty': 99}], {**GOOD}, None, None, 14, 150000)
        assert q('SELECT stock FROM products WHERE id = ?', (pid,), one=True)['stock'] == 3


def test_order_failure_rolls_back_stock(client, app):
    a, b = sku_id(app, 'EL-001'), sku_id(app, 'EL-005')
    client.post(f'/cart/add/{a}', {'qty': 1}); client.post(f'/cart/add/{b}', {'qty': 2})
    client.get('/cart')
    client.post('/cart/coupon', {'code': 'SAVE200'})  # needs 1,000 EGP; cart is 2,298 EGP so valid
    with app.app_context():
        from shopline.services import orders
        from shopline.db import get_db
        from shopline.services.cart import lines
    # force a coupon failure inside the transaction by exhausting the coupon after it was applied in the cart
    with app.app_context():
        get_db().execute("UPDATE coupons SET max_uses = 1, used = 1 WHERE code = 'SAVE200'"); get_db().commit()
    r = client.post('/checkout', GOOD)
    with app.app_context():
        assert query('SELECT stock FROM products WHERE id = ?', (a,), one=True)['stock'] == 40
        assert query('SELECT stock FROM products WHERE id = ?', (b,), one=True)['stock'] == 3
        assert query('SELECT COUNT(*) AS n FROM orders', one=True)['n'] == 0


def test_tracking_requires_matching_email(client, app):
    client.post(f"/cart/add/{sku_id(app, 'BK-002')}", {'qty': 1})
    number = client.post('/checkout', GOOD).headers['Location'].rsplit('/', 1)[1]
    assert number in client.post('/track', {'number': number, 'email': 'MONA@example.com'}).data.decode()
    assert b'No matching order' in client.post('/track', {'number': number, 'email': 'other@example.com'}).data


def test_confirmation_page_is_private(client, app):
    client.post(f"/cart/add/{sku_id(app, 'BK-002')}", {'qty': 1})
    loc = client.post('/checkout', GOOD).headers['Location']
    assert client.get(loc).status_code == 200
    from conftest import Client
    assert Client(app).get(loc).status_code == 404
