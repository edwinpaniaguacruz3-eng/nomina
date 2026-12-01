from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth import get_user_model


class EmailOrUsernameAuthenticationForm(AuthenticationForm):
    username = forms.CharField(label="Usuario o correo", widget=forms.TextInput(attrs={"autofocus": True, "autocomplete": "username"}))
    password = forms.CharField(label="Contraseña", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}))

    def clean(self):
        supplied = self.cleaned_data.get("username")
        if supplied and "@" in supplied:
            User = get_user_model()
            match = User._default_manager.filter(email__iexact=supplied).values_list("username", flat=True).first()
            if match:
                self.cleaned_data["username"] = match
        return super().clean()
