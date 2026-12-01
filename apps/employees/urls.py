from django.urls import path
from .views import ContractCreateView, EmployeeCreateView, EmployeeDetailView, EmployeeDocumentDownloadView, EmployeeListView, EmployeeUpdateView

urlpatterns = [
    path("", EmployeeListView.as_view(), name="employee_list"),
    path("nuevo/", EmployeeCreateView.as_view(), name="employee_create"),
    path("<int:pk>/", EmployeeDetailView.as_view(), name="employee_detail"),
    path("documentos/<int:pk>/descarga/", EmployeeDocumentDownloadView.as_view(), name="employee_document_download"),
    path("<int:pk>/editar/", EmployeeUpdateView.as_view(), name="employee_update"),
    path("contratos/nuevo/", ContractCreateView.as_view(), name="contract_create"),
]
