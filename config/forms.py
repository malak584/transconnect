from django import forms


class BootstrapFormMixin:
    """Ajoute les classes Bootstrap 5 a tous les widgets du formulaire."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                classe = 'form-check-input'
            elif isinstance(widget, forms.Select):
                classe = 'form-select'
            else:
                classe = 'form-control'
            widget.attrs['class'] = f"{widget.attrs.get('class', '')} {classe}".strip()
