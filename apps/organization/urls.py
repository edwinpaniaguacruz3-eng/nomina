from django.urls import path
from .views import CompanyCreateView, CompanyListView, DepartmentCreateView, DepartmentListView, PositionCreateView, PositionListView

urlpatterns = [
    path("empresas/", CompanyListView.as_view(), name="company_list"),
    path("empresas/nueva/", CompanyCreateView.as_view(), name="company_create"),
    path("departamentos/", DepartmentListView.as_view(), name="department_list"),
    path("departamentos/nuevo/", DepartmentCreateView.as_view(), name="department_create"),
    path("puestos/", PositionListView.as_view(), name="position_list"),
    path("puestos/nuevo/", PositionCreateView.as_view(), name="position_create"),
]
