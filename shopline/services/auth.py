from functools import wraps

from flask import session, g, redirect, url_for, abort, request

from ..db import query


def load_user():
    uid = session.get('uid')
    g.user = query('SELECT id, name, email, is_admin FROM users WHERE id = ?', (uid,), one=True) if uid else None


def login_required(view):
    @wraps(view)
    def wrapped(*a, **kw):
        load_user()
        if g.user is None:
            return redirect(url_for('account.login', next=request.path))
        return view(*a, **kw)
    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*a, **kw):
        load_user()
        if g.user is None:
            return redirect(url_for('account.login', next=request.path))
        if not g.user['is_admin']:
            abort(403)
        return view(*a, **kw)
    return wrapped
