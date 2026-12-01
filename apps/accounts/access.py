from django.contrib.auth.mixins import AccessMixin
from django.core.exceptions import PermissionDenied

ROLE_NAMES = {
    "ADMIN": "Administrador",
    "HR": "RRHH",
    "ACCOUNTANT": "Contador",
    "SUPERVISOR": "Supervisor",
    "DEVELOPER": "Programador",
    "EMPLOYEE": "Empleado",
}


def has_role(user, *roles):
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    allowed = {ROLE_NAMES.get(role, role) for role in roles}
    return user.groups.filter(name__in=allowed).exists()


class RoleRequiredMixin(AccessMixin):
    roles = ()

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not has_role(request.user, *self.roles):
            raise PermissionDenied("Tu rol no tiene acceso a esta sección.")
        return super().dispatch(request, *args, **kwargs)


def require_roles(user, *roles):
    if not has_role(user, *roles):
        raise PermissionDenied("Tu rol no tiene acceso a esta acción.")
