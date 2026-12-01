from django.urls import path
from two_factor.urls import urlpatterns as package_urlpatterns
from .views import EmailTwoFactorLoginView

patterns, app_name = package_urlpatterns
urlpatterns = [
    path("account/login/", EmailTwoFactorLoginView.as_view(), name="login")
    if pattern.name == "login" else pattern
    for pattern in patterns
]

