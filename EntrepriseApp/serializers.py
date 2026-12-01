from rest_framework import serializers

from .models import Entreprise


class EntrepriseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Entreprise
        # le gerant (compte utilisateur) n'est pas expose
        fields = ('id', 'raison_sociale', 'matricule_fiscal', 'type_entreprise', 'adresse')
