from datetime import date
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.utils import timezone
from django.test import override_settings
from django.urls import reverse
from django.contrib.auth.models import Group
from django.test import Client

from apps.accounts.models import AuditLog
from apps.employees.models import Contract, Employee
from apps.novelties.models import Absence, BonusCommission, Loan, ManualAdjustment, Overtime
from apps.organization.models import Company, Department, Position
from apps.payroll.models import EmployerContribution, PayrollDetail, PayrollLine, PayrollPeriod, PayrollRun
from apps.parameters.models import LeaveType, OvertimeRule, PayrollConcept, WorkCalculationParameter
from apps.payroll.services.calculo_isr import calculate_annual_isr
from apps.payroll.services.calculo_nomina import approve_payroll, calculate_payroll, close_payroll
from apps.payroll.services.calculo_tss import calculate_tss

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def reference_parameters():
    call_command("load_reference_parameters", verbosity=0)


@pytest.fixture
def payroll_case():
    call_command("load_reference_parameters", verbosity=0)
    company = Company.objects.create(legal_name="Empresa de prueba", rnc="101000001", srl_risk_extra=Decimal("0.001"))
    department = Department.objects.create(company=company, name="Administración")
    position = Position.objects.create(name="Analista")
    employee = Employee.objects.create(
        company=company, department=department, code="E-001", national_id="00000000001",
        first_name="Ana", last_name="Prueba", email="ana@example.test", hire_date=date(2025, 1, 1),
    )
    contract = Contract.objects.create(
        employee=employee, position=position, kind=Contract.Kind.PERMANENT,
        salary=Decimal("40000.00"), frequency=Contract.Frequency.MONTHLY,
        start_date=date(2025, 1, 1), is_current=True,
    )
    user = get_user_model().objects.create_user(
        username="contadora", email="contadora@example.test", password="PruebaSegura-2026!",
    )
    period = PayrollPeriod.objects.create(
        company=company, period_type=PayrollPeriod.Type.MONTHLY,
        start_date=date(2026, 12, 1), end_date=date(2026, 12, 31), payment_date=date(2026, 12, 31),
    )
    return {"company": company, "department": department, "position": position,
            "employee": employee, "contract": contract, "user": user, "period": period}


def test_2026_isr_scale_has_exemption_and_progressive_rate():
    assert calculate_annual_isr(Decimal("416220.00"), 2026) == Decimal("0.00")
    assert calculate_annual_isr(Decimal("500000.00"), 2026) == Decimal("12567.00")


def test_2027_isr_scale_uses_new_top_bracket():
    assert calculate_annual_isr(Decimal("480000.00"), 2027) == Decimal("0.00")
    assert calculate_annual_isr(Decimal("5000000.00"), 2027) == Decimal("1102250.00")


def test_tss_respects_effective_salary_caps(payroll_case):
    company = payroll_case["company"]
    result = calculate_tss(Decimal("500000.00"), date(2026, 12, 31), company, periods_per_year=12)
    assert result["AFP"]["base"] == Decimal("464460.00")
    assert result["SFS"]["base"] == Decimal("232230.00")
    assert result["SRL"]["base"] == Decimal("92892.00")


def test_monthly_payroll_calculates_and_snapshots_amounts(payroll_case):
    case = payroll_case
    run = calculate_payroll(case["period"].pk, case["user"])
    detail = PayrollDetail.objects.get(run=run, employee=case["employee"])
    contributions = EmployerContribution.objects.get(detail=detail)
    assert detail.gross_salary == Decimal("40000.00")
    assert detail.afp_employee == Decimal("1148.00")
    assert detail.sfs_employee == Decimal("1216.00")
    assert detail.income_tax == Decimal("442.65")
    assert detail.net_pay == Decimal("37193.35")
    assert contributions.total == Decimal("6516.00")
    assert case["period"].__class__.objects.get(pk=case["period"].pk).status == PayrollPeriod.Status.CALCULATED
    assert AuditLog.objects.filter(action="CALCULATE", actor=case["user"]).exists()


