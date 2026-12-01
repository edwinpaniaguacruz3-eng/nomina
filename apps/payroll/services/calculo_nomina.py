from decimal import Decimal
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import AuditLog
from apps.employees.models import Contract, Employee
from apps.novelties.models import Absence, BonusCommission, Loan, LoanDeduction, ManualAdjustment, Overtime
from apps.parameters.models import OvertimeRule, PayrollConcept, WorkCalculationParameter
from apps.payroll.models import EmployerContribution, PayrollDetail, PayrollLine, PayrollPeriod, PayrollRun
from .calculo_isr import calculate_period_isr
from .calculo_tss import MissingLegalParameter, active_parameter, calculate_tss, money


class PayrollCalculationError(ValueError):
    pass


SYSTEM_CONCEPTS = {
    "SALARY": ("Salario base", "EARNING", True, True, True),
    "OVERTIME": ("Horas extra", "EARNING", True, False, False),
    "REGALIA": ("Regalía pascual", "EARNING", False, False, False),
    "UNPAID_ABSENCE": ("Ausencia no pagada", "DEDUCTION", False, False, False),
    "LOAN": ("Cuota de préstamo", "DEDUCTION", False, False, False),
    "AFP_EMPLOYEE": ("AFP trabajador", "DEDUCTION", False, False, False),
    "SFS_EMPLOYEE": ("SFS trabajador", "DEDUCTION", False, False, False),
    "ISR": ("ISR", "DEDUCTION", False, False, False),
    "AFP_EMPLOYER": ("AFP patronal", "EMPLOYER", False, False, False),
    "SFS_EMPLOYER": ("SFS patronal", "EMPLOYER", False, False, False),
    "SRL": ("Riesgos laborales", "EMPLOYER", False, False, False),
    "INFOTEP": ("INFOTEP", "EMPLOYER", False, False, False),
    "INFOTEP_EMPLOYEE": ("INFOTEP trabajador", "DEDUCTION", False, False, False),
}


def system_concept(code):
    name, kind, isr, tss, infotep = SYSTEM_CONCEPTS[code]
    concept, _ = PayrollConcept.objects.get_or_create(
        code=code.lower(),
        defaults={"name": name, "kind": kind, "taxable_for_isr": isr,
                  "contributes_to_tss": tss, "contributes_to_infotep": infotep},
    )
    return concept


def add_line(detail, code, description, kind, amount, concept=None):
    amount = money(amount)
    if amount <= 0:
        return None
    return PayrollLine.objects.create(
        detail=detail, code=code, description=description, kind=kind,
        amount=amount, concept=concept,
    )


def _monthly_salary(contract):
    return contract.salary if contract.frequency == Contract.Frequency.MONTHLY else contract.salary * Decimal("2")


def _period_salary(contract, period):
    monthly = _monthly_salary(contract)
    return monthly if period.period_type == PayrollPeriod.Type.MONTHLY else money(monthly / Decimal("2"))


def _contract_for(employee, period):
    # Prefer the current contract; an employee who left during the period may
    # already have it marked as not current, so fall back to the one in force.
    return Contract.objects.filter(
        employee=employee, start_date__lte=period.end_date,
    ).filter(models_q_contract(period)).order_by("-is_current", "-start_date").first()


def _days_inclusive(start, end):
    return Decimal((end - start).days + 1)


def _worked_fraction(employee, period):
    """Share of the period's calendar days between hire and termination dates."""
    start = max(period.start_date, employee.hire_date)
    end = min(period.end_date, employee.termination_date or period.end_date)
    if end < start:
        return Decimal("0")
    return _days_inclusive(start, end) / _days_inclusive(period.start_date, period.end_date)


def _absence_days_in_period(absence, period):
    """Prorate the recorded days of an absence to the part inside the period."""
    start = max(absence.start_date, period.start_date)
    end = min(absence.end_date, period.end_date)
    if end < start:
        return Decimal("0")
    total = _days_inclusive(absence.start_date, absence.end_date)
    if total <= 0:
        return Decimal("0")
    return absence.days * _days_inclusive(start, end) / total


def _loan_available_balance(loan, run):
    """Balance minus installments already reserved by other runs not yet closed."""
    reserved = sum((d.amount for d in LoanDeduction.objects.filter(loan=loan).exclude(
        payroll_detail__run=run,
    ).exclude(payroll_detail__run__closed_at__isnull=False)), Decimal("0"))
    return max(Decimal("0"), loan.balance - reserved)


