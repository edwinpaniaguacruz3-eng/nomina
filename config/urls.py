from django.contrib import admin
from django.contrib.auth.views import LogoutView
from django.urls import include, path
from apps.accounts.views import DashboardView, EmailTwoFactorLoginView, TechnicalDashboardView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("apps.accounts.two_factor_urls")),
    path("login/", EmailTwoFactorLoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("", DashboardView.as_view(), name="dashboard"),
    path("tecnico/", TechnicalDashboardView.as_view(), name="technical_dashboard"),
    path("organizacion/", include("apps.organization.urls")),
    path("parametros/", include("apps.parameters.urls")),
    path("novedades/", include("apps.novelties.urls")),
    path("personal/", include("apps.employees.urls")),
    path("nomina/", include("apps.payroll.urls")),
]
