import csv
import io
from datetime import date

from flask import Blueprint, render_template, request, redirect, url_for, abort, Response, flash

from ..db import get_db, query
from ..services import orders as orders_svc
from ..services.auth import admin_required

bp = Blueprint('admin', __name__)


@bp.before_request
@admin_required
def _guard():
    return None


@bp.route('/')
def dashboard():
    revenue = query("SELECT COALESCE(SUM(total), 0) AS s, COUNT(*) AS n FROM orders WHERE status != 'cancelled'", one=True)
    by_status = {r['status']: r['n'] for r in query('SELECT status, COUNT(*) AS n FROM orders GROUP BY status')}
    low = query('SELECT id, sku, name_en, name_ar, stock FROM products WHERE active = 1 AND stock <= 5 ORDER BY stock, id LIMIT 8')
    top = query("""SELECT oi.name_en, oi.name_ar, SUM(oi.qty) AS units, SUM(oi.qty * oi.unit_price) AS sales
                   FROM order_items oi JOIN orders o ON o.id = oi.order_id WHERE o.status != 'cancelled'
                   GROUP BY oi.sku ORDER BY units DESC LIMIT 5""")
    daily = query("""SELECT substr(created_at, 1, 10) AS day, SUM(total) AS total FROM orders WHERE status != 'cancelled'
                     GROUP BY day ORDER BY day DESC LIMIT 14""")[::-1]
    return render_template('admin/dashboard.html', revenue=revenue, by_status=by_status, low=low, top=top, daily=daily)


# ---- products ----
def _product_form(form):
    errors, data = {}, {}
    for f in ('sku', 'name_en', 'name_ar', 'desc_en', 'desc_ar'):
        data[f] = (form.get(f) or '').strip()
    for f in ('sku', 'name_en', 'name_ar'):
        if not data[f]:
            errors[f] = 'required'
    try:
        price = round(float(form.get('price', '')) * 100)
        if price < 0:
            raise ValueError
        data['price'] = price
    except ValueError:
        errors['price'] = 'invalid'
    try:
        stock = int(form.get('stock', ''))
        if stock < 0:
            raise ValueError
        data['stock'] = stock
    except ValueError:
        errors['stock'] = 'invalid'
    data['category_id'] = form.get('category_id', type=int)
    data['hue'] = max(0, min(359, form.get('hue', 220, type=int) or 0))
    data['active'] = 1 if form.get('active') else 0
    return data, errors


@bp.route('/products')
def products():
    rows = query('SELECT p.*, c.name_en AS cat FROM products p LEFT JOIN categories c ON c.id = p.category_id ORDER BY p.id DESC')
    return render_template('admin/products.html', products=rows)


@bp.route('/products/new', methods=['GET', 'POST'])
@bp.route('/products/<int:pid>', methods=['GET', 'POST'])
def product_edit(pid=None):
    p = query('SELECT * FROM products WHERE id = ?', (pid,), one=True) if pid else None
    if pid and not p:
        abort(404)
    errors, form = {}, dict(p) if p else {'active': 1, 'hue': 220, 'stock': 0, 'price': 0}
    if request.method == 'POST':
        data, errors = _product_form(request.form)
        form = {**data, 'price': data.get('price', 0)}
        if not errors and query('SELECT 1 FROM products WHERE sku = ? AND id != ?', (data['sku'], pid or 0), one=True):
            errors['sku'] = 'taken'
        if not errors:
            db = get_db()
            cols = ('category_id', 'sku', 'name_en', 'name_ar', 'desc_en', 'desc_ar', 'price', 'stock', 'active', 'hue')
            if p:
                db.execute(f"UPDATE products SET {', '.join(c + ' = ?' for c in cols)} WHERE id = ?", [data[c] for c in cols] + [pid])
            else:
                db.execute(f"INSERT INTO products ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", [data[c] for c in cols])
            db.commit()
            return redirect(url_for('admin.products'))
    return render_template('admin/product_form.html', p=p, form=form, errors=errors, cats=query('SELECT * FROM categories ORDER BY id'))


# ---- orders ----
@bp.route('/orders')
def orders():
    status = request.args.get('status') or ''
    if status:
        rows = query('SELECT * FROM orders WHERE status = ? ORDER BY id DESC', (status,))
    else:
        rows = query('SELECT * FROM orders ORDER BY id DESC')
    return render_template('admin/orders.html', orders=rows, status=status)


@bp.route('/orders/<int:oid>', methods=['GET', 'POST'])
def order_detail(oid):
    o = query('SELECT * FROM orders WHERE id = ?', (oid,), one=True)
    if not o:
        abort(404)
    error = None
    if request.method == 'POST':
        try:
            orders_svc.change_status(oid, request.form.get('status', ''))
            return redirect(url_for('admin.order_detail', oid=oid))
        except orders_svc.OrderError as e:
            error = e.code
            o = query('SELECT * FROM orders WHERE id = ?', (oid,), one=True)
    return render_template('admin/order.html', o=o, items=orders_svc.items_for(oid), next_states=sorted(orders_svc.TRANSITIONS[o['status']]), error=error)


def _csv_safe(v):
    s = '' if v is None else str(v)
    return "'" + s if s[:1] in ('=', '+', '-', '@', '\t', '\r') else s


@bp.route('/orders.csv')
def orders_csv():
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(['number', 'created_at', 'status', 'customer', 'email', 'governorate', 'payment', 'subtotal', 'discount', 'shipping', 'tax', 'total', 'coupon'])
    for o in query('SELECT * FROM orders ORDER BY id'):
        w.writerow([_csv_safe(o[k]) for k in ('number', 'created_at', 'status', 'customer_name', 'email', 'governorate', 'payment_method')] +
                   [f"{o[k] / 100:.2f}" for k in ('subtotal', 'discount', 'shipping', 'tax', 'total')] + [_csv_safe(o['coupon_code'])])
    return Response(buf.getvalue(), mimetype='text/csv', headers={'Content-Disposition': 'attachment; filename=orders.csv'})


# ---- coupons ----
@bp.route('/coupons', methods=['GET', 'POST'])
def coupons():
    error = None
    if request.method == 'POST':
        action = request.form.get('action')
        db = get_db()
        if action == 'toggle':
            db.execute('UPDATE coupons SET active = 1 - active WHERE id = ?', (request.form.get('id', type=int),))
            db.commit()
        else:
            code = (request.form.get('code') or '').strip().upper()
            kind = request.form.get('kind')
            value = request.form.get('value', type=int)
            min_sub = int(float(request.form.get('min_subtotal') or 0) * 100)
            max_uses = request.form.get('max_uses', type=int)
            expires = (request.form.get('expires_on') or '').strip() or None
            try:
                if expires:
                    date.fromisoformat(expires)
            except ValueError:
                error = 'invalid_date'
            if not error:
                if not code or kind not in ('percent', 'fixed') or not value or value <= 0 or (kind == 'percent' and value > 100):
                    error = 'invalid'
                elif query('SELECT 1 FROM coupons WHERE code = ?', (code,), one=True):
                    error = 'taken'
            if not error:
                stored = value * 100 if kind == 'fixed' else value
                db.execute('INSERT INTO coupons (code, kind, value, min_subtotal, max_uses, expires_on) VALUES (?,?,?,?,?,?)',
                           (code, kind, stored, min_sub, max_uses, expires))
                db.commit()
                return redirect(url_for('admin.coupons'))
    return render_template('admin/coupons.html', coupons=query('SELECT * FROM coupons ORDER BY id DESC'), error=error)
