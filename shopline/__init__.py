import os
import secrets
from flask import Flask, session, request, abort, g

from . import db, i18n


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get('SECRET_KEY', 'dev-only-change-me'),
        DATABASE=os.environ.get('DATABASE', os.path.join(app.instance_path, 'shopline.db')),
        PAGE_SIZE=8,
        TAX_RATE=0.14,
        FREE_SHIPPING_OVER=150000,  # piasters (1,500.00 EGP)
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE='Lax',
    )
    if config:
        app.config.update(config)
    os.makedirs(os.path.dirname(app.config['DATABASE']) or '.', exist_ok=True)
    db.init_app(app)
    i18n.init_app(app)

    from .blueprints import shop, account, admin
    app.register_blueprint(shop.bp)
    app.register_blueprint(account.bp)
    app.register_blueprint(admin.bp, url_prefix='/admin')

    @app.before_request
    def csrf_protect():
        if '_csrf' not in session:
            session['_csrf'] = secrets.token_hex(16)
        if request.method == 'POST' and not app.config.get('TESTING_NO_CSRF'):
            sent = request.form.get('_csrf', '')
            if not secrets.compare_digest(sent, session['_csrf']):
                abort(400, 'Invalid CSRF token')

    @app.after_request
    def headers(resp):
        resp.headers.setdefault('X-Content-Type-Options', 'nosniff')
        resp.headers.setdefault('X-Frame-Options', 'DENY')
        resp.headers.setdefault('Referrer-Policy', 'same-origin')
        return resp

    @app.context_processor
    def inject():
        from .services import cart as cartsvc
        return {'csrf_token': session.get('_csrf', ''), 'cart_count': cartsvc.count(), 'current_user': g.get('user')}

    @app.cli.command('init-db')
    def init_db_cmd():
        db.init_db()
        print('database ready')

    @app.cli.command('seed')
    def seed_cmd():
        from .seed import seed
        seed()
        print('sample data loaded')

    return app
