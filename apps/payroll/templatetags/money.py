from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


@register.filter
def rd(value):
    """Format an amount the Dominican way: 40,000.00 (comma thousands, dot decimals)."""
    if value in (None, ""):
        return ""
    try:
        amount = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        return value
    return f"{amount:,.2f}"
