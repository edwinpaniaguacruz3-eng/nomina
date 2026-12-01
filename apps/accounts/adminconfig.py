from django.contrib.admin.apps import AdminConfig


class PayrollAdminConfig(AdminConfig):
    default_site = "apps.accounts.adminsite.PayrollAdminSite"
