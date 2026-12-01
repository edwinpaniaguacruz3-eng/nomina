from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin
from apps.payroll.admin import ReadOnlyAdmin
from .models import Absence, BonusCommission, Loan, LoanDeduction, ManualAdjustment, Overtime, Vacation


for model in (Absence, BonusCommission, Loan, ManualAdjustment, Overtime, Vacation):
    admin.site.register(model, SimpleHistoryAdmin)

# Loan installments are created by the payroll calculation and settled on close.
admin.site.register(LoanDeduction, ReadOnlyAdmin)
