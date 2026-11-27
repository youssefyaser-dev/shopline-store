import pytest

from shopline import create_app
from shopline.seed import seed


@pytest.fixture()
def app(tmp_path):
    app = create_app({'TESTING': True, 'DATABASE': str(tmp_path / 't.db'), 'SECRET_KEY': 'test'})
    with app.app_context():
        seed()
    return app


class Client:
    """Test client wrapper that attaches the CSRF token the way a browser form would."""

    def __init__(self, app):
        self.c = app.test_client()
        self.app = app

    def token(self):
        self.c.get('/')
        with self.c.session_transaction() as s:
            return s['_csrf']

    def get(self, *a, **kw):
        return self.c.get(*a, **kw)

    def post(self, url, data=None, **kw):
        data = dict(data or {})
        data.setdefault('_csrf', self.token())
        return self.c.post(url, data=data, **kw)

    def login(self, email, password):
        return self.post('/login', {'email': email, 'password': password})


@pytest.fixture()
def client(app):
    return Client(app)


@pytest.fixture()
def admin(app):
    c = Client(app)
    c.login('admin@shopline.test', 'admin12345')
    return c


def sku_id(app, sku):
    from shopline.db import query
    with app.app_context():
        return query('SELECT id FROM products WHERE sku = ?', (sku,), one=True)['id']


GOOD = {'name': 'Mona Ali', 'email': 'mona@example.com', 'phone': '01012345678', 'governorate': 'Cairo',
        'address': '12 Tahrir Street, Dokki', 'payment_method': 'cod'}
