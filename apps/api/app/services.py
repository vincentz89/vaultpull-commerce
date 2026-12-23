from decimal import Decimal, ROUND_HALF_UP

VAT_RATE_DIVISOR = Decimal("1.12")
COD_MAX_THRESHOLD_PHP = Decimal("3000.00")

SHIPPING_RATES_PHP = {
    "lbc": Decimal("165.00"),
    "jnt": Decimal("95.00"),
    "sameday_ncr": Decimal("180.00"),
    "warehouse_pickup": Decimal("0.00"),
}


def compute_ph_vat_breakdown(tax_inclusive_total: Decimal) -> tuple[Decimal, Decimal]:
    """Split a 12% VAT-inclusive PHP amount into vatable sales and VAT amount."""
    vatable = (tax_inclusive_total / VAT_RATE_DIVISOR).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    vat_amount = (tax_inclusive_total - vatable).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return vatable, vat_amount


def compute_b2g1_discount(qualifying_unit_prices: list[Decimal]) -> Decimal:
    """Apply Buy 2 Get 1 Free mix-and-match promo where the cheapest unit per 3 items is free."""
    if len(qualifying_unit_prices) < 3:
        return Decimal("0.00")
    sorted_prices = sorted(qualifying_unit_prices)
    free_count = len(sorted_prices) // 3
    return sum(sorted_prices[:free_count], Decimal("0.00"))


def validate_payment_rules(payment_channel: str, grand_total: Decimal) -> None:
    """Block COD on high-ticket collectibles to reduce Return-to-Sender risk."""
    if payment_channel == "cod" and grand_total > COD_MAX_THRESHOLD_PHP:
        raise ValueError(
            f"COD is unavailable for orders above PHP {COD_MAX_THRESHOLD_PHP}. Please use GCash, Maya, or QR Ph."
        )