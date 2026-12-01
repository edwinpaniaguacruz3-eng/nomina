from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin
from .models import ContributionParameter, Holiday, IncomeTaxBracket, LeaveType, MinimumWage, OvertimeRule, PayrollConcept, WorkCalculationParameter


for model in (ContributionParameter, Holiday, IncomeTaxBracket, LeaveType, MinimumWage, OvertimeRule, PayrollConcept, WorkCalculationParameter):
    admin.site.register(model, SimpleHistoryAdmin)
