from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView, UpdateView
from apps.accounts.access import RoleRequiredMixin
from .forms import CompanyForm, DepartmentForm, PositionForm
from .models import Company, Department, Position


class ReadRoles(LoginRequiredMixin, RoleRequiredMixin):
    roles = ("ADMIN", "HR", "ACCOUNTANT")


class CompanyListView(ReadRoles, ListView):
    model = Company
    template_name = "organization/company_list.html"
    context_object_name = "companies"


class CompanyCreateView(RoleRequiredMixin, CreateView):
    model = Company
    form_class = CompanyForm
    template_name = "common/form.html"
    success_url = reverse_lazy("company_list")
    roles = ("ADMIN", "HR")


class DepartmentListView(ReadRoles, ListView):
    model = Department
    template_name = "organization/department_list.html"
    context_object_name = "departments"
    def get_queryset(self):
        return Department.objects.select_related("company", "manager")


class DepartmentCreateView(RoleRequiredMixin, CreateView):
    model = Department
    form_class = DepartmentForm
    template_name = "common/form.html"
    success_url = reverse_lazy("department_list")
    roles = ("ADMIN", "HR")


class PositionListView(ReadRoles, ListView):
    model = Position
    template_name = "organization/position_list.html"
    context_object_name = "positions"


class PositionCreateView(RoleRequiredMixin, CreateView):
    model = Position
    form_class = PositionForm
    template_name = "common/form.html"
    success_url = reverse_lazy("position_list")
    roles = ("ADMIN", "HR")
