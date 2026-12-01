from django import forms

from config.forms import BootstrapFormMixin

from ExpeditionsApp.models import Expedition
from VehiculesApp.models import Vehicule
from .models import Offre


class OffreForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Offre
        fields = ['expedition', 'vehicule', 'prix', 'delai_jours']

    def __init__(self, *args, transporteur=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['expedition'].queryset = Expedition.objects.filter(statut='publiee')
        self.fields['vehicule'].queryset = Vehicule.objects.filter(entreprise=transporteur, disponible=True)


class OffreModifForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Offre
        fields = ['prix', 'delai_jours']
