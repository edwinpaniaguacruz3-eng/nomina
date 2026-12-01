from django.contrib.auth.mixins import LoginRequiredMixin
from .forms import EmailOrUsernameAuthenticationForm
from two_factor.views import LoginView as TwoFactorLoginView
from django.views.generic import TemplateView
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from .access import ROLE_NAMES, RoleRequiredMixin, has_role
from .models import AuditLog


class EmailTwoFactorLoginView(TwoFactorLoginView):
    """Two-factor login with username-or-email password authentication."""
    form_list = (
        (TwoFactorLoginView.AUTH_STEP, EmailOrUsernameAuthenticationForm),
        *TwoFactorLoginView.form_list[1:],
    )


class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = "accounts/dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        active_roles = [code for code in ROLE_NAMES if has_role(user, code)]
        if user.is_superuser:
            active_roles = ["ADMIN"]
        context["roles"] = [ROLE_NAMES[code] for code in active_roles]
        context["is_admin"] = "ADMIN" in active_roles
        context["is_hr"] = "HR" in active_roles
        context["is_accountant"] = "ACCOUNTANT" in active_roles
        context["is_supervisor"] = "SUPERVISOR" in active_roles
        context["is_employee"] = "EMPLOYEE" in active_roles
        context["is_developer"] = "DEVELOPER" in active_roles
        return context


class TechnicalDashboardView(RoleRequiredMixin, TemplateView):
    template_name = "accounts/technical.html"
    roles = ("DEVELOPER",)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                context["database_status"] = "Conectada"
            executor = MigrationExecutor(connection)
            context["pending_migrations"] = len(executor.migration_plan(executor.loader.graph.leaf_nodes()))
        except Exception:
            context["database_status"] = "No disponible"
            context["pending_migrations"] = "—"
        context["recent_runs"] = AuditLog.objects.filter(model_name="payroll.payrollrun").only(
            "created_at", "actor", "action", "object_id"
        )[:15]
        return context