def test_loan_balance_changes_only_when_payroll_is_closed(payroll_case):
    case = payroll_case
    loan = Loan.objects.create(
        employee=case["employee"], total_amount=Decimal("1000.00"),
        installment_amount=Decimal("100.00"), balance=Decimal("1000.00"), start_date=date(2026, 1, 1),
    )
    run = calculate_payroll(case["period"].pk, case["user"])
    loan.refresh_from_db()
    assert loan.balance == Decimal("1000.00")
    approve_payroll(case["period"].pk, case["user"])
    close_payroll(case["period"].pk, case["user"])
    loan.refresh_from_db()
    assert loan.balance == Decimal("900.00")
    run.period.refresh_from_db()
    assert run.period.status == PayrollPeriod.Status.CLOSED


def test_monthly_run_does_not_create_empty_detail_for_biweekly_contract(payroll_case):
    case = payroll_case
    other = Employee.objects.create(
        company=case["company"], department=case["department"], code="E-002",
        national_id="00000000002", first_name="Luis", last_name="Quincenal",
        email="luis@example.test", hire_date=date(2025, 1, 1),
    )
    Contract.objects.create(
        employee=other, position=case["position"], kind=Contract.Kind.PERMANENT,
        salary=Decimal("20000.00"), frequency=Contract.Frequency.BIWEEKLY,
        start_date=date(2025, 1, 1), is_current=True,
    )
    run = calculate_payroll(case["period"].pk, case["user"])
    assert run.details.count() == 1
    assert run.details.get().employee_id == case["employee"].pk


def test_christmas_bonus_counts_closed_december_payroll_before_payment(payroll_case):
    case = payroll_case
    ordinary_period = PayrollPeriod.objects.create(
        company=case["company"], period_type=PayrollPeriod.Type.BIWEEKLY,
        start_date=date(2026, 12, 1), end_date=date(2026, 12, 15),
        payment_date=date(2026, 12, 15), status=PayrollPeriod.Status.CLOSED,
    )
    ordinary_run = PayrollRun.objects.create(
        period=ordinary_period, created_by=case["user"], closed_at=timezone.now(),
    )
    ordinary_detail = PayrollDetail.objects.create(
        run=ordinary_run, employee=case["employee"], gross_salary=Decimal("20000.00"),
    )
    salary_concept = PayrollConcept.objects.get(code="salary")
    PayrollLine.objects.create(
        detail=ordinary_detail, concept=salary_concept, code="SALARY", description="Salario quincenal",
        kind=PayrollLine.Kind.EARNING, amount=Decimal("20000.00"),
    )
    bonus_period = PayrollPeriod.objects.create(
        company=case["company"], period_type=PayrollPeriod.Type.CHRISTMAS_BONUS,
        start_date=date(2026, 12, 16), end_date=date(2026, 12, 20), payment_date=date(2026, 12, 20),
    )
    run = calculate_payroll(bonus_period.pk, case["user"])
    detail = run.details.get(employee=case["employee"])
    assert detail.gross_salary == Decimal("1666.67")
    assert detail.income_tax == Decimal("0.00")


def test_biweekly_payroll_uses_twenty_four_periods(payroll_case):
    case = payroll_case
    case["contract"].frequency = Contract.Frequency.BIWEEKLY
    case["contract"].salary = Decimal("20000.00")
    case["contract"].save()
    case["period"].period_type = PayrollPeriod.Type.BIWEEKLY
    case["period"].start_date = date(2026, 12, 1)
    case["period"].end_date = date(2026, 12, 15)
    case["period"].payment_date = date(2026, 12, 15)
    case["period"].save()
    run = calculate_payroll(case["period"].pk, case["user"])
    detail = run.details.get(employee=case["employee"])
    assert detail.gross_salary == Decimal("20000.00")
    assert detail.afp_employee == Decimal("574.00")
    assert detail.sfs_employee == Decimal("608.00")
    assert detail.income_tax == Decimal("221.33")
    assert detail.net_pay == Decimal("18596.67")


def test_approved_commission_is_included_in_tax_and_infotep_bases(payroll_case):
    case = payroll_case
    commission = PayrollConcept.objects.get(code="commission")
    BonusCommission.objects.create(
        employee=case["employee"], period=case["period"], concept=commission,
        amount=Decimal("10000.00"), description="Comisión aprobada", approved=True,
    )
    run = calculate_payroll(case["period"].pk, case["user"])
    detail = run.details.get(employee=case["employee"])
    contributions = EmployerContribution.objects.get(detail=detail)
    assert detail.gross_salary == Decimal("50000.00")
    assert detail.afp_employee == Decimal("1435.00")
    assert detail.sfs_employee == Decimal("1520.00")
    assert detail.income_tax == Decimal("1854.00")
    assert contributions.infotep == Decimal("500.00")


