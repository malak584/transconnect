from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from EntrepriseApp.mixins import ChargeurRequisMixin
from .forms import ExpeditionForm
from .models import Expedition


def liste_expeditions(request):
    expeditions = (
        Expedition.objects
        .filter(statut='publiee')
        .select_related('entreprise')
        .order_by('-created_at')
    )
    return render(request, 'expeditions/liste.html', {'expeditions': expeditions})


def detail_expedition(request, reference):
    expedition = get_object_or_404(Expedition.objects.select_related('entreprise'), reference=reference)
    offres = (
        expedition.offres
        .select_related('transporteur', 'vehicule')
        .order_by('-date_proposition')
    )
    return render(request, 'expeditions/detail.html', {'expedition': expedition, 'offres': offres})


@login_required
@require_POST
def supprimer_expedition(request, reference):
    expedition = get_object_or_404(Expedition, reference=reference)
    expedition.delete()
    messages.success(request, f"L'expédition {reference} a été supprimée.")
    return redirect('expeditions:liste')


class ExpeditionListView(ListView):
    model = Expedition
    template_name = 'expeditions/liste.html'
    context_object_name = 'expeditions'

    def get_queryset(self):
        return (
            Expedition.objects
            .filter(statut='publiee')
            .select_related('entreprise')
            .order_by('-created_at')
        )


class ExpeditionDetailView(DetailView):
    model = Expedition
    template_name = 'expeditions/detail.html'
    context_object_name = 'expedition'
    slug_field = 'reference'
    slug_url_kwarg = 'reference'

    def get_queryset(self):
        return Expedition.objects.select_related('entreprise')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['offres'] = self.object.offres.select_related('transporteur', 'vehicule').order_by('-date_proposition')
        return context


class ExpeditionsDeMonEntrepriseMixin:
    """Un chargeur ne voit (et donc ne modifie) que ses propres expeditions : les autres sont introuvables (404)."""

    def get_queryset(self):
        return super().get_queryset().filter(entreprise=self.request.user.entreprise)


class ExpeditionCreateView(ChargeurRequisMixin, CreateView):
    model = Expedition
    form_class = ExpeditionForm
    template_name = 'expeditions/form.html'

    def form_valid(self, form):
        # entreprise : deduite de l'utilisateur connecte, jamais choisie par le client
        form.instance.entreprise = self.request.user.entreprise
        messages.success(self.request, "L'expédition a été publiée.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse('expeditions:detail', kwargs={'reference': self.object.reference})


class ExpeditionUpdateView(ChargeurRequisMixin, ExpeditionsDeMonEntrepriseMixin, UpdateView):
    model = Expedition
    form_class = ExpeditionForm
    template_name = 'expeditions/form.html'
    slug_field = 'reference'
    slug_url_kwarg = 'reference'

    def form_valid(self, form):
        messages.success(self.request, "L'expédition a été modifiée.")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse('expeditions:detail', kwargs={'reference': self.object.reference})


class ExpeditionDeleteView(ChargeurRequisMixin, ExpeditionsDeMonEntrepriseMixin, DeleteView):
    model = Expedition
    template_name = 'expeditions/confirm_delete.html'
    context_object_name = 'expedition'
    slug_field = 'reference'
    slug_url_kwarg = 'reference'
    success_url = reverse_lazy('expeditions:liste')

    def form_valid(self, form):
        messages.success(self.request, f"L'expédition {self.object.reference} a été supprimée.")
        return super().form_valid(form)
