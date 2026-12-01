from io import BytesIO
from django.core.files.base import ContentFile
from django.http import FileResponse
from django.contrib import messages
from django.http import HttpResponse, Http404
from django.shortcuts import get_object_or_404, redirect
from django.template.loader import render_to_string
from django.urls import reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DetailView, ListView
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from apps.accounts.access import RoleRequiredMixin, has_role
from apps.payroll.models import PayrollDetail, PayrollPeriod, PayrollRun, Payslip
from apps.payroll.services.calculo_nomina import (
    PayrollCalculationError, approve_payroll, calculate_payroll, close_payroll,
)
from apps.payroll.services.calculo_tss import MissingLegalParameter
from .forms import PayrollPeriodForm


class PayrollPeriodListView(RoleRequiredMixin, ListView):
    template_name = "payroll/period_list.html"
    context_object_name = "periods"
    roles = ("ADMIN", "HR", "ACCOUNTANT")
    queryset = PayrollPeriod.objects.select_related("company")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["can_create"] = has_role(self.request.user, "ADMIN", "HR")
        return context


class PayrollPeriodCreateView(RoleRequiredMixin, CreateView):
    form_class = PayrollPeriodForm
    template_name = "common/form.html"
    success_url = reverse_lazy("payroll_period_list")
    roles = ("ADMIN", "HR")

    def form_valid(self, form):
        form.instance.full_clean()
        messages.success(self.request, "Período de nómina creado.")
        return super().form_valid(form)


class PayrollPeriodDetailView(RoleRequiredMixin, DetailView):
    model = PayrollPeriod
    template_name = "payroll/period_detail.html"
    context_object_name = "period"
    roles = ("ADMIN", "HR", "ACCOUNTANT")

    def get_queryset(self):
        return PayrollPeriod.objects.select_related("company").prefetch_related("run__details__employee")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        period = self.object
        context["run"] = getattr(period, "run", None)
        context["can_calculate"] = has_role(self.request.user, "ADMIN", "HR") and period.status in (PayrollPeriod.Status.OPEN, PayrollPeriod.Status.CALCULATED)
        context["can_approve"] = has_role(self.request.user, "ADMIN", "ACCOUNTANT") and period.status == PayrollPeriod.Status.CALCULATED
        context["can_close"] = has_role(self.request.user, "ADMIN", "ACCOUNTANT") and period.status == PayrollPeriod.Status.APPROVED
        context["can_export"] = has_role(self.request.user, "ADMIN", "HR", "ACCOUNTANT") and hasattr(period, "run")
        return context


class CalculatePayrollView(RoleRequiredMixin, View):
    roles = ("ADMIN", "HR")
    def post(self, request, pk):
        period = get_object_or_404(PayrollPeriod, pk=pk)
        try:
            run = calculate_payroll(period.pk, request.user, request)
            messages.success(request, f"Cálculo guardado: neto total RD${run.total_net:,.2f}.")
        except (PayrollCalculationError, MissingLegalParameter, ValueError) as exc:
            messages.error(request, str(exc))
        return redirect("payroll_period_detail", pk=period.pk)


class ApprovePayrollView(RoleRequiredMixin, View):
    roles = ("ADMIN", "ACCOUNTANT")
    def post(self, request, pk):
        period = get_object_or_404(PayrollPeriod, pk=pk)
        try:
            approve_payroll(period.pk, request.user, request)
            messages.success(request, "Nómina aprobada. El siguiente paso es cerrarla.")
        except PayrollCalculationError as exc:
            messages.error(request, str(exc))
        return redirect("payroll_period_detail", pk=period.pk)


class ClosePayrollView(RoleRequiredMixin, View):
    roles = ("ADMIN", "ACCOUNTANT")
    def post(self, request, pk):
        period = get_object_or_404(PayrollPeriod, pk=pk)
        try:
            close_payroll(period.pk, request.user, request)
            messages.success(request, "Nómina cerrada. Sus montos quedan como una instantánea y no se recalculan.")
        except PayrollCalculationError as exc:
            messages.error(request, str(exc))
        return redirect("payroll_period_detail", pk=period.pk)


