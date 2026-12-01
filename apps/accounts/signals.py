from datetime import date, datetime
from decimal import Decimal
from django.db.models.signals import pre_save, post_save, pre_delete
from django.dispatch import receiver

from apps.employees.models import BankAccount, Contract, Dependent, Employee, EmployeeDocument, SalaryHistory
from apps.novelties.models import Absence, BonusCommission, Loan, ManualAdjustment, Overtime, Vacation
from apps.organization.models import Company, Department, Position
from apps.parameters.models import ContributionParameter, Holiday, IncomeTaxBracket, LeaveType, MinimumWage, OvertimeRule, PayrollConcept, WorkCalculationParameter
from apps.payroll.models import EmployerContribution, PayrollDetail, PayrollLine, PayrollPeriod, PayrollRun, Payslip
from .audit_context import current_actor, current_ip
from .models import AuditLog, User

TRACKED_MODELS = (
    BankAccount, Contract, Dependent, Employee, EmployeeDocument, SalaryHistory,
    Absence, BonusCommission, Loan, ManualAdjustment, Overtime, Vacation,
    Company, Department, Position, ContributionParameter, Holiday, IncomeTaxBracket,
    LeaveType, MinimumWage, OvertimeRule, PayrollConcept, WorkCalculationParameter,
    EmployerContribution, PayrollDetail, PayrollLine, PayrollPeriod, PayrollRun, Payslip, User,
)
SENSITIVE_FIELDS = {"password", "last_login"}


def _value(field, instance):
    value = getattr(instance, field.attname, None)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if hasattr(value, "name") and field.get_internal_type() == "FileField":
        return value.name
    if value is None or isinstance(value, (str, int, float, bool, list, dict)):
        return value
    return str(value)


def _snapshot(instance):
    return {
        field.attname: _value(field, instance)
        for field in instance._meta.concrete_fields
        if field.name not in SENSITIVE_FIELDS and field.attname not in SENSITIVE_FIELDS
    }


for model in TRACKED_MODELS:
    def make_pre_save(sender):
        @receiver(pre_save, sender=sender, weak=False)
        def capture_before(sender, instance, **kwargs):
            if instance.pk:
                old = sender._base_manager.filter(pk=instance.pk).first()
                instance._audit_before_snapshot = _snapshot(old) if old else {}
            else:
                instance._audit_before_snapshot = {}

    def make_post_save(sender):
        @receiver(post_save, sender=sender, weak=False)
        def capture_after(sender, instance, created, **kwargs):
            actor = current_actor.get()
            if not actor or not getattr(actor, "is_authenticated", False):
                return
            AuditLog.objects.create(
                actor=actor,
                action="CREATE" if created else "UPDATE",
                model_name=sender._meta.label_lower,
                object_id=str(instance.pk),
                before={} if created else getattr(instance, "_audit_before_snapshot", {}),
                after=_snapshot(instance),
                ip_address=current_ip.get(),
            )

    def make_pre_delete(sender):
        @receiver(pre_delete, sender=sender, weak=False)
        def capture_delete(sender, instance, **kwargs):
            actor = current_actor.get()
            if actor and getattr(actor, "is_authenticated", False):
                AuditLog.objects.create(
                    actor=actor, action="DELETE", model_name=sender._meta.label_lower,
                    object_id=str(instance.pk), before=_snapshot(instance), after={}, ip_address=current_ip.get(),
                )
    make_pre_save(model)
    make_post_save(model)
    make_pre_delete(model)
