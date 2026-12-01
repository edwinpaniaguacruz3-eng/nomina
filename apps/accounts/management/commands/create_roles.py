from django.contrib.auth.models import Group, Permission
from django.db.models import Q
from django.core.management.base import BaseCommand

ROLE_NAMES = ["Administrador", "RRHH", "Contador", "Supervisor", "Programador", "Empleado"]


class Command(BaseCommand):
    help = "Crea los grupos de acceso definidos para el sistema de nómina."

    def handle(self, *args, **options):
        groups = {}
        for name in ROLE_NAMES:
            group, created = Group.objects.get_or_create(name=name)
            groups[name] = group
            self.stdout.write(f"{'Creado' if created else 'Existe'}: {group.name}")

        all_permissions = Permission.objects.all()
        groups["Administrador"].permissions.set(all_permissions)
        hr_apps = {"organization", "employees", "parameters", "novelties"}
        hr_permissions = Permission.objects.filter(
            content_type__app_label__in=hr_apps,
            codename__regex=r"^(view|add|change)_",
        ) | Permission.objects.filter(content_type__app_label="payroll", codename__startswith="view_")
        groups["RRHH"].permissions.set(hr_permissions.distinct())
        accountant_permissions = Permission.objects.filter(
            content_type__app_label__in=hr_apps | {"payroll"},
            codename__startswith="view_",
        )
        groups["Contador"].permissions.set(accountant_permissions)
        supervisor_permissions = Permission.objects.filter(
            content_type__app_label__in={"employees", "organization"},
            codename__startswith="view_",
        )
        groups["Supervisor"].permissions.set(supervisor_permissions)
        programmer_permissions = Permission.objects.filter(
            Q(content_type__app_label="accounts", codename="view_user")
            | Q(content_type__app_label="parameters", codename__startswith="view_")
            | Q(content_type__app_label="axes", codename="view_accessattempt")
        )
        groups["Programador"].permissions.set(programmer_permissions.distinct())
        groups["Empleado"].permissions.clear()

