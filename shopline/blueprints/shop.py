from flask import Blueprint, render_template, request, redirect, url_for, session, current_app, abort, flash, Response, g

from ..db import query
from ..services import cart as cartsvc, pricing, orders as orders_svc
from ..services.auth import load_user

bp = Blueprint('shop', __name__)

SORTS = {'newest': 'p.id DESC', 'price_low': 'p.price ASC, p.id', 'price_high': 'p.price DESC, p.id'}


@bp.before_request
def _user():
    load_user()


@bp.route('/')
def index():
    q = (request.args.get('q') or '').strip()
    cat = request.args.get('cat') or ''
    sort = request.args.get('sort') if request.args.get('sort') in SORTS else 'newest'
    page = max(1, request.args.get('page', 1, type=int) or 1)
    size = current_app.config['PAGE_SIZE']
    where, args = ['p.active = 1'], []
    if q:
        where.append('(p.name_en LIKE ? OR p.name_ar LIKE ? OR p.sku LIKE ?)')
        args += [f'%{q}%'] * 3
    if cat:
        where.append('c.slug = ?')
        args.append(cat)
    base = f"FROM products p LEFT JOIN categories c ON c.id = p.category_id WHERE {' AND '.join(where)}"
    total = query(f'SELECT COUNT(*) AS n {base}', args, one=True)['n']
    products = query(f'SELECT p.*, c.slug AS cat_slug {base} ORDER BY {SORTS[sort]} LIMIT ? OFFSET ?', args + [size, (page - 1) * size])
    pages = max(1, -(-total // size))
    cats = query('SELECT * FROM categories ORDER BY id')
    return render_template('index.html', products=products, cats=cats, q=q, cat=cat, sort=sort, page=page, pages=pages, total=total)


@bp.route('/p/<int:pid>')
def product(pid):
    p = query('SELECT p.*, c.slug AS cat_slug, c.name_en AS cat_en, c.name_ar AS cat_ar FROM products p LEFT JOIN categories c ON c.id = p.category_id '
              'WHERE p.id = ? AND p.active = 1', (pid,), one=True)
    if not p:
        abort(404)
    related = query('SELECT * FROM products WHERE category_id = ? AND id != ? AND active = 1 ORDER BY id LIMIT 4', (p['category_id'], pid))
    return render_template('product.html', p=p, related=related)


@bp.route('/img/<int:pid>.svg')
def image(pid):
    p = query('SELECT name_en, hue FROM products WHERE id = ?', (pid,), one=True)
    if not p:
        abort(404)
    initials = ''.join(w[0] for w in p['name_en'].split()[:2]).upper()
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
           f'<stop offset="0" stop-color="hsl({p["hue"]},70%,62%)"/><stop offset="1" stop-color="hsl({(p["hue"] + 40) % 360},70%,42%)"/></linearGradient></defs>'
           f'<rect width="400" height="300" fill="url(#g)"/><circle cx="320" cy="60" r="90" fill="#fff" fill-opacity=".12"/>'
           f'<text x="200" y="175" font-family="sans-serif" font-size="96" font-weight="700" fill="#fff" text-anchor="middle">{initials}</text></svg>')
    return Response(svg, mimetype='image/svg+xml', headers={'Cache-Control': 'public, max-age=3600'})


# ---- cart ----
def _cart_view():
    lines, notes = cartsvc.lines()
    subtotal = sum(l['line_total'] for l in lines)
    coupon, coupon_error = None, None
    code = session.get('coupon')
    if code:
        coupon = query('SELECT * FROM coupons WHERE code = ?', (code,), one=True)
        try:
            pricing.validate_coupon(coupon, subtotal)
        except pricing.CouponError as e:
            coupon_error = str(e)
            coupon = None
    gov = session.get('gov', 'Cairo')
    totals = pricing.compute_totals(subtotal, coupon, gov, current_app.config['TAX_RATE'], current_app.config['FREE_SHIPPING_OVER'])
    return lines, notes, coupon, coupon_error, totals


@bp.route('/cart')
def cart():
    lines, notes, coupon, coupon_error, totals = _cart_view()
    return render_template('cart.html', lines=lines, notes=notes, coupon=coupon, coupon_error=coupon_error, totals=totals,
                           free_over=current_app.config['FREE_SHIPPING_OVER'])


@bp.post('/cart/add/<int:pid>')
def cart_add(pid):
    ok, why = cartsvc.add(pid, request.form.get('qty', 1, type=int) or 1)
    flash('added' if ok else why)
    return redirect(request.form.get('next') or url_for('shop.cart'))


@bp.post('/cart/set/<int:pid>')
def cart_set(pid):
    cartsvc.set_qty(pid, request.form.get('qty', 0, type=int))
    return redirect(url_for('shop.cart'))


@bp.post('/cart/coupon')
def cart_coupon():
    code = (request.form.get('code') or '').strip().upper()
    if not code:
        session.pop('coupon', None)
    else:
        session['coupon'] = code
    return redirect(url_for('shop.cart'))


# ---- checkout ----
@bp.route('/checkout', methods=['GET', 'POST'])
def checkout():
    lines, notes, coupon, coupon_error, totals = _cart_view()
    if not lines:
        return redirect(url_for('shop.cart'))
    form = {'name': g.user['name'] if g.user else '', 'email': g.user['email'] if g.user else '', 'governorate': session.get('gov', 'Cairo'), 'payment_method': 'cod'}
    errors, order_error = {}, None
    if request.method == 'POST':
        data, errors = orders_svc.validate_customer(request.form)
        form.update(data)
        session['gov'] = data['governorate'] if data['governorate'] else session.get('gov', 'Cairo')
        if not errors:
            try:
                oid, number = orders_svc.place_order(lines, data, session.get('coupon'), g.user['id'] if g.user else None,
                                                     current_app.config['TAX_RATE'], current_app.config['FREE_SHIPPING_OVER'])
            except orders_svc.OrderError as e:
                order_error = e.code
            else:
                cartsvc.clear()
                session.setdefault('my_orders', []).append(number)
                session.modified = True
                return redirect(url_for('shop.confirmation', number=number))
        _, _, coupon, coupon_error, totals = _cart_view()
    elif form['governorate']:
        totals = pricing.compute_totals(totals['subtotal'], coupon, form['governorate'], current_app.config['TAX_RATE'], current_app.config['FREE_SHIPPING_OVER'])
    return render_template('checkout.html', lines=lines, totals=totals, form=form, errors=errors, order_error=order_error)


@bp.route('/order/<number>')
def confirmation(number):
    o = query('SELECT * FROM orders WHERE number = ?', (number,), one=True)
    if not o or (number not in session.get('my_orders', []) and not (g.user and (g.user['id'] == o['user_id'] or g.user['is_admin']))):
        abort(404)
    return render_template('order.html', o=o, items=orders_svc.items_for(o['id']))


@bp.route('/track', methods=['GET', 'POST'])
def track():
    o = None
    searched = False
    if request.method == 'POST':
        searched = True
        number = (request.form.get('number') or '').strip().upper()
        email = (request.form.get('email') or '').strip().lower()
        o = query('SELECT * FROM orders WHERE number = ? AND email = ?', (number, email), one=True)
    return render_template('track.html', o=o, searched=searched, items=orders_svc.items_for(o['id']) if o else [])
