import re
import secrets

from ..db import get_db, query
from . import pricing

TRANSITIONS = {
    'pending': {'paid', 'cancelled'},
    'paid': {'shipped', 'cancelled'},
    'shipped': {'delivered'},
    'delivered': set(),
    'cancelled': set(),
}
PAYMENT_METHODS = ('cod', 'transfer')


class OrderError(ValueError):
    def __init__(self, code, detail=None):
        super().__init__(code)
        self.code = code
        self.detail = detail


def validate_customer(form):
    data = {k: (form.get(k) or '').strip() for k in ('name', 'email', 'phone', 'governorate', 'address', 'payment_method')}
    errors = {}
    if len(data['name']) < 2:
        errors['name'] = 'required'
    if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', data['email']):
        errors['email'] = 'invalid'
    if not re.fullmatch(r'01[0125]\d{8}', re.sub(r'[\s-]', '', data['phone'])):
        errors['phone'] = 'invalid'  # Egyptian mobile numbers
    data['phone'] = re.sub(r'[\s-]', '', data['phone'])
    from ..i18n import GOVERNORATES
    if data['governorate'] not in GOVERNORATES:
        errors['governorate'] = 'invalid'
    if len(data['address']) < 8:
        errors['address'] = 'required'
    if data['payment_method'] not in PAYMENT_METHODS:
        errors['payment_method'] = 'invalid'
    return data, errors


def new_number():
    return 'SL-' + secrets.token_hex(3).upper()


def place_order(lines, customer, coupon_code, user_id, tax_rate, free_over):
    """Create an order atomically: re-check stock and coupon inside one transaction."""
    if not lines:
        raise OrderError('empty_cart')
    conn = get_db()
    try:
        conn.execute('BEGIN IMMEDIATE')
        subtotal = 0
        snapshot = []
        for ln in lines:
            p = conn.execute('SELECT * FROM products WHERE id = ? AND active = 1', (ln['product']['id'],)).fetchone()
            if not p or p['stock'] < ln['qty']:
                raise OrderError('insufficient_stock', ln['product']['sku'])
            conn.execute('UPDATE products SET stock = stock - ? WHERE id = ?', (ln['qty'], p['id']))
            subtotal += p['price'] * ln['qty']
            snapshot.append((p, ln['qty']))
        coupon = None
        if coupon_code:
            coupon = conn.execute('SELECT * FROM coupons WHERE code = ?', (coupon_code,)).fetchone()
            try:
                pricing.validate_coupon(coupon, subtotal)
            except pricing.CouponError as e:
                raise OrderError('coupon_' + str(e))
            conn.execute('UPDATE coupons SET used = used + 1 WHERE id = ?', (coupon['id'],))
        totals = pricing.compute_totals(subtotal, coupon, customer['governorate'], tax_rate, free_over)
        number = new_number()
        cur = conn.execute(
            """INSERT INTO orders (number, user_id, email, customer_name, phone, governorate, address, payment_method,
                                   subtotal, discount, shipping, tax, total, coupon_code)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (number, user_id, customer['email'].lower(), customer['name'], customer['phone'], customer['governorate'],
             customer['address'], customer['payment_method'], totals['subtotal'], totals['discount'], totals['shipping'],
             totals['tax'], totals['total'], coupon['code'] if coupon else None))
        oid = cur.lastrowid
        for p, qty in snapshot:
            conn.execute(
                'INSERT INTO order_items (order_id, product_id, sku, name_en, name_ar, unit_price, qty) VALUES (?,?,?,?,?,?,?)',
                (oid, p['id'], p['sku'], p['name_en'], p['name_ar'], p['price'], qty))
        conn.commit()
        return oid, number
    except Exception:
        conn.rollback()
        raise


def change_status(order_id, new_status):
    """Apply a status change, restocking items when an order is cancelled."""
    conn = get_db()
    try:
        conn.execute('BEGIN IMMEDIATE')
        o = conn.execute('SELECT * FROM orders WHERE id = ?', (order_id,)).fetchone()
        if not o:
            raise OrderError('not_found')
        if new_status not in TRANSITIONS.get(o['status'], set()):
            raise OrderError('bad_transition', f"{o['status']}->{new_status}")
        if new_status == 'cancelled':
            for it in conn.execute('SELECT product_id, qty FROM order_items WHERE order_id = ?', (order_id,)).fetchall():
                conn.execute('UPDATE products SET stock = stock + ? WHERE id = ?', (it['qty'], it['product_id']))
            if o['coupon_code']:
                conn.execute('UPDATE coupons SET used = MAX(used - 1, 0) WHERE code = ?', (o['coupon_code'],))
        conn.execute('UPDATE orders SET status = ? WHERE id = ?', (new_status, order_id))
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def items_for(order_id):
    return query('SELECT * FROM order_items WHERE order_id = ? ORDER BY id', (order_id,))
