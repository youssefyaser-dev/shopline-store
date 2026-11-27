from werkzeug.security import generate_password_hash

from .db import get_db

CATEGORIES = [('electronics', 'Electronics', 'إلكترونيات'), ('home', 'Home & Kitchen', 'المنزل والمطبخ'),
              ('fashion', 'Fashion', 'أزياء'), ('books', 'Books & Stationery', 'كتب وقرطاسية')]
PRODUCTS = [
    ('electronics', 'EL-001', 'Wireless Earbuds', 'سماعات لاسلكية', 'Bluetooth 5.3, 24 hour battery with the case.', 'بلوتوث 5.3 وبطارية تدوم 24 ساعة مع العلبة.', 89900, 40, 215),
    ('electronics', 'EL-002', 'Smart Watch Band', 'سوار ذكي', 'Heart rate, sleep and step tracking.', 'قياس النبض والنوم والخطوات.', 129900, 25, 260),
    ('electronics', 'EL-003', 'Portable Charger 20000mAh', 'شاحن متنقل 20000 مللي أمبير', 'Fast charging, two USB ports and USB-C.', 'شحن سريع ومنفذان USB ومنفذ USB-C.', 74900, 60, 190),
    ('electronics', 'EL-004', 'Mechanical Keyboard', 'لوحة مفاتيح ميكانيكية', 'Tactile switches, Arabic and English keycaps.', 'مفاتيح لمسية وأزرار عربية وإنجليزية.', 159900, 12, 20),
    ('electronics', 'EL-005', 'USB-C Hub 7-in-1', 'موزع USB-C سباعي', 'HDMI, SD card reader and three USB ports.', 'HDMI وقارئ بطاقات وثلاثة منافذ USB.', 69900, 3, 170),
    ('home', 'HM-001', 'Non-stick Pan 28cm', 'مقلاة غير لاصقة 28 سم', 'Induction ready with a cool-touch handle.', 'مناسبة للحث الكهربائي بمقبض عازل للحرارة.', 54900, 35, 30),
    ('home', 'HM-002', 'Electric Kettle 1.7L', 'غلاية كهربائية 1.7 لتر', 'Auto shut-off and boil-dry protection.', 'إيقاف تلقائي وحماية من الغليان الجاف.', 49900, 50, 355),
    ('home', 'HM-003', 'Ceramic Dinner Set 24pc', 'طقم عشاء سيراميك 24 قطعة', 'Dishwasher safe, serves six.', 'آمن لغسالة الأطباق ويكفي ستة أشخاص.', 199900, 8, 45),
    ('home', 'HM-004', 'Cotton Bed Sheet Set', 'طقم ملاءات قطن', 'Double size, three pieces, 200 thread count.', 'مقاس مزدوج من ثلاث قطع.', 84900, 22, 300),
    ('fashion', 'FS-001', 'Classic Denim Jacket', 'جاكيت جينز كلاسيك', 'Regular fit, washed denim.', 'قصة عادية بقماش جينز مغسول.', 119900, 18, 210),
    ('fashion', 'FS-002', 'Leather Wallet', 'محفظة جلد', 'Six card slots and a coin pocket.', 'ستة جيوب للبطاقات وجيب للعملات.', 44900, 45, 25),
    ('fashion', 'FS-003', 'Running Shoes', 'حذاء جري', 'Lightweight mesh, cushioned sole.', 'شبك خفيف ونعل مبطن.', 139900, 0, 145),
    ('books', 'BK-001', 'Hardcover Notebook A5', 'دفتر غلاف مقوى A5', '192 dotted pages, ribbon bookmark.', '192 صفحة منقطة مع شريط فاصل.', 14900, 120, 50),
    ('books', 'BK-002', 'Gel Pen Set (12)', 'طقم أقلام جل (12)', 'Smooth 0.5mm ink in 12 colours.', 'حبر ناعم 0.5 مم بـ 12 لونًا.', 8900, 200, 330),
]


def seed():
    db = get_db()
    if db.execute('SELECT COUNT(*) FROM products').fetchone()[0]:
        return
    cat_ids = {}
    for slug, en, ar in CATEGORIES:
        cat_ids[slug] = db.execute('INSERT INTO categories (slug, name_en, name_ar) VALUES (?,?,?)', (slug, en, ar)).lastrowid
    for cat, sku, en, ar, den, dar, price, stock, hue in PRODUCTS:
        db.execute('INSERT INTO products (category_id, sku, name_en, name_ar, desc_en, desc_ar, price, stock, hue) VALUES (?,?,?,?,?,?,?,?,?)',
                   (cat_ids[cat], sku, en, ar, den, dar, price, stock, hue))
    db.execute('INSERT INTO users (name, email, password_hash, is_admin) VALUES (?,?,?,1)', ('Store Admin', 'admin@shopline.test', generate_password_hash('admin12345')))
    db.execute('INSERT INTO users (name, email, password_hash) VALUES (?,?,?)', ('Demo Customer', 'customer@shopline.test', generate_password_hash('shop12345')))
    db.execute("INSERT INTO coupons (code, kind, value, min_subtotal, max_uses) VALUES ('WELCOME10', 'percent', 10, 0, NULL)")
    db.execute("INSERT INTO coupons (code, kind, value, min_subtotal, max_uses) VALUES ('SAVE200', 'fixed', 20000, 100000, 100)")
    db.execute("INSERT INTO coupons (code, kind, value, expires_on) VALUES ('OLDDEAL', 'percent', 25, '2020-01-01')")
    db.commit()
