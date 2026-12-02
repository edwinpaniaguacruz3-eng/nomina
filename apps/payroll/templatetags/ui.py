from django import template

register = template.Library()


@register.filter
def verbose_name(instance):
    """Singular model name for headings, e.g. "empleado"."""
    meta = getattr(instance, "_meta", None)
    return meta.verbose_name if meta else ""


FEMININE = {"empresa", "cuenta bancaria", "hora extra", "ausencia", "vacación"}


@register.filter
def new_label(instance):
    """"Nuevo empleado" / "Nueva empresa": Spanish gender for form headings."""
    name = verbose_name(instance)
    return f"{'Nueva' if name in FEMININE else 'Nuevo'} {name}"