def models_q_contract(period):
    from django.db.models import Q
    return Q(end_date__isnull=True) | Q(end_date__gte=period.start_date)


def _period_count(period):
    if period.period_type == PayrollPeriod.Type.BIWEEKLY:
        return 24
    if period.period_type == PayrollPeriod.Type.MONTHLY:
        return 12
    return 1


def _regalia_amount(employee, year, cutoff_date):
    year_start = timezone.datetime(year, 1, 1).date()
    prior_details = PayrollDetail.objects.filter(
        employee=employee, run__period__end_date__gte=year_start,
        run__period__end_date__lte=cutoff_date,
        run__period__payment_date__lte=cutoff_date,
        run__period__period_type__in=[PayrollPeriod.Type.MONTHLY, PayrollPeriod.Type.BIWEEKLY],
        run__period__status=PayrollPeriod.Status.CLOSED,
    )
    # Art. 219 CT: the base is the ordinary salary. Overtime, bonuses and
    # commissions are excluded, and unpaid absences reduce what was earned.
    lines = PayrollLine.objects.filter(detail__in=prior_details)
    salary = sum((line.amount for line in lines.filter(kind=PayrollLine.Kind.EARNING, code="SALARY")), Decimal("0"))
    unpaid = sum((line.amount for line in lines.filter(kind=PayrollLine.Kind.DEDUCTION, code="UNPAID_ABSENCE")), Decimal("0"))
    return money(max(Decimal("0"), salary - unpaid) / Decimal("12"))