class MyPayslipListView(RoleRequiredMixin, ListView):
    template_name = "payroll/my_payslips.html"
    context_object_name = "details"
    roles = ("ADMIN", "EMPLOYEE")

    def get_queryset(self):
        if has_role(self.request.user, "ADMIN") and not has_role(self.request.user, "EMPLOYEE"):
            return PayrollDetail.objects.select_related("employee", "run__period").order_by("-run__period__end_date")[:100]
        if not self.request.user.employee_id:
            return PayrollDetail.objects.none()
        return PayrollDetail.objects.filter(
            employee_id=self.request.user.employee_id,
            run__period__status=PayrollPeriod.Status.CLOSED,
        ).select_related("employee", "run__period").order_by("-run__period__end_date")


class PayslipPdfView(RoleRequiredMixin, View):
    roles = ("ADMIN", "HR", "ACCOUNTANT", "EMPLOYEE")

    def get(self, request, pk):
        detail = get_object_or_404(
            PayrollDetail.objects.select_related("employee", "run__period", "employee__company"), pk=pk,
        )
        if detail.run.period.status != PayrollPeriod.Status.CLOSED:
            raise Http404("El volante estará disponible cuando se cierre la nómina.")
        if has_role(request.user, "EMPLOYEE") and not has_role(request.user, "ADMIN", "HR", "ACCOUNTANT"):
            if request.user.employee_id != detail.employee_id:
                raise Http404
        filename = f"volante-{detail.employee.code}-{detail.run.period.end_date}.pdf"
        payslip = Payslip.objects.filter(detail=detail).first()
        if payslip and payslip.file:
            response = FileResponse(payslip.file.open("rb"), content_type="application/pdf")
            response["Content-Disposition"] = f'inline; filename="{filename}"'
            return response
        lines = detail.lines.all().select_related("concept")
        html = render_to_string("payroll/payslip_pdf.html", {"detail": detail, "lines": lines})
        try:
            from weasyprint import HTML
            pdf = HTML(string=html, base_url=request.build_absolute_uri("/")).write_pdf()
        except Exception as exc:
            messages.error(request, f"No se pudo generar el PDF: {exc}")
            return redirect("my_payslips")
        payslip = payslip or Payslip(detail=detail)
        payslip.generated_at = timezone.now()
        payslip.file.save(f"volante-{detail.pk}.pdf", ContentFile(pdf), save=False)
        payslip.save()
        response = HttpResponse(pdf, content_type="application/pdf")
        response["Content-Disposition"] = f'inline; filename="{filename}"'
        return response


class PayrollExcelView(RoleRequiredMixin, View):
    roles = ("ADMIN", "HR", "ACCOUNTANT")

    def get(self, request, pk):
        period = get_object_or_404(PayrollPeriod.objects.select_related("company"), pk=pk)
        if not hasattr(period, "run"):
            raise Http404("El período aún no se ha calculado.")
        wb = Workbook()
        ws = wb.active
        ws.title = "Nómina"
        ws.append(["Código", "Empleado", "Bruto RD$", "AFP", "SFS", "ISR", "Otros descuentos", "Neto RD$", "Aportes patronales"])
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="183153")
        for detail in period.run.details.select_related("employee").select_related("employee__department"):
            contribution = getattr(detail, "employer_contributions", None)
            ws.append([
                detail.employee.code, detail.employee.full_name, float(detail.gross_salary),
                float(detail.afp_employee), float(detail.sfs_employee), float(detail.income_tax),
                float(detail.other_deductions), float(detail.net_pay), float(contribution.total if contribution else 0),
            ])
        for column, width in {"A": 16, "B": 32, "C": 18, "D": 14, "E": 14, "F": 14, "G": 20, "H": 18, "I": 22}.items():
            ws.column_dimensions[column].width = width
        stream = BytesIO()
        wb.save(stream)
        response = HttpResponse(stream.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        response["Content-Disposition"] = f'attachment; filename="nomina-{period.start_date}-{period.end_date}.xlsx"'
        return response
