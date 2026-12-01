from .access import ROLE_NAMES, has_role


def role_context(request):
    user = request.user
    if not user.is_authenticated:
        return {"roles": [], "is_admin": False, "is_hr": False, "is_accountant": False,
                "is_supervisor": False, "is_employee": False, "is_developer": False}
    active = [code for code in ROLE_NAMES if has_role(user, code)]
    if user.is_superuser:
        active = ["ADMIN"]
    return {
        "roles": [ROLE_NAMES[code] for code in active],
        "is_admin": "ADMIN" in active, "is_hr": "HR" in active,
        "is_accountant": "ACCOUNTANT" in active, "is_supervisor": "SUPERVISOR" in active,
        "is_employee": "EMPLOYEE" in active, "is_developer": "DEVELOPER" in active,
    }
