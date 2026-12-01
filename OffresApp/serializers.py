from rest_framework import serializers

from .models import Offre


class OffreSerializer(serializers.ModelSerializer):
    class Meta:
        model = Offre
        fields = '__all__'
        # transporteur : deduit de l'utilisateur connecte ; statut : l'acceptation par le chargeur
        # (et sa cascade sur l'expedition) n'est pas exposee ici
        read_only_fields = ('transporteur', 'statut', 'date_proposition', 'created_at', 'updated_at')

    def validate_vehicule(self, vehicule):
        # le vehicule doit appartenir a l'entreprise de l'utilisateur connecte
        # (et non a un transporteur fourni par le client)
        entreprise = getattr(self.context['request'].user, 'entreprise', None)
        if entreprise is None or vehicule.entreprise_id != entreprise.pk:
            raise serializers.ValidationError("Ce véhicule n'appartient pas à votre entreprise.")
        return vehicule
