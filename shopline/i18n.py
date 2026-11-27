from flask import session, request, redirect, url_for, g

STRINGS = {
    'en': {
        'shop': 'Shop', 'cart': 'Cart', 'account': 'Account', 'login': 'Sign in', 'logout': 'Sign out', 'register': 'Create account',
        'search': 'Search products', 'all': 'All', 'sort': 'Sort', 'newest': 'Newest', 'price_low': 'Price: low to high', 'price_high': 'Price: high to low',
        'add_to_cart': 'Add to cart', 'out_of_stock': 'Out of stock', 'in_stock': 'In stock', 'only_left': 'Only {n} left',
        'subtotal': 'Subtotal', 'discount': 'Discount', 'shipping': 'Shipping', 'tax': 'VAT (14%)', 'total': 'Total', 'free': 'Free',
        'coupon': 'Coupon code', 'apply': 'Apply', 'remove': 'Remove', 'update': 'Update', 'checkout': 'Checkout', 'place_order': 'Place order',
        'name': 'Full name', 'email': 'Email', 'password': 'Password', 'phone': 'Phone', 'governorate': 'Governorate', 'address': 'Address',
        'payment': 'Payment method', 'cod': 'Cash on delivery', 'transfer': 'Bank transfer', 'empty_cart': 'Your cart is empty.',
        'order_placed': 'Order placed', 'order_no': 'Order number', 'my_orders': 'My orders', 'track': 'Track an order', 'status': 'Status',
        'pending': 'Pending', 'paid': 'Paid', 'shipped': 'Shipped', 'delivered': 'Delivered', 'cancelled': 'Cancelled',
        'dashboard': 'Dashboard', 'products': 'Products', 'orders': 'Orders', 'coupons': 'Coupons', 'revenue': 'Revenue', 'low_stock': 'Low stock',
        'top_products': 'Top products', 'new_product': 'New product', 'save': 'Save', 'edit': 'Edit', 'delete': 'Delete', 'export_csv': 'Export CSV',
        'page': 'Page', 'prev': 'Previous', 'next': 'Next', 'no_results': 'No products found.', 'currency': 'EGP', 'qty': 'Qty',
        'hero_title': 'Everyday essentials, delivered fast', 'hero_sub': 'Honest prices, free returns and cash on delivery across Egypt.', 'have_account': 'Already have an account?', 'no_account': 'New here?', 'demo_hint': 'Sample logins: customer@shopline.test / shop12345, admin@shopline.test / admin12345',
                'flash_added': 'Added to your cart.', 'flash_out_of_stock': 'Sorry, this item is out of stock.', 'flash_not_found': 'Product not found.',
        'note_removed': 'An item became unavailable and was removed from your cart.', 'note_reduced': 'An item quantity was reduced to the available stock.',
        'coupon_invalid': 'This coupon code is not valid.', 'coupon_expired': 'This coupon has expired.', 'coupon_used_up': 'This coupon has reached its usage limit.',
        'coupon_min_subtotal': 'Your cart is below the minimum for this coupon.', 'free_over': 'Free shipping on orders over {amount}.',
        'err_required': 'This field is required.', 'err_invalid': 'This value is not valid.', 'err_taken': 'Already in use.', 'err_short': 'Use at least 8 characters.',
        'err_bad_credentials': 'Wrong email or password.', 'not_found': 'No matching order found.',
        'order_err_empty_cart': 'Your cart is empty.', 'order_err_insufficient_stock': 'An item just sold out. Please review your cart.',
        'order_err_coupon_invalid': 'The coupon is no longer valid.', 'order_err_coupon_expired': 'The coupon has expired.', 'order_err_coupon_used_up': 'The coupon is used up.',
        'order_err_coupon_min_subtotal': 'The cart is below the coupon minimum.', 'order_err_bad_transition': 'That status change is not allowed.', 'order_err_not_found': 'Order not found.',
        'orders_by_status': 'Orders by status', 'units': 'units', 'thanks': 'Thank you for your order.', 'category': 'Category',
    },
    'ar': {
        'shop': 'المتجر', 'cart': 'السلة', 'account': 'حسابي', 'login': 'تسجيل الدخول', 'logout': 'تسجيل الخروج', 'register': 'إنشاء حساب',
        'search': 'ابحث عن منتج', 'all': 'الكل', 'sort': 'ترتيب', 'newest': 'الأحدث', 'price_low': 'السعر: من الأقل', 'price_high': 'السعر: من الأعلى',
        'add_to_cart': 'أضف إلى السلة', 'out_of_stock': 'غير متوفر', 'in_stock': 'متوفر', 'only_left': 'متبقي {n} فقط',
        'subtotal': 'المجموع الفرعي', 'discount': 'الخصم', 'shipping': 'الشحن', 'tax': 'ضريبة القيمة المضافة (14%)', 'total': 'الإجمالي', 'free': 'مجاني',
        'coupon': 'كود الخصم', 'apply': 'تطبيق', 'remove': 'إزالة', 'update': 'تحديث', 'checkout': 'إتمام الشراء', 'place_order': 'تأكيد الطلب',
        'name': 'الاسم الكامل', 'email': 'البريد الإلكتروني', 'password': 'كلمة المرور', 'phone': 'رقم الهاتف', 'governorate': 'المحافظة', 'address': 'العنوان',
        'payment': 'طريقة الدفع', 'cod': 'الدفع عند الاستلام', 'transfer': 'تحويل بنكي', 'empty_cart': 'سلتك فارغة.',
        'order_placed': 'تم تسجيل الطلب', 'order_no': 'رقم الطلب', 'my_orders': 'طلباتي', 'track': 'تتبع طلب', 'status': 'الحالة',
        'pending': 'قيد المراجعة', 'paid': 'مدفوع', 'shipped': 'تم الشحن', 'delivered': 'تم التسليم', 'cancelled': 'ملغي',
        'dashboard': 'لوحة التحكم', 'products': 'المنتجات', 'orders': 'الطلبات', 'coupons': 'الكوبونات', 'revenue': 'الإيرادات', 'low_stock': 'مخزون منخفض',
        'top_products': 'الأكثر مبيعًا', 'new_product': 'منتج جديد', 'save': 'حفظ', 'edit': 'تعديل', 'delete': 'حذف', 'export_csv': 'تصدير CSV',
        'page': 'صفحة', 'prev': 'السابق', 'next': 'التالي', 'no_results': 'لا توجد منتجات.', 'currency': 'ج.م', 'qty': 'الكمية',
        'hero_title': 'تقنية يومية توصلك بسرعة', 'hero_sub': 'أسعار واضحة، إرجاع مجاني، والدفع عند الاستلام في كل مصر.', 'have_account': 'لديك حساب بالفعل؟', 'no_account': 'مستخدم جديد؟', 'demo_hint': 'حسابات للتجربة: customer@shopline.test / shop12345، admin@shopline.test / admin12345',
                'flash_added': 'تمت الإضافة إلى السلة.', 'flash_out_of_stock': 'عذرًا، هذا المنتج غير متوفر.', 'flash_not_found': 'المنتج غير موجود.',
        'note_removed': 'أصبح منتج غير متاح وتمت إزالته من السلة.', 'note_reduced': 'تم تقليل كمية منتج حسب المخزون المتاح.',
        'coupon_invalid': 'كود الخصم غير صالح.', 'coupon_expired': 'انتهت صلاحية الكوبون.', 'coupon_used_up': 'استُنفد عدد مرات استخدام الكوبون.',
        'coupon_min_subtotal': 'قيمة السلة أقل من الحد الأدنى للكوبون.', 'free_over': 'شحن مجاني للطلبات فوق {amount}.',
        'err_required': 'هذا الحقل مطلوب.', 'err_invalid': 'القيمة غير صالحة.', 'err_taken': 'مستخدم بالفعل.', 'err_short': 'استخدم 8 أحرف على الأقل.',
        'err_bad_credentials': 'البريد أو كلمة المرور غير صحيحة.', 'not_found': 'لا يوجد طلب مطابق.',
        'order_err_empty_cart': 'سلتك فارغة.', 'order_err_insufficient_stock': 'نفد أحد المنتجات للتو. راجع سلتك.',
        'order_err_coupon_invalid': 'الكوبون لم يعد صالحًا.', 'order_err_coupon_expired': 'انتهت صلاحية الكوبون.', 'order_err_coupon_used_up': 'استُنفد الكوبون.',
        'order_err_coupon_min_subtotal': 'السلة أقل من الحد الأدنى للكوبون.', 'order_err_bad_transition': 'لا يمكن تغيير الحالة هكذا.', 'order_err_not_found': 'الطلب غير موجود.',
        'orders_by_status': 'الطلبات حسب الحالة', 'units': 'وحدة', 'thanks': 'شكرًا لطلبك.', 'category': 'القسم',
    },
}