def test_unpaid_absence_requires_effective_work_divisor(payroll_case):
    case = payroll_case
    WorkCalculationParameter.objects.create(
        effective_from=date(2026, 1, 1), monthly_work_days=Decimal("20.00"),
        hours_per_work_day=Decimal("8.00"), source="Parámetro de prueba",
    )
    leave_type = LeaveType.objects.create(name="Permiso no pagado", paid=False)
    Absence.objects.create(
        employee=case["employee"], leave_type=leave_type,
        start_date=date(2026, 12, 10), end_date=date(2026, 12, 10),
        days=Decimal("1.00"), approved=True,
    )
    run = calculate_payroll(case["period"].pk, case["user"])
    detail = run.details.get(employee=case["employee"])
    assert detail.gross_salary == Decimal("40000.00")
    assert detail.other_deductions == Decimal("2000.00")
    # TSS and ISR are now computed on 38,000 (salary minus the unpaid day).
    assert detail.net_pay == Decimal("35593.82")


def test_approved_overtime_uses_effective_multiplier(payroll_case):
    case = payroll_case
    WorkCalculationParameter.objects.create(
        effective_from=date(2026, 1, 1), monthly_work_days=Decimal("20.00"),
        hours_per_work_day=Decimal("8.00"), source="Parámetro de prueba",
    )
    OvertimeRule.objects.create(
        category="DAY", multiplier=Decimal("1.500"), effective_from=date(2026, 1, 1),
        source="Regla revisada de prueba",
    )
    Overtime.objects.create(
        employee=case["employee"], date=date(2026, 12, 10), hours=Decimal("1.00"),
        category="DAY", approved=True,
    )
    run = calculate_payroll(case["period"].pk, case["user"])
    detail = run.details.get(employee=case["employee"])
    overtime = detail.lines.get(code="OVERTIME")
    assert overtime.amount == Decimal("375.00")
    assert detail.gross_salary == Decimal("40375.00")
    assert detail.net_pay == Decimal("37512.10")


def test_approved_manual_deduction_reduces_net_pay(payroll_case):
    case = payroll_case
    deduction = PayrollConcept.objects.get(code="cooperative")
    ManualAdjustment.objects.create(
        employee=case["employee"], period=case["period"], concept=deduction,
        amount=Decimal("500.00"), description="Cooperativa", approved=True,
    )
    run = calculate_payroll(case["period"].pk, case["user"])
    detail = run.details.get(employee=case["employee"])
    assert detail.other_deductions == Decimal("500.00")
    assert detail.net_pay == Decimal("36693.35")


def test_closed_payslip_is_generated_and_saved_privately(payroll_case, tmp_path):
    case = payroll_case
    run = calculate_payroll(case["period"].pk, case["user"])
    approve_payroll(case["period"].pk, case["user"])
    close_payroll(case["period"].pk, case["user"])
    detail = run.details.get(employee=case["employee"])
    call_command("create_roles", verbosity=0)
    case["user"].groups.add(Group.objects.get(name="Contador"))
    client = Client()
    client.force_login(case["user"])
    with override_settings(MEDIA_ROOT=tmp_path):
        response = client.get(reverse("payslip_pdf", args=[detail.pk]), HTTP_HOST="localhost")
        assert response.status_code == 200
        assert response["Content-Type"] == "application/pdf"
        assert response.content.startswith(b"%PDF-")
        payslip = detail.payslip
        assert payslip.generated_at is not None
        assert payslip.file.name.startswith("payslips/")


