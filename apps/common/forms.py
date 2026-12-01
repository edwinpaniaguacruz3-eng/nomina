from django import forms


def apply_bootstrap_classes(form):
    for field in form.fields.values():
        widget = field.widget
        style = "form-select" if isinstance(widget, (forms.Select, forms.SelectMultiple)) else "form-control"
        current = widget.attrs.get("class", "").split()
        if style not in current:
            current.append(style)
        widget.attrs["class"] = " ".join(current)
    return form