@transaction.atomic
def calculate_payroll(period_id, actor, request=None):
    period = PayrollPeriod.objects.select_for_update().select_related("company").get(pk=period_id)
    if period.status in (PayrollPeriod.Status.APPROVED, PayrollPeriod.Status.CLOSED):
        raise PayrollCalculationError("Una nómina aprobada o cerrada no se puede recalcular.")
    run, _ = PayrollRun.objects.get_or_create(period=period, defaults={"created_by": actor})
    if run.approved_at or run.closed_at:
        raise PayrollCalculationError("La corrida ya fue aprobada y no se puede modificar.")

    # A recalculation replaces only draft calculation rows. The saved snapshot
    # remains immutable once approved or closed.
    LoanDeduction.objects.filter(payroll_detail__run=run).delete()
    PayrollLine.objects.filter(detail__run=run).delete()
    EmployerContribution.objects.filter(detail__run=run).delete()
    PayrollDetail.objects.filter(run=run).delete()

    periods_per_year = _period_count(period)
    # Ordinary periods also include employees who left during the period, so
    # they receive their last prorated salary.
    employees = Employee.objects.filter(company=period.company, hire_date__lte=period.end_date)
    if period.period_type == PayrollPeriod.Type.CHRISTMAS_BONUS:
        employees = employees.filter(status=Employee.Status.ACTIVE)
    else:
        employees = employees.filter(
            Q(status=Employee.Status.ACTIVE) | Q(termination_date__gte=period.start_date),
        ).exclude(termination_date__lt=period.start_date)
    employees = employees.order_by("pk")
    if not employees.exists():
        raise PayrollCalculationError("No hay empleados activos en esta empresa para el período.")

    totals = {"gross": Decimal("0"), "deductions": Decimal("0"), "net": Decimal("0"), "employer": Decimal("0")}
    processed = 0
    for employee in employees:
        contract = _contract_for(employee, period)
        if not contract:
            raise PayrollCalculationError(f"{employee.code} no tiene un contrato vigente al cierre del período.")
        if period.period_type != PayrollPeriod.Type.CHRISTMAS_BONUS:
            expected_frequency = Contract.Frequency.MONTHLY if period.period_type == PayrollPeriod.Type.MONTHLY else Contract.Frequency.BIWEEKLY
            if contract.frequency != expected_frequency:
                continue
        detail = PayrollDetail.objects.create(run=run, employee=employee)
        earnings = []
        deductions = []
        tss_basis = Decimal("0")
        isr_basis = Decimal("0")
        infotep_basis = Decimal("0")

        salary_concept = system_concept("SALARY")
        if period.period_type == PayrollPeriod.Type.CHRISTMAS_BONUS:
            cutoff_date = min(period.payment_date, timezone.datetime(period.start_date.year, 12, 20).date())
            regalia = _regalia_amount(employee, period.start_date.year, cutoff_date)
            regalia_concept = system_concept("REGALIA")
            add_line(detail, "REGALIA", "Regalía: 1/12 de la remuneración ordinaria cerrada", PayrollLine.Kind.EARNING, regalia, regalia_concept)
            earnings = [(regalia, regalia_concept)] if regalia else []
        else:
            fraction = _worked_fraction(employee, period)
            salary = money(_period_salary(contract, period) * fraction)
            label = "Salario base" if fraction == 1 else "Salario base (proporcional a días laborados)"
            add_line(detail, "SALARY", label, PayrollLine.Kind.EARNING, salary, salary_concept)
            earnings.append((salary, salary_concept))

        novelties = BonusCommission.objects.filter(
            employee=employee, period=period, approved=True,
        ).select_related("concept") if period.period_type != PayrollPeriod.Type.CHRISTMAS_BONUS else BonusCommission.objects.none()
        for novelty in novelties:
            if novelty.concept.kind != PayrollConcept.Kind.EARNING:
                raise PayrollCalculationError(f"El concepto {novelty.concept} del bono debe ser un ingreso.")
            add_line(detail, novelty.concept.code.upper(), novelty.description or novelty.concept.name,
                     PayrollLine.Kind.EARNING, novelty.amount, novelty.concept)
            earnings.append((novelty.amount, novelty.concept))

        # Unpaid absences become explicit deductions; paid leave remains in salary.
        unpaid_absences = list(Absence.objects.filter(
            employee=employee, approved=True, leave_type__paid=False,
            start_date__lte=period.end_date, end_date__gte=period.start_date,
        )) if period.period_type != PayrollPeriod.Type.CHRISTMAS_BONUS else []
        overtime_rows = list(Overtime.objects.filter(
            employee=employee, approved=True, date__gte=period.start_date, date__lte=period.end_date,
        )) if period.period_type != PayrollPeriod.Type.CHRISTMAS_BONUS else []
        work_rule = active_parameter(WorkCalculationParameter, period.end_date) if unpaid_absences or overtime_rows else None
        daily_salary = _monthly_salary(contract) / work_rule.monthly_work_days if work_rule else Decimal("0")
        unpaid_total = Decimal("0")
        for absence in unpaid_absences:
            days = _absence_days_in_period(absence, period)
            amount = money(daily_salary * days)
            concept = system_concept("UNPAID_ABSENCE")
            add_line(detail, "UNPAID_ABSENCE", f"Ausencia no pagada ({days.normalize():f} días)", PayrollLine.Kind.DEDUCTION, amount, concept)
            deductions.append(amount)
            unpaid_total += amount

        # Compute overtime from approved hours with the rule effective on each date.
        for overtime in overtime_rows:
            rule = active_parameter(OvertimeRule, overtime.date, category=overtime.category)
            hourly_salary = daily_salary / work_rule.hours_per_work_day
            amount = money(hourly_salary * overtime.hours * rule.multiplier)
            concept = system_concept("OVERTIME")
            add_line(detail, "OVERTIME", f"Hora extra {overtime.get_category_display()}", PayrollLine.Kind.EARNING, amount, concept)
            earnings.append((amount, concept))

        adjustments = ManualAdjustment.objects.filter(employee=employee, period=period, approved=True).select_related("concept") if period.period_type != PayrollPeriod.Type.CHRISTMAS_BONUS else ManualAdjustment.objects.none()
        for adjustment in adjustments:
            if adjustment.concept.kind == PayrollConcept.Kind.EARNING:
                add_line(detail, adjustment.concept.code.upper(), adjustment.description, PayrollLine.Kind.EARNING, adjustment.amount, adjustment.concept)
                earnings.append((adjustment.amount, adjustment.concept))
            elif adjustment.concept.kind == PayrollConcept.Kind.DEDUCTION:
                add_line(detail, adjustment.concept.code.upper(), adjustment.description, PayrollLine.Kind.DEDUCTION, adjustment.amount, adjustment.concept)
                deductions.append(adjustment.amount)
            else:
                raise PayrollCalculationError("Un ajuste manual no puede usar un concepto patronal.")

        profit_share = sum((amount for amount, concept in earnings if concept.code.lower() in {"profit_sharing", "participacion_utilidades"}), Decimal("0"))
        if profit_share:
            from apps.parameters.models import ContributionParameter
            infotep_rule = active_parameter(ContributionParameter, period.end_date, code="INFOTEP")
            employee_infotep = money(profit_share * infotep_rule.employee_rate)
            add_line(detail, "INFOTEP_EMPLOYEE", "Aporte trabajador sobre participación de utilidades", PayrollLine.Kind.DEDUCTION, employee_infotep, system_concept("INFOTEP_EMPLOYEE"))
            deductions.append(employee_infotep)

        total_gross = money(sum((amount for amount, _ in earnings), Decimal("0")))
        for amount, concept in earnings:
            if concept.contributes_to_tss:
                tss_basis += amount
            if concept.taxable_for_isr:
                isr_basis += amount
            if concept.contributes_to_infotep:
                infotep_basis += amount

        # Unpaid days are salary not earned: they lower the salary-based
        # contribution and tax bases, not only the net pay.
        if unpaid_total:
            if salary_concept.contributes_to_tss:
                tss_basis = max(Decimal("0"), tss_basis - unpaid_total)
            if salary_concept.taxable_for_isr:
                isr_basis = max(Decimal("0"), isr_basis - unpaid_total)
            if salary_concept.contributes_to_infotep:
                infotep_basis = max(Decimal("0"), infotep_basis - unpaid_total)

        # The Christmas bonus is handled separately: the planning document's
        # simple 1/12 formula does not establish its tax or cotization treatment.
        if period.period_type == PayrollPeriod.Type.CHRISTMAS_BONUS:
            tss_basis = Decimal("0")
            isr_basis = Decimal("0")
            infotep_basis = Decimal("0")

        tss = calculate_tss(tss_basis, period.end_date, period.company, periods_per_year=periods_per_year) if period.period_type != PayrollPeriod.Type.CHRISTMAS_BONUS else {
            "AFP": {"employee": Decimal("0"), "employer": Decimal("0")},
            "SFS": {"employee": Decimal("0"), "employer": Decimal("0")},
            "SRL": {"employee": Decimal("0"), "employer": Decimal("0")},
        }
        afp = tss["AFP"]["employee"]
        sfs = tss["SFS"]["employee"]
        afp_concept = system_concept("AFP_EMPLOYEE")
        sfs_concept = system_concept("SFS_EMPLOYEE")
        add_line(detail, "AFP_EMPLOYEE", "AFP trabajador", PayrollLine.Kind.DEDUCTION, afp, afp_concept)
        add_line(detail, "SFS_EMPLOYEE", "SFS trabajador", PayrollLine.Kind.DEDUCTION, sfs, sfs_concept)
        deductions.extend([afp, sfs])

        if period.period_type == PayrollPeriod.Type.CHRISTMAS_BONUS:
            isr = Decimal("0")
        else:
            taxable_after_tss = max(Decimal("0"), isr_basis - afp - sfs)
            isr = calculate_period_isr(taxable_after_tss, periods_per_year, period.end_date.year)
        add_line(detail, "ISR", "Retención ISR anualizada", PayrollLine.Kind.DEDUCTION, isr, system_concept("ISR"))
        deductions.append(isr)

        # Art. 222 CT: the Christmas bonus cannot be garnished, so loan
        # installments are only taken from ordinary periods.
        loans = Loan.objects.none() if period.period_type == PayrollPeriod.Type.CHRISTMAS_BONUS else Loan.objects.select_for_update().filter(
            employee=employee, status=Loan.Status.ACTIVE, start_date__lte=period.end_date, balance__gt=0,
        )
        for loan in loans:
            installment = money(min(loan.installment_amount, _loan_available_balance(loan, run)))
            if installment <= 0:
                continue
            add_line(detail, "LOAN", f"Cuota préstamo #{loan.pk}", PayrollLine.Kind.DEDUCTION, installment, system_concept("LOAN"))
            if installment:
                deductions.append(installment)
                LoanDeduction.objects.create(loan=loan, payroll_detail=detail, amount=installment, payment_date=period.payment_date)

        total_deductions = money(sum(deductions, Decimal("0")))
        net = money(total_gross - total_deductions)
        if net < 0:
            raise PayrollCalculationError(f"Los descuentos de {employee.code} superan su salario bruto.")

        # Employer costs: TSS percentages use their caps; INFOTEP is based on
        # configured salary/commission concepts and is kept separate from net pay.
        employer = {
            "AFP": tss["AFP"]["employer"], "SFS": tss["SFS"]["employer"],
            "SRL": tss["SRL"]["employer"],
        }
        from apps.parameters.models import ContributionParameter
        infotep_param = active_parameter(ContributionParameter, period.end_date, code="INFOTEP")
        infotep = money(infotep_basis * infotep_param.employer_rate)
        EmployerContribution.objects.create(
            detail=detail, afp=employer["AFP"], sfs=employer["SFS"], srl=employer["SRL"], infotep=infotep,
        )
        for code, label in (("AFP_EMPLOYER", "AFP patronal"), ("SFS_EMPLOYER", "SFS patronal"), ("SRL", "Riesgos laborales"), ("INFOTEP", "INFOTEP")):
            amount = {"AFP_EMPLOYER": employer["AFP"], "SFS_EMPLOYER": employer["SFS"], "SRL": employer["SRL"], "INFOTEP": infotep}[code]
            add_line(detail, code, label, PayrollLine.Kind.EMPLOYER, amount, system_concept(code))

        detail.gross_salary = total_gross
        detail.tss_base = money(tss_basis)
        detail.afp_employee = afp
        detail.sfs_employee = sfs
        detail.income_tax = isr
        detail.other_deductions = money(total_deductions - afp - sfs - isr)
        detail.net_pay = net
        detail.save()
        processed += 1
        employer_total = money(sum(employer.values(), infotep))
        totals["gross"] += total_gross
        totals["deductions"] += total_deductions
        totals["net"] += net
        totals["employer"] += employer_total

    if not processed:
        raise PayrollCalculationError("No hay contratos con la frecuencia de este período.")
    run.total_gross = money(totals["gross"])
    run.total_deductions = money(totals["deductions"])
    run.total_net = money(totals["net"])
    run.total_employer_cost = money(totals["employer"])
    run.calculated_at = timezone.now()
    run.created_by = actor
    run.save()
    period.status = PayrollPeriod.Status.CALCULATED
    period.save(update_fields=["status", "updated_at"])
    audit_request = request
    AuditLog.objects.create(
        actor=actor, action="CALCULATE", model_name="payroll.PayrollRun", object_id=str(run.pk),
        after={"period": period.pk, "employees": run.details.count(), "gross": str(run.total_gross), "net": str(run.total_net)},
        ip_address=_client_ip(audit_request),
    )
    return run


