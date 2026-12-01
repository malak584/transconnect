from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DetailView, ListView

from .forms import EntrepriseForm, InscriptionForm
from .models import Entreprise


def liste_entreprises(request):
    entreprises = (
        Entreprise.objects
        .select_related('gerant')
        .annotate(nb_vehicules=Count('vehicules', distinct=True), nb_expeditions=Count('expeditions', distinct=True))
        .order_by('raison_sociale')
    )
    return render(request, 'entreprises/liste.html', {'entreprises': entreprises})


def detail_entreprise(request, pk):
    entreprise = get_object_or_404(Entreprise.objects.select_related('gerant'), pk=pk)
    vehicules = entreprise.vehicules.order_by('immatriculation')
    expeditions = entreprise.expeditions.order_by('-created_at')
    offres = entreprise.offres.select_related('expedition', 'vehicule').order_by('-date_proposition')
    return render(request, 'entreprises/detail.html', {
        'entreprise': entreprise, 'vehicules': vehicules, 'expeditions': expeditions, 'offres': offres,
    })


class EntrepriseListView(ListView):
    model = Entreprise
    template_name = 'entreprises/liste.html'
    context_object_name = 'entreprises'

    def get_queryset(self):
        return (
            Entreprise.objects
            .select_related('gerant')
            .annotate(nb_vehicules=Count('vehicules', distinct=True), nb_expeditions=Count('expeditions', distinct=True))
            .order_by('raison_sociale')
        )


class EntrepriseDetailView(DetailView):
    model = Entreprise
    template_name = 'entreprises/detail.html'
    context_object_name = 'entreprise'

    def get_queryset(self):
        return Entreprise.objects.select_related('gerant')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['vehicules'] = self.object.vehicules.order_by('immatriculation')
        context['expeditions'] = self.object.expeditions.order_by('-created_at')
        context['offres'] = self.object.offres.select_related('expedition', 'vehicule').order_by('-date_proposition')
        return context


class InscriptionView(CreateView):
    form_class = InscriptionForm
    template_name = 'registration/inscription.html'
    success_url = reverse_lazy('entreprises:ajouter')

    def form_valid(self, form):
        response = super().form_valid(form)  # cree l'utilisateur (self.object)
        login(self.request, self.object)  # ouvre directement sa session
        messages.success(self.request, "Votre compte a été créé. Renseignez maintenant votre entreprise.")
        return response


class EntrepriseCreateView(LoginRequiredMixin, CreateView):
    model = Entreprise
    form_class = EntrepriseForm
    template_name = 'entreprises/form.html'

    def dispatch(self, request, *args, **kwargs):
        # relation 1-1 : un utilisateur connecte ne gere qu'une seule entreprise
        if request.user.is_authenticated and hasattr(request.user, 'entreprise'):
            messages.info(request, "Vous avez déjà une entreprise.")
            return redirect('entreprises:detail', pk=request.user.entreprise.pk)
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        # gerant : jamais choisi par le client
        form.instance.gerant = self.request.user
        response = super().form_valid(form)
        utilisateur = self.request.user
        if utilisateur.role != 'administrateur':
            # le role de l'utilisateur suit le type de son entreprise
            utilisateur.role = self.object.type_entreprise
            utilisateur.save(update_fields=['role', 'updated_at'])
        messages.success(self.request, "Votre entreprise a été créée.")
        return response

    def get_success_url(self):
        return reverse('entreprises:detail', kwargs={'pk': self.object.pk})
