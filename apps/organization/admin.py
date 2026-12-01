from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin
from .models import Company, Department, Position


@admin.register(Company)
class CompanyAdmin(SimpleHistoryAdmin):
    list_display = ("legal_name", "rnc", "tss_employer_id")
    search_fields = ("legal_name", "rnc")


@admin.register(Department)
class DepartmentAdmin(SimpleHistoryAdmin):
    list_display = ("name", "company", "manager")
    list_filter = ("company",)


@admin.register(Position)
class PositionAdmin(SimpleHistoryAdmin):
    list_display = ("name", "minimum_salary", "maximum_salary")
    search_fields = ("name",)
