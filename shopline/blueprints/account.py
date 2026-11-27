import re
from urllib.parse import urlparse

from flask import Blueprint, render_template, request, redirect, url_for, session, g, abort
from werkzeug.security import generate_password_hash, check_password_hash

from ..db import get_db, query
from ..services.auth import load_user, login_required
from ..services import orders as orders_svc

bp = Blueprint('account', __name__)


def _safe_next(target):
    """Only allow same-site relative redirects."""
    if target and target.startswith('/') and not target.startswith('//') and not urlparse(target).netloc:
        return target
    return url_for('shop.index')


@bp.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        email = (request.form.get('email') or '').strip().lower()
        u = query('SELECT * FROM users WHERE email = ?', (email,), one=True)
        if u and check_password_hash(u['password_hash'], request.form.get('password') or ''):
            session.clear()
            session['uid'] = u['id']
            return redirect(_safe_next(request.args.get('next')))
        error = 'bad_credentials'
    return render_template('login.html', error=error)


@bp.route('/register', methods=['GET', 'POST'])
def register():
    errors = {}
    form = {'name': '', 'email': ''}
    if request.method == 'POST':
        form = {'name': (request.form.get('name') or '').strip(), 'email': (request.form.get('email') or '').strip().lower()}
        password = request.form.get('password') or ''
        if len(form['name']) < 2:
            errors['name'] = 'required'
        if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', form['email']):
            errors['email'] = 'invalid'
        if len(password) < 8:
            errors['password'] = 'short'
        if not errors and query('SELECT 1 FROM users WHERE email = ?', (form['email'],), one=True):
            errors['email'] = 'taken'
        if not errors:
            db = get_db()
            cur = db.execute('INSERT INTO users (name, email, password_hash) VALUES (?,?,?)', (form['name'], form['email'], generate_password_hash(password)))
            db.commit()
            session.clear()
            session['uid'] = cur.lastrowid
            return redirect(url_for('shop.index'))
    return render_template('register.html', errors=errors, form=form)


@bp.post('/logout')
def logout():
    session.clear()
    return redirect(url_for('shop.index'))


@bp.route('/account')
@login_required
def orders():
    rows = query('SELECT * FROM orders WHERE user_id = ? ORDER BY id DESC', (g.user['id'],))
    return render_template('account.html', orders=rows)