GOVERNORATES = ['Cairo', 'Giza', 'Alexandria', 'Qalyubia', 'Dakahlia', 'Sharqia', 'Gharbia', 'Monufia', 'Beheira', 'Port Said', 'Suez', 'Ismailia',
                'Faiyum', 'Beni Suef', 'Minya', 'Asyut', 'Sohag', 'Qena', 'Luxor', 'Aswan', 'Red Sea', 'South Sinai', 'North Sinai', 'Matrouh']
GOVERNORATES_AR = ['القاهرة', 'الجيزة', 'الإسكندرية', 'القليوبية', 'الدقهلية', 'الشرقية', 'الغربية', 'المنوفية', 'البحيرة', 'بورسعيد', 'السويس', 'الإسماعيلية',
                   'الفيوم', 'بني سويف', 'المنيا', 'أسيوط', 'سوهاج', 'قنا', 'الأقصر', 'أسوان', 'البحر الأحمر', 'جنوب سيناء', 'شمال سيناء', 'مطروح']
# shipping zones in piasters
SHIPPING = {'Cairo': 4000, 'Giza': 4000, 'Alexandria': 5500, 'Qalyubia': 4500}
DEFAULT_SHIPPING = 7500


def current_lang():
    lang = session.get('lang', 'en')
    return lang if lang in STRINGS else 'en'


def init_app(app):
    @app.route('/lang/<code>')
    def set_lang(code):
        if code in STRINGS:
            session['lang'] = code
        return redirect(request.referrer or url_for('shop.index'))

    @app.context_processor
    def helpers():
        lang = current_lang()

        def t(key, **kw):
            s = STRINGS[lang].get(key, STRINGS['en'].get(key, key))
            return s.format(**kw) if kw else s

        def money(piasters):
            return f"{piasters / 100:,.2f} {STRINGS[lang]['currency']}"

        def pick(row, field):
            return row[f'{field}_{lang}'] or row[f'{field}_en']

        def gov_label(name):
            if lang == 'ar' and name in GOVERNORATES:
                return GOVERNORATES_AR[GOVERNORATES.index(name)]
            return name

        return {'t': t, 'money': money, 'pick': pick, 'lang': lang, 'dir': 'rtl' if lang == 'ar' else 'ltr',
                'governorates': GOVERNORATES, 'gov_label': gov_label}
