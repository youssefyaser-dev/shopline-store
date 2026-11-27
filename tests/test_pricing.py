import pytest

from shopline.services import pricing

PCT = {'kind': 'percent', 'value': 10, 'min_subtotal': 0, 'max_uses': None, 'used': 0, 'expires_on': None, 'active': 1}
FIX = {**PCT, 'kind': 'fixed', 'value': 20000, 'min_subtotal': 100000}


def test_percent_and_fixed_discounts():
    assert pricing.discount_for(PCT, 100000) == 10000
    assert pricing.discount_for(FIX, 150000) == 20000


def test_discount_never_exceeds_subtotal():
    assert pricing.discount_for({**FIX, 'value': 999999}, 5000) == 5000


def test_shipping_zones_and_free_threshold():
    assert pricing.shipping_for('Cairo', 1000, 150000) == 4000
    assert pricing.shipping_for('Alexandria', 1000, 150000) == 5500
    assert pricing.shipping_for('Aswan', 1000, 150000) == 7500
    assert pricing.shipping_for('Aswan', 150000, 150000) == 0


def test_totals_add_up_with_tax_on_discounted_amount():
    t = pricing.compute_totals(100000, PCT, 'Cairo')
    assert t == {'subtotal': 100000, 'discount': 10000, 'shipping': 4000, 'tax': 12600, 'total': 106600}


def test_empty_cart_has_no_shipping():
    assert pricing.compute_totals(0)['total'] == 0


@pytest.mark.parametrize('patch,code', [
    ({'active': 0}, 'invalid'), ({'expires_on': '2020-01-01'}, 'expired'),
    ({'max_uses': 5, 'used': 5}, 'used_up'), ({'min_subtotal': 500000}, 'min_subtotal')])
def test_coupon_rejections(patch, code):
    with pytest.raises(pricing.CouponError) as e:
        pricing.validate_coupon({**PCT, **patch}, 1000, today='2026-01-01')
    assert str(e.value) == code


def test_missing_coupon_is_invalid():
    with pytest.raises(pricing.CouponError):
        pricing.validate_coupon(None, 1000)
