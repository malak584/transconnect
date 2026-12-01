from django import forms

from config.forms import BootstrapFormMixin

from .models import Vehicule


class VehiculeForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Vehicule
        # entreprise : jamais fournie par le client (deduite de request.user)
        fields = ['immatriculation', 'type_vehicule', 'capacite_kg']
