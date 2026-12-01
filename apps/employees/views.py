from django.contrib import messages
from django.http import FileResponse
from pathlib import Path
from django.views import View
from django.shortcuts import get_object_or_404
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from apps.accounts.access import RoleRequiredMixin, has_role
from .forms import ContractForm, EmployeeForm
from .models import Contract, Employee, EmployeeDocument


class EmployeeListView(LoginRequiredMixin, RoleRequiredMixin, ListView):
    template_name = "employees/employee_list.html"
    context_object_name = "employees"
    roles = ("ADMIN", "HR", "ACCOUNTANT", "SUPERVISOR", "EMPLOYEE")

    def get_queryset(self):
        qs = Employee.objects.select_related("company", "department")
        user = self.request.user
        if has_role(user, "ADMIN", "HR", "ACCOUNTANT"):
            return qs
        if has_role(user, "SUPERVISOR") and user.employee_id:
            departments = user.employee.managed_departments.values_list("id", flat=True)
            return qs.filter(department_id__in=departments)
        if has_role(user, "EMPLOYEE") and user.employee_id:
            return qs.filter(pk=user.employee_id)
        return qs.none()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        context["can_edit"] = has_role(user, "ADMIN", "HR")
        context["show_salary"] = has_role(user, "ADMIN", "HR", "ACCOUNTANT", "EMPLOYEE")
        context["show_national_id"] = has_role(user, "ADMIN", "HR")
        return context


class EmployeeDetailView(LoginRequiredMixin, RoleRequiredMixin, DetailView):
    model = Employee
    template_name = "employees/employee_detail.html"
    roles = ("ADMIN", "HR", "ACCOUNTANT", "SUPERVISOR", "EMPLOYEE")

    def get_queryset(self):
        qs = Employee.objects.select_related("company", "department").prefetch_related("contracts")
        user = self.request.user
        if has_role(user, "ADMIN", "HR", "ACCOUNTANT"):
            return qs
        if has_role(user, "SUPERVISOR") and user.employee_id:
            return qs.filter(department__manager_id=user.employee_id)
        if has_role(user, "EMPLOYEE") and user.employee_id:
            return qs.filter(pk=user.employee_id)
        return qs.none()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["show_salary"] = has_role(self.request.user, "ADMIN", "HR", "ACCOUNTANT", "EMPLOYEE")
        context["can_edit"] = has_role(self.request.user, "ADMIN", "HR")
        context["documents"] = self.object.documents.all() if context["can_edit"] else []
        return context


class EmployeeCreateView(RoleRequiredMixin, CreateView):
    model = Employee
    form_class = EmployeeForm
    template_name = "common/form.html"
    success_url = reverse_lazy("employee_list")
    roles = ("ADMIN", "HR")

    def form_valid(self, form):
        messages.success(self.request, "Empleado registrado.")
        return super().form_valid(form)


class EmployeeUpdateView(RoleRequiredMixin, UpdateView):
    model = Employee
    form_class = EmployeeForm
    template_name = "common/form.html"
    success_url = reverse_lazy("employee_list")
    roles = ("ADMIN", "HR")


class ContractCreateView(RoleRequiredMixin, CreateView):
    model = Contract
    form_class = ContractForm
    template_name = "common/form.html"
    success_url = reverse_lazy("employee_list")
    roles = ("ADMIN", "HR")


class EmployeeDocumentDownloadView(RoleRequiredMixin, View):
    roles = ("ADMIN", "HR", "ACCOUNTANT", "SUPERVISOR", "EMPLOYEE")

    def get(self, request, pk):
        document = get_object_or_404(EmployeeDocument.objects.select_related("employee__department"), pk=pk)
        user = request.user
        allowed = has_role(user, "ADMIN", "HR", "ACCOUNTANT")
        if has_role(user, "SUPERVISOR") and user.employee_id:
            allowed = allowed or document.employee.department.manager_id == user.employee_id
        if has_role(user, "EMPLOYEE") and user.employee_id:
            allowed = allowed or document.employee_id == user.employee_id
        if not allowed:
            from django.http import Http404
            raise Http404
        return FileResponse(
            document.file.open("rb"),
            as_attachment=True,
            filename=Path(document.file.name).name,
        )