def models_sum(field):
    from django.db.models import Sum
    return Sum(field)


def _client_ip(request):
    return request.META.get("REMOTE_ADDR") if request else None


@transaction.atomic
def approve_payroll(period_id, actor, request=None):
    period = PayrollPeriod.objects.select_for_update().get(pk=period_id)
    run = PayrollRun.objects.select_for_update().get(period=period)
    if period.status != PayrollPeriod.Status.CALCULATED or not run.calculated_at:
        raise PayrollCalculationError("Solo se puede aprobar una nómina calculada.")
    if run.approved_at or run.closed_at:
        raise PayrollCalculationError("La nómina ya fue aprobada o cerrada.")
    run.approved_by = actor
    run.approved_at = timezone.now()
    run.save(update_fields=["approved_by", "approved_at", "updated_at"])
    period.status = PayrollPeriod.Status.APPROVED
    period.save(update_fields=["status", "updated_at"])
    AuditLog.objects.create(
        actor=actor, action="APPROVE", model_name="payroll.PayrollRun", object_id=str(run.pk),
        after={"period": period.pk, "net": str(run.total_net)}, ip_address=_client_ip(request),
    )
    return run


@transaction.atomic
def close_payroll(period_id, actor, request=None):
    period = PayrollPeriod.objects.select_for_update().get(pk=period_id)
    run = PayrollRun.objects.select_for_update().get(period=period)
    if period.status != PayrollPeriod.Status.APPROVED or not run.approved_at:
        raise PayrollCalculationError("El contador debe aprobar la nómina antes de cerrarla.")
    if run.closed_at:
        raise PayrollCalculationError("La nómina ya está cerrada.")
    deductions = LoanDeduction.objects.select_for_update().filter(payroll_detail__run=run)
    for deduction in deductions:
        loan = Loan.objects.select_for_update().get(pk=deduction.loan_id)
        if loan.balance < deduction.amount:
            raise PayrollCalculationError(f"El saldo del préstamo #{loan.pk} cambió; vuelva a calcular antes del cierre.")
        loan.balance = money(loan.balance - deduction.amount)
        if loan.balance == 0:
            loan.status = Loan.Status.PAID
        loan.save(update_fields=["balance", "status", "updated_at"])
    run.closed_at = timezone.now()
    run.save(update_fields=["closed_at", "updated_at"])
    period.status = PayrollPeriod.Status.CLOSED
    period.save(update_fields=["status", "updated_at"])
    AuditLog.objects.create(
        actor=actor, action="CLOSE", model_name="payroll.PayrollRun", object_id=str(run.pk),
        after={"period": period.pk, "net": str(run.total_net)}, ip_address=_client_ip(request),
    )
    return run
