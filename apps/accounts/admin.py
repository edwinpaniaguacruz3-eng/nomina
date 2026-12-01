from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from simple_history.admin import SimpleHistoryAdmin

from .models import AuditLog, User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    fieldsets = DjangoUserAdmin.fieldsets + (("Nómina", {"fields": ("employee",)}),)
    add_fieldsets = DjangoUserAdmin.add_fieldsets + (("Nómina", {"fields": ("email", "employee",)}),)
    list_display = ("username", "email", "first_name", "last_name", "is_active")

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs if request.user.is_superuser else qs.filter(is_superuser=False)

    def get_fieldsets(self, request, obj=None):
        if request.user.is_superuser:
            return super().get_fieldsets(request, obj)
        if obj:
            return ((None, {"fields": ("username", "email", "first_name", "last_name", "is_active", "groups", "employee")}),)
        return ((None, {"fields": ("username", "email", "password1", "password2", "first_name", "last_name", "is_active", "groups", "employee")}),)

    def get_readonly_fields(self, request, obj=None):
        if obj and not request.user.is_superuser:
            return ("username",)
        return super().get_readonly_fields(request, obj)

    def has_change_permission(self, request, obj=None):
        if obj and obj.is_superuser and not request.user.is_superuser:
            return False
        return super().has_change_permission(request, obj)


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "actor", "action", "model_name", "object_id", "ip_address")
    list_filter = ("action", "model_name", "created_at")
    search_fields = ("actor__username", "model_name", "object_id")
    readonly_fields = ("actor", "action", "model_name", "object_id", "before", "after", "ip_address", "created_at", "updated_at")
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False
