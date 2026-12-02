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
        context.update(self._workspace_summary(context, user))
        return context

    def _workspace_summary(self, roles, user):
        """Figures for the home screen, limited to what each role may see."""
        from apps.employees.models import Employee
        from apps.novelties.models import Absence, BonusCommission, ManualAdjustment, Overtime
        from apps.payroll.models import PayrollDetail, PayrollPeriod

        data = {}
        payroll_roles = roles["is_admin"] or roles["is_hr"] or roles["is_accountant"]
        if payroll_roles:
            data["active_employees"] = Employee.objects.filter(status=Employee.Status.ACTIVE).count()
            periods = PayrollPeriod.objects.select_related("company", "run")
            data["recent_periods"] = list(periods[:5])
            data["open_periods"] = periods.exclude(status=PayrollPeriod.Status.CLOSED).count()
            data["last_closed"] = periods.filter(status=PayrollPeriod.Status.CLOSED).first()
        if roles["is_admin"] or roles["is_hr"]:
            data["pending_novelties"] = sum(
                model.objects.filter(approved=False).count()
                for model in (Overtime, Absence, BonusCommission, ManualAdjustment)
            )
        if roles["is_employee"] and user.employee_id:
            data["last_payslip"] = PayrollDetail.objects.filter(
                employee_id=user.employee_id, run__period__status=PayrollPeriod.Status.CLOSED,
            ).select_related("run__period").order_by("-run__period__end_date").first()
        return data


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
