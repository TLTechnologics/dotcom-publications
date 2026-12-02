from decimal import Decimal, ROUND_HALF_UP


def customer_price(selling_price, discount_percent) -> Decimal:
    """Return the charged amount after the administrator's percentage discount."""
    base = Decimal(str(selling_price))
    discount = Decimal(str(discount_percent or 0))
    return (base * (Decimal("100") - discount) / Decimal("100")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
