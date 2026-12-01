from django.urls import path
from .views import (
    ApprovePayrollView, CalculatePayrollView, ClosePayrollView, MyPayslipListView,
    PayrollExcelView, PayrollPeriodCreateView, PayrollPeriodDetailView,
    PayrollPeriodListView, PayslipPdfView,
)

urlpatterns = [
    path("periodos/", PayrollPeriodListView.as_view(), name="payroll_period_list"),
    path("periodos/nuevo/", PayrollPeriodCreateView.as_view(), name="payroll_period_create"),
    path("periodos/<int:pk>/", PayrollPeriodDetailView.as_view(), name="payroll_period_detail"),
    path("periodos/<int:pk>/calcular/", CalculatePayrollView.as_view(), name="payroll_calculate"),
    path("periodos/<int:pk>/aprobar/", ApprovePayrollView.as_view(), name="payroll_approve"),
    path("periodos/<int:pk>/cerrar/", ClosePayrollView.as_view(), name="payroll_close"),
    path("periodos/<int:pk>/excel/", PayrollExcelView.as_view(), name="payroll_excel"),
    path("mis-volantes/", MyPayslipListView.as_view(), name="my_payslips"),
    path("volantes/<int:pk>/pdf/", PayslipPdfView.as_view(), name="payslip_pdf"),
]
