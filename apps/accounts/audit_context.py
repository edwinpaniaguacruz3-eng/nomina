from contextvars import ContextVar

current_actor = ContextVar("nomina_current_actor", default=None)
current_ip = ContextVar("nomina_current_ip", default=None)
