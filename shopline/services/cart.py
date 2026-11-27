"""Session-backed cart: {product_id: qty}. Quantities are always clamped to live stock."""
from flask import session

from ..db import query

MAX_QTY = 20


def _raw():
    return session.setdefault('cart', {})


def count():
    return sum(_raw().values()) if session else 0


def add(product_id, qty=1):
    p = query('SELECT id, stock, active FROM products WHERE id = ?', (product_id,), one=True)
    if not p or not p['active']:
        return False, 'not_found'
    cart = _raw()
    key = str(product_id)
    wanted = min(cart.get(key, 0) + qty, MAX_QTY)
    if p['stock'] <= 0:
        return False, 'out_of_stock'
    cart[key] = min(wanted, p['stock'])
    session.modified = True
    return True, 'ok'


def set_qty(product_id, qty):
    cart = _raw()
    key = str(product_id)
    if qty <= 0:
        cart.pop(key, None)
    elif key in cart:
        p = query('SELECT stock FROM products WHERE id = ?', (product_id,), one=True)
        cart[key] = max(1, min(qty, MAX_QTY, p['stock'] if p else 1))
    session.modified = True


def clear():
    session.pop('cart', None)
    session.pop('coupon', None)
    session.modified = True


def lines():
    """Return (lines, notes). Drops items that disappeared and clamps to stock."""
    cart = _raw()
    out, notes = [], []
    for key, qty in list(cart.items()):
        p = query('SELECT * FROM products WHERE id = ? AND active = 1', (int(key),), one=True)
        if not p or p['stock'] <= 0:
            cart.pop(key)
            notes.append(('removed', int(key)))
            continue
        if qty > p['stock']:
            cart[key] = qty = p['stock']
            notes.append(('reduced', int(key)))
        out.append({'product': p, 'qty': qty, 'line_total': p['price'] * qty})
    session.modified = True
    return out, notes
