from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin
from .models import BankAccount, Contract, Dependent, Employee, EmployeeDocument, SalaryHistory


@admin.register(Employee)
class EmployeeAdmin(SimpleHistoryAdmin):
    list_display = ("code", "full_name", "company", "department", "status", "masked_national_id")
    list_filter = ("company", "department", "status")
    search_fields = ("code", "first_name", "last_name")
    exclude = ()


@admin.register(Contract)
class ContractAdmin(SimpleHistoryAdmin):
    list_display = ("employee", "position", "salary", "frequency", "start_date", "is_current")
    list_filter = ("frequency", "kind", "is_current")


for model in (SalaryHistory, BankAccount, Dependent, EmployeeDocument):
    admin.site.register(model, SimpleHistoryAdmin)
