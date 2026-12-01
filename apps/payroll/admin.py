from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin
from .models import EmployerContribution, PayrollDetail, PayrollLine, PayrollPeriod, PayrollRun, Payslip


class ReadOnlyAdmin(SimpleHistoryAdmin):
    """Calculation results: produced only by the payroll services, never edited by hand.

    Without change permission the history "revert" action is blocked as well.
    """

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PayrollPeriod)
class PayrollPeriodAdmin(SimpleHistoryAdmin):
    list_display = ("company", "period_type", "start_date", "end_date", "payment_date", "status")
    list_filter = ("company", "period_type", "status")
    # The status only moves through calculate → approve → close in the app.
    readonly_fields = ("status",)

    def has_change_permission(self, request, obj=None):
        if obj is not None and obj.status != PayrollPeriod.Status.OPEN:
            return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        if obj is not None and (obj.status != PayrollPeriod.Status.OPEN or hasattr(obj, "run")):
            return False
        return super().has_delete_permission(request, obj)


@admin.register(PayrollRun)
class PayrollRunAdmin(ReadOnlyAdmin):
    list_display = ("period", "total_gross", "total_deductions", "total_net", "total_employer_cost")


@admin.register(PayrollDetail)
class PayrollDetailAdmin(ReadOnlyAdmin):
    list_display = ("run", "employee", "gross_salary", "net_pay")


@admin.register(PayrollLine)
class PayrollLineAdmin(ReadOnlyAdmin):
    list_display = ("detail", "code", "kind", "amount")


for model in (EmployerContribution, Payslip):
    admin.site.register(model, ReadOnlyAdmin)
