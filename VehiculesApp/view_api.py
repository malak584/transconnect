from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from config.api_mixins import EntrepriseDeLUtilisateurMixin
from config.permissions import IsOwnerEntrepriseOrAdmin, IsTransporteur

from .models import Vehicule
from .serializers import VehiculeSerializer


class VehiculeViewSet(EntrepriseDeLUtilisateurMixin, viewsets.ModelViewSet):
    queryset = Vehicule.objects.all().order_by('immatriculation')
    serializer_class = VehiculeSerializer

    def get_permissions(self):
        if self.action == 'create':
            return [IsAuthenticated(), IsTransporteur()]
        if self.action in ['update', 'partial_update', 'destroy']:
            return [IsAuthenticated(), IsOwnerEntrepriseOrAdmin()]
        return [IsAuthenticated()]
