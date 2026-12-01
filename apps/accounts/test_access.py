import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.urls import reverse
from datetime import date
from apps.employees.models import Employee
from apps.organization.models import Company, Department

pytestmark = pytest.mark.django_db


def test_login_accepts_email_and_username(client):
    user = get_user_model().objects.create_user(
        username="rrhh_user", email="rrhh@example.test", password="ClaveLarga-Prueba2026!",
    )
    call_command("create_roles", verbosity=0)
    user.groups.add(Group.objects.get(name="RRHH"))
    login_page = client.get(reverse("login"), HTTP_HOST="localhost")
    assert login_page.status_code == 200
    payload = {
        "email_two_factor_login_view-current_step": "auth",
        "auth-username": user.email,
        "auth-password": "ClaveLarga-Prueba2026!",
    }
    response = client.post(reverse("login"), payload, follow=True, HTTP_HOST="localhost")
    assert response.status_code == 200
    assert response.request["PATH_INFO"] == reverse("dashboard")


def test_programmer_cannot_open_employee_records(client):
    user = get_user_model().objects.create_user(
        username="soporte", email="soporte@example.test", password="ClaveLarga-Prueba2026!",
    )
    call_command("create_roles", verbosity=0)
    user.groups.add(Group.objects.get(name="Programador"))
    client.force_login(user)
    response = client.get(reverse("employee_list"), HTTP_HOST="localhost")
    assert response.status_code == 403


def test_failed_login_attempts_are_limited(client):
    payload = {
        "email_two_factor_login_view-current_step": "auth",
        "auth-username": "persona-inexistente",
        "auth-password": "incorrecta",
    }
    client.get(reverse("login"), HTTP_HOST="localhost")
    for _ in range(5):
        response = client.post(reverse("login"), payload, HTTP_HOST="localhost")
    assert response.status_code == 429


def test_programmer_can_open_technical_dashboard_and_has_only_safe_admin_reads(client):
    user = get_user_model().objects.create_user(
        username="soporte", email="soporte@example.test", password="ClaveLarga-Prueba2026!",
    )
    call_command("create_roles", verbosity=0)
    user.groups.add(Group.objects.get(name="Programador"))
    user = get_user_model().objects.get(pk=user.pk)
    assert user.has_perm("accounts.view_user")
    assert user.has_perm("parameters.view_minimumwage")
    assert not user.has_perm("employees.view_employee")
    client.force_login(user)
    assert client.get(reverse("technical_dashboard"), HTTP_HOST="localhost").status_code == 200
    assert client.get(reverse("employee_list"), HTTP_HOST="localhost").status_code == 403


def test_admin_requires_verified_two_factor_session(client):
    user = get_user_model().objects.create_superuser(
        username="root", email="root@example.test", password="ClaveLarga-Prueba2026!",
    )
    client.force_login(user)
    response = client.get(reverse("admin:index"), HTTP_HOST="localhost")
    assert response.status_code == 302
    assert "/admin/login/" in response.url
    two_factor = client.get(response.url, HTTP_HOST="localhost")
    assert two_factor.status_code == 302
    assert "/account/login/" in two_factor.url


def test_password_login_for_admin_starts_totp_enrollment(client):
    admin = get_user_model().objects.create_superuser(
        username="admin_totp", email="admin-totp@example.test", password="ClaveLarga-Prueba2026!",
    )
    response = client.get(reverse("admin:index"), HTTP_HOST="localhost")
    admin_login = client.get(response.url, HTTP_HOST="localhost")
    assert admin_login.status_code == 302
    assert "/account/login/" in admin_login.url
    login_page = client.get(admin_login.url, HTTP_HOST="localhost")
    assert login_page.status_code == 200
    post_data = {
        "email_two_factor_login_view-current_step": "auth",
        "auth-username": admin.email,
        "auth-password": "ClaveLarga-Prueba2026!",
    }
    password_response = client.post(admin_login.url, post_data, HTTP_HOST="localhost")
    assert password_response.status_code == 302
    assert "/account/two_factor/setup/" in password_response.url
    setup_page = client.get(password_response.url, HTTP_HOST="localhost")
    assert setup_page.status_code == 200


def test_supervisor_sees_only_managed_department(client):
    company = Company.objects.create(legal_name="Empresa supervisada", rnc="101000002")
    own_department = Department.objects.create(company=company, name="Operaciones")
    other_department = Department.objects.create(company=company, name="Finanzas")
    supervisor = Employee.objects.create(
        company=company, department=other_department, code="S-001", national_id="00000000003",
        first_name="Sonia", last_name="Supervisora", hire_date=date(2025, 1, 1),
    )
    own_department.manager = supervisor
    own_department.save()
    managed = Employee.objects.create(
        company=company, department=own_department, code="E-010", national_id="00000000004",
        first_name="María", last_name="Operaciones", hire_date=date(2025, 1, 1),
    )
    hidden = Employee.objects.create(
        company=company, department=other_department, code="E-011", national_id="00000000005",
        first_name="Pedro", last_name="Finanzas", hire_date=date(2025, 1, 1),
    )
    user = get_user_model().objects.create_user(
        username="supervisor", email="supervisor@example.test", password="ClaveLarga-Prueba2026!", employee=supervisor,
    )
    call_command("create_roles", verbosity=0)
    user.groups.add(Group.objects.get(name="Supervisor"))
    client.force_login(user)
    response = client.get(reverse("employee_list"), HTTP_HOST="localhost")
    assert response.status_code == 200
    assert list(response.context["employees"]) == [managed]
    assert client.get(reverse("employee_detail", args=[hidden.pk]), HTTP_HOST="localhost").status_code == 404
