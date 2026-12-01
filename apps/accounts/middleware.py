from .audit_context import current_actor, current_ip


class AuditContextMiddleware:
    """Make the authenticated user and client IP available to audit signals."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        actor_token = current_actor.set(getattr(request, "user", None))
        ip_token = current_ip.set(request.META.get("REMOTE_ADDR"))
        try:
            return self.get_response(request)
        finally:
            current_actor.reset(actor_token)
            current_ip.reset(ip_token)
