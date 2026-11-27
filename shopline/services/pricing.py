"""All money maths in integer piasters. Pure functions so they are easy to test."""
from datetime import date

from .. import i18n


class CouponError(ValueError):
    pass


def validate_coupon(coupon, subtotal, today=None):
    """Raise CouponError (with a machine-readable code) if the coupon cannot apply."""
    today = today or date.today().isoformat()
    if coupon is None or not coupon['active']:
        raise CouponError('invalid')
    if coupon['expires_on'] and coupon['expires_on'] < today:
        raise CouponError('expired')
    if coupon['max_uses'] is not None and coupon['used'] >= coupon['max_uses']:
        raise CouponError('used_up')
    if subtotal < coupon['min_subtotal']:
        raise CouponError('min_subtotal')


def discount_for(coupon, subtotal):
    if coupon['kind'] == 'percent':
        d = subtotal * coupon['value'] // 100
    else:
        d = coupon['value']
    return max(0, min(d, subtotal))


def shipping_for(governorate, subtotal_after_discount, free_over):
    if subtotal_after_discount >= free_over:
        return 0
    return i18n.SHIPPING.get(governorate, i18n.DEFAULT_SHIPPING)


def compute_totals(subtotal, coupon=None, governorate='Cairo', tax_rate=0.14, free_over=150000):
    discount = discount_for(coupon, subtotal) if coupon else 0
    net = subtotal - discount
    shipping = shipping_for(governorate, net, free_over) if subtotal > 0 else 0
    tax = round(net * tax_rate)
    return {'subtotal': subtotal, 'discount': discount, 'shipping': shipping, 'tax': tax, 'total': net + shipping + tax}
