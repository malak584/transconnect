from django import forms
from django.contrib.auth.forms import UserCreationForm

from config.forms import BootstrapFormMixin

from .models import Entreprise, Utilisateur


class InscriptionForm(BootstrapFormMixin, UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = Utilisateur
        # role, is_staff et is_superuser : jamais fournis par le visiteur
        fields = ('username', 'email', 'telephone')


class EntrepriseForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Entreprise
        # gerant : toujours l'utilisateur connecte, jamais choisi par le client
        fields = ['raison_sociale', 'matricule_fiscal', 'type_entreprise', 'adresse']
