from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views import View
from django.views.generic import TemplateView

from apps.accounts.access import RoleRequiredMixin, has_role
from .forms import NOVELTY_MODELS, novelty_form
from .models import Loan


class NoveltyHomeView(RoleRequiredMixin, TemplateView):
    template_name = "novelties/home.html"
    roles = ("ADMIN", "HR")

    def get_context_data(self, **kwargs):
        data = super().get_context_data(**kwargs)
        data["sections"] = [(slug, title) for slug, (title, model) in NOVELTY_MODELS.items()]
        return data


class NoveltySectionView(RoleRequiredMixin, View):
    roles = ("ADMIN", "HR")
    template_name = "novelties/section.html"

    def dispatch(self, request, *args, **kwargs):
        self.kind = kwargs["kind"]
        if self.kind not in NOVELTY_MODELS:
            raise PermissionDenied("Tipo de novedad desconocido.")
        self.title, self.model = NOVELTY_MODELS[self.kind]
        self.form_class = novelty_form(self.model)
        return super().dispatch(request, *args, **kwargs)

    def get(self, request, *args, **kwargs):
        return render(request, self.template_name, self.context())

    def post(self, request, *args, **kwargs):
        form = self.form_class(request.POST, request.FILES)
        if form.is_valid():
            item = form.save(commit=False)
            if isinstance(item, Loan):
                item.balance = item.total_amount
            item.save()
            messages.success(request, "Novedad guardada. Requiere aprobación antes de entrar en un cálculo.")
            return redirect(reverse("novelty_section", kwargs={"kind": self.kind}))
        return render(request, self.template_name, self.context(form))

    def context(self, form=None):
        records = self.model.objects.all().order_by("-created_at")[:100]
        return {"title": self.title, "kind": self.kind, "records": records, "form": form or self.form_class(),
                "can_approve": self.kind in {"horas-extra", "ausencias", "vacaciones", "bonos", "ajustes"}}


class ApproveNoveltyView(RoleRequiredMixin, View):
    roles = ("ADMIN", "HR")
    def post(self, request, kind, pk):
        if kind not in NOVELTY_MODELS:
            raise PermissionDenied("Tipo de novedad desconocido.")
        title, model = NOVELTY_MODELS[kind]
        if kind == "prestamos":
            raise PermissionDenied("Los préstamos no se aprueban como una novedad de período.")
        item = get_object_or_404(model, pk=pk)
        item.approved = True
        update_fields = ["approved"]
        if hasattr(item, "approved_by_id"):
            item.approved_by = request.user
            update_fields.append("approved_by")
        item.save(update_fields=update_fields)
        messages.success(request, f"Registro aprobado en {title}.")
        return redirect("novelty_section", kind=kind)
