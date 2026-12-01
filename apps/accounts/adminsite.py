from django.contrib.admin import AdminSite
from two_factor.admin import AdminSiteOTPRequiredMixin
from .access import has_role


class PayrollAdminSite(AdminSiteOTPRequiredMixin, AdminSite):
    site_header = "Voltrix · Gestión empresarial"
    site_title = "Voltrix"
    index_title = "Administración de la plataforma"

    def has_permission(self, request):
        user = request.user
        allowed_role = user.is_superuser or has_role(user, "ADMIN", "DEVELOPER")
        return bool(user.is_active and allowed_role and user.is_verified())
