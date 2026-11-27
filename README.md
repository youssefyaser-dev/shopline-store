# ShopLine

![Catalog](docs/screenshots/catalog.png)
![Admin](docs/screenshots/admin.png)

A bilingual (English / Arabic, RTL) online store with a storefront, checkout, order tracking and an admin back office. Built with Flask and SQLite, no front-end build step.

## Features

**Storefront**
- Catalog with search, category filter, sorting and pagination
- Session cart that clamps quantities to live stock
- Coupons (percent or fixed, minimum subtotal, usage limit, expiry)
- Egyptian governorate shipping zones, free shipping over 1,500 EGP, 14% VAT
- Checkout with validation (Egyptian mobile numbers, governorate list), cash on delivery or bank transfer
- Order tracking by order number and email; customer accounts with order history
- English and Arabic UI with a full right-to-left layout; generated SVG product images

**Back office** (admin role)
- Dashboard: revenue, orders by status, low stock
- Products: create, edit, hide
- Orders: status workflow `pending -> paid -> shipped -> delivered`, cancel at any open step
- Coupons: create, enable/disable
- CSV export of orders (formula characters are neutralised)

**Correctness details**
- Money is stored as integer piasters
- Checkout runs in one `BEGIN IMMEDIATE` transaction: stock and coupon limits are re-checked, and any failure rolls everything back
- Cancelling an order restocks the items and releases the coupon use
- Order lines keep the price at purchase time
- CSRF token on every POST; open-redirect protection on login; password hashing

## Run it

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export FLASK_APP=wsgi.py
flask init-db && flask seed
flask run
```

Open http://127.0.0.1:5000. Sample accounts after seeding:

| Role | Email | Password |
|---|---|---|
| Customer | customer@shopline.test | shop12345 |
| Admin | admin@shopline.test | admin12345 |

Set `SECRET_KEY` and `DATABASE` in the environment for anything beyond a local run.

## Tests

```bash
pytest
```

33 tests cover pricing and coupon rules, the catalog, cart, checkout, stock and rollback, tracking, accounts, admin permissions, the order state machine and CSV export.

## Layout

```
shopline/
  __init__.py      app factory, CSRF, CLI commands
  db.py            schema and helpers
  i18n.py          English / Arabic strings, governorates
  seed.py          demo catalog, users, coupons
  services/        pricing, cart, orders, auth
  blueprints/      shop, account, admin
  templates/       Jinja templates
tests/             pytest suite
```