def test_payroll_excel_export_returns_workbook(payroll_case):
    case = payroll_case
    run = calculate_payroll(case["period"].pk, case["user"])
    call_command("create_roles", verbosity=0)
    case["user"].groups.add(Group.objects.get(name="Contador"))
    client = Client()
    client.force_login(case["user"])
    response = client.get(reverse("payroll_excel", args=[case["period"].pk]), HTTP_HOST="localhost")
    assert response.status_code == 200
    assert response["Content-Type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert response.content.startswith(b"PK")


def _work_rule():
    WorkCalculationParameter.objects.create(
        effective_from=date(2026, 1, 1), monthly_work_days=Decimal("20.00"),
        hours_per_work_day=Decimal("8.00"), source="Parámetro de prueba",
    )


def test_unpaid_absence_lowers_tss_and_isr_bases(payroll_case):
    case = payroll_case
    _work_rule()
    leave_type = LeaveType.objects.create(name="Permiso no pagado", paid=False)
    Absence.objects.create(
        employee=case["employee"], leave_type=leave_type,
        start_date=date(2026, 12, 10), end_date=date(2026, 12, 10),
        days=Decimal("1.00"), approved=True,
    )
    run = calculate_payroll(case["period"].pk, case["user"])
    detail = run.details.get(employee=case["employee"])
    assert detail.tss_base == Decimal("38000.00")
    assert detail.afp_employee == Decimal("1090.60")
    assert detail.sfs_employee == Decimal("1155.20")


def test_absence_spanning_two_periods_is_prorated(payroll_case):
    case = payroll_case
    _work_rule()
    leave_type = LeaveType.objects.create(name="Permiso no pagado", paid=False)
    # 10 calendar days recorded as 10 days: 5 fall in November, 5 in December.
    Absence.objects.create(
        employee=case["employee"], leave_type=leave_type,
        start_date=date(2026, 11, 26), end_date=date(2026, 12, 5),
        days=Decimal("10.00"), approved=True,
    )
    run = calculate_payroll(case["period"].pk, case["user"])
    line = run.details.get(employee=case["employee"]).lines.get(code="UNPAID_ABSENCE")
    assert line.amount == Decimal("10000.00")  # 5 days x 2,000


def _closed_ordinary_detail(case, lines):
    period = PayrollPeriod.objects.create(
        company=case["company"], period_type=PayrollPeriod.Type.BIWEEKLY,
        start_date=date(2026, 12, 1), end_date=date(2026, 12, 15),
        payment_date=date(2026, 12, 15), status=PayrollPeriod.Status.CLOSED,
    )
    run = PayrollRun.objects.create(period=period, created_by=case["user"], closed_at=timezone.now())
    detail = PayrollDetail.objects.create(run=run, employee=case["employee"])
    for code, kind, amount in lines:
        PayrollLine.objects.create(detail=detail, code=code, description=code, kind=kind, amount=Decimal(amount))
    return detail


def _christmas_period(case):
    return PayrollPeriod.objects.create(
        company=case["company"], period_type=PayrollPeriod.Type.CHRISTMAS_BONUS,
        start_date=date(2026, 12, 16), end_date=date(2026, 12, 20), payment_date=date(2026, 12, 20),
    )


def test_christmas_bonus_uses_only_ordinary_salary(payroll_case):
    case = payroll_case
    _closed_ordinary_detail(case, [
        ("SALARY", PayrollLine.Kind.EARNING, "24000.00"),
        ("OVERTIME", PayrollLine.Kind.EARNING, "6000.00"),
        ("BONUS", PayrollLine.Kind.EARNING, "12000.00"),
        ("UNPAID_ABSENCE", PayrollLine.Kind.DEDUCTION, "1200.00"),
    ])
    run = calculate_payroll(_christmas_period(case).pk, case["user"])
    assert run.details.get(employee=case["employee"]).gross_salary == Decimal("1900.00")


def test_christmas_bonus_does_not_deduct_loans(payroll_case):
    case = payroll_case
    Loan.objects.create(
        employee=case["employee"], total_amount=Decimal("1000.00"),
        installment_amount=Decimal("100.00"), balance=Decimal("1000.00"), start_date=date(2026, 1, 1),
    )
    # No closed payrolls: the bonus is zero and must not fail because of the loan.
    run = calculate_payroll(_christmas_period(case).pk, case["user"])
    detail = run.details.get(employee=case["employee"])
    assert detail.net_pay == Decimal("0.00")
    assert not detail.lines.filter(code="LOAN").exists()


def test_employee_hired_mid_period_gets_prorated_salary(payroll_case):
    case = payroll_case
    case["employee"].hire_date = date(2026, 12, 17)  # 15 of 31 days
    case["employee"].save()
    run = calculate_payroll(case["period"].pk, case["user"])
    assert run.details.get(employee=case["employee"]).gross_salary == Decimal("19354.84")


def test_employee_terminated_in_period_gets_last_prorated_salary(payroll_case):
    case = payroll_case
    case["employee"].status = Employee.Status.RETIRED
    case["employee"].termination_date = date(2026, 12, 10)  # 10 of 31 days
    case["employee"].save()
    case["contract"].is_current = False
    case["contract"].end_date = date(2026, 12, 10)
    case["contract"].save()
    run = calculate_payroll(case["period"].pk, case["user"])
    assert run.details.get(employee=case["employee"]).gross_salary == Decimal("12903.23")


def test_employee_terminated_before_period_is_excluded(payroll_case):
    case = payroll_case
    other = Employee.objects.create(
        company=case["company"], department=case["department"], code="E-003",
        national_id="00000000003", first_name="Eva", last_name="Salida",
        hire_date=date(2025, 1, 1), termination_date=date(2026, 11, 30), status=Employee.Status.RETIRED,
    )
    run = calculate_payroll(case["period"].pk, case["user"])
    assert not run.details.filter(employee=other).exists()


def test_loan_installment_is_not_reserved_twice_by_open_periods(payroll_case):
    case = payroll_case
    case["contract"].frequency = Contract.Frequency.BIWEEKLY
    case["contract"].salary = Decimal("20000.00")
    case["contract"].save()
    loan = Loan.objects.create(
        employee=case["employee"], total_amount=Decimal("150.00"),
        installment_amount=Decimal("100.00"), balance=Decimal("150.00"), start_date=date(2026, 1, 1),
    )
    first = PayrollPeriod.objects.create(
        company=case["company"], period_type=PayrollPeriod.Type.BIWEEKLY,
        start_date=date(2026, 11, 1), end_date=date(2026, 11, 15), payment_date=date(2026, 11, 15),
    )
    second = PayrollPeriod.objects.create(
        company=case["company"], period_type=PayrollPeriod.Type.BIWEEKLY,
        start_date=date(2026, 11, 16), end_date=date(2026, 11, 30), payment_date=date(2026, 11, 30),
    )
    calculate_payroll(first.pk, case["user"])
    run = calculate_payroll(second.pk, case["user"])
    assert run.details.get().lines.get(code="LOAN").amount == Decimal("50.00")
    for period in (first, second):
        approve_payroll(period.pk, case["user"])
        close_payroll(period.pk, case["user"])
    loan.refresh_from_db()
    assert loan.balance == Decimal("0.00")
    assert loan.status == Loan.Status.PAID


def test_admin_cannot_modify_calculated_or_closed_payroll(payroll_case):
    from django.contrib import admin as django_admin
    from django.test import RequestFactory
    from apps.novelties.models import LoanDeduction

    case = payroll_case
    superuser = get_user_model().objects.create_superuser(
        username="root", email="root@example.test", password="PruebaSegura-2026!",
    )
    request = RequestFactory().get("/admin/")
    request.user = superuser
    period = case["period"]
    period_admin = django_admin.site._registry[PayrollPeriod]
    assert period_admin.has_change_permission(request, period)
    assert "status" in period_admin.get_readonly_fields(request, period)

    run = calculate_payroll(period.pk, case["user"])
    approve_payroll(period.pk, case["user"])
    close_payroll(period.pk, case["user"])
    period.refresh_from_db()
    detail = run.details.get()
    assert not period_admin.has_change_permission(request, period)
    assert not period_admin.has_delete_permission(request, period)
    for model, obj in (
        (PayrollRun, run), (PayrollDetail, detail), (PayrollLine, detail.lines.first()),
        (EmployerContribution, detail.employer_contributions), (LoanDeduction, None),
    ):
        model_admin = django_admin.site._registry[model]
        assert not model_admin.has_add_permission(request)
        assert not model_admin.has_change_permission(request, obj)
        assert not model_admin.has_delete_permission(request, obj)
        assert model_admin.has_view_permission(request, obj)
