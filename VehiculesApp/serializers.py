from rest_framework import serializers

from .models import Vehicule


class VehiculeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Vehicule
        fields = '__all__'
        # entreprise : deduite de l'utilisateur connecte, jamais fournie par le client
        read_only_fields = ('entreprise', 'created_at', 'updated_at')
