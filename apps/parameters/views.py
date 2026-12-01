from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.urls import reverse
from django.views import View
from django.views.generic import TemplateView
from django import forms

from apps.accounts.access import RoleRequiredMixin, has_role
from .forms import PARAMETER_MODELS, form_for


class ParameterHomeView(LoginRequiredMixin, RoleRequiredMixin, TemplateView):
    template_name = "parameters/home.html"
    roles = ("ADMIN", "HR", "ACCOUNTANT")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["sections"] = [(slug, title) for slug, (title, model) in PARAMETER_MODELS.items()]
        return context


class ParameterSectionView(LoginRequiredMixin, RoleRequiredMixin, View):
    roles = ("ADMIN", "HR", "ACCOUNTANT")
    template_name = "parameters/section.html"

    def dispatch(self, request, *args, **kwargs):
        self.kind = kwargs["kind"]
        if self.kind not in PARAMETER_MODELS:
            raise PermissionDenied("Sección de parámetros desconocida.")
        self.title, self.model = PARAMETER_MODELS[self.kind]
        self.form_class = form_for(self.model)
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, *args, **kwargs):
        context = self.get_context()
        return self.render_to_response(context)

    def post(self, request, *args, **kwargs):
        if not has_role(request.user, "ADMIN", "HR"):
            raise PermissionDenied("Tu rol puede consultar parámetros, pero no cambiarlos.")
        form = self.form_class(request.POST)
        if form.is_valid():
            form.save()
            from django.contrib import messages
            messages.success(request, "Parámetro guardado con su fecha de vigencia.")
            return redirect(reverse("parameter_section", kwargs={"kind": self.kind}))
        return self.render_to_response(self.get_context(form=form))

    def get_context(self, form=None):
        records = self.model.objects.all()
        if any(field.name == "effective_from" for field in self.model._meta.fields):
            records = records.order_by("-effective_from")
        else:
            records = records.order_by("pk")
        return {"title": self.title, "kind": self.kind, "records": records,
                "form": form or self.form_class(), "can_edit": has_role(self.request.user, "ADMIN", "HR")}

    def render_to_response(self, context):
        from django.shortcuts import render
        return render(self.request, self.template_name, context)
