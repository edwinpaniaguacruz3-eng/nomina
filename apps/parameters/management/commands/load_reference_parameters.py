from datetime import date
from decimal import Decimal
from django.core.management.base import BaseCommand

from apps.parameters.models import ContributionParameter, IncomeTaxBracket, LeaveType, MinimumWage, PayrollConcept

TSS_SOURCE = "https://www.tss.gob.do/preguntas-frecuentes/"
DGII_SOURCE = "https://dgii.gov.do/cicloContribuyente/obligacionesTributarias/principalesImpuestos/Paginas/impuestoSobreRenta.aspx"
LAW_2027_SOURCE = "https://dgii.gov.do/publicacionesOficiales/avisosInformativos/Documents/2026/10-26.pdf"

SCALES = {
    2026: [
        ("0.00", "416220.00", "0.00", "0"),
        ("416220.00", "624329.00", "0.00", "0.15"),
        ("624329.00", "867123.00", "31216.00", "0.20"),
        ("867123.00", None, "79776.00", "0.25"),
    ],
    2027: [
        ("0.00", "480000.00", "0.00", "0"),
        ("480000.00", "685000.00", "0.00", "0.15"),
        ("685000.00", "910000.00", "30750.00", "0.20"),
        ("910000.00", "4800000.00", "75750.00", "0.25"),
        ("4800000.00", None, "1048250.00", "0.27"),
    ],
}


class Command(BaseCommand):
    help = "Carga parámetros oficiales de referencia para 2026 y la escala de ISR 2027. Revísalos antes de una nómina real."

    def handle(self, *args, **options):
        verified = date(2026, 12, 1)
        minimum, _ = MinimumWage.objects.update_or_create(
            effective_from=date(2026, 2, 1),
            defaults={"effective_until": date(2026, 12, 31), "amount": Decimal("23223.00"), "source": TSS_SOURCE, "verified_on": verified},
        )
        self.stdout.write(f"Salario mínimo de referencia cargado: {minimum.amount}")

        contribution_values = [
            ("AFP", "0.028700", "0.071000", "20.00"),
            ("SFS", "0.030400", "0.070900", "10.00"),
            ("SRL", "0.000000", "0.010000", "4.00"),
            ("INFOTEP", "0.005000", "0.010000", None),
        ]
        for code, employee_rate, employer_rate, cap in contribution_values:
            ContributionParameter.objects.update_or_create(
                code=code, effective_from=date(2026, 2, 1),
                defaults={"effective_until": date(2026, 12, 31), "employee_rate": Decimal(employee_rate),
                          "employer_rate": Decimal(employer_rate), "salary_cap_multiples": Decimal(cap) if cap else None,
                          "source": TSS_SOURCE, "verified_on": verified},
            )

        for year, values in SCALES.items():
            for lower, upper, fixed, rate in values:
                IncomeTaxBracket.objects.update_or_create(
                    year=year, lower_bound=Decimal(lower),
                    defaults={"effective_from": date(year, 1, 1), "effective_until": date(year, 12, 31),
                              "upper_bound": Decimal(upper) if upper else None, "fixed_tax": Decimal(fixed),
                              "marginal_rate": Decimal(rate), "source": LAW_2027_SOURCE if year == 2027 else DGII_SOURCE,
                              "verified_on": verified},
                )

        concepts = [
            ("salary", "Salario base", "EARNING", True, True, True),
            ("commission", "Comisión", "EARNING", True, True, True),
            ("bonus", "Bono", "EARNING", True, False, False),
            ("vacation_pay", "Vacaciones por ley", "EARNING", True, True, False),
            ("profit_sharing", "Participación de utilidades", "EARNING", True, False, False),
            ("advance", "Avance", "DEDUCTION", False, False, False),
            ("cooperative", "Cooperativa", "DEDUCTION", False, False, False),
            ("garnishment", "Embargo", "DEDUCTION", False, False, False),
        ]
        for code, name, kind, taxable, tss, infotep in concepts:
            PayrollConcept.objects.update_or_create(
                code=code,
                defaults={"name": name, "kind": kind, "taxable_for_isr": taxable,
                          "contributes_to_tss": tss, "contributes_to_infotep": infotep, "active": True},
            )
        for name, paid, maximum in (("Vacaciones", True, None), ("Licencia médica", True, None), ("Licencia sin sueldo", False, None)):
            LeaveType.objects.get_or_create(name=name, defaults={"paid": paid, "maximum_days": maximum})
        self.stdout.write(self.style.SUCCESS("Parámetros cargados. La escala ISR 2027 entra en vigor en ese ejercicio; verifica los topes TSS nuevos antes de calcular 2027."))
