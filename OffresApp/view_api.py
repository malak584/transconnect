from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from config.api_mixins import EntrepriseDeLUtilisateurMixin
from config.permissions import ADMIN_ROLE, IsOwnerEntrepriseOrAdmin, IsTransporteur

from .models import Offre
from .serializers import OffreSerializer


class OffreViewSet(EntrepriseDeLUtilisateurMixin, viewsets.ModelViewSet):
    serializer_class = OffreSerializer
    owner_field = 'transporteur'  # pour la creation et pour IsOwnerEntrepriseOrAdmin

    def get_permissions(self):
        if self.action == 'create':
            return [IsAuthenticated(), IsTransporteur()]
        if self.action in ['update', 'partial_update', 'destroy']:
            return [IsAuthenticated(), IsOwnerEntrepriseOrAdmin()]
        return [IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        queryset = Offre.objects.select_related('expedition', 'transporteur', 'vehicule').order_by('-created_at')
        if user.role == ADMIN_ROLE:
            return queryset
        entreprise = getattr(user, 'entreprise', None)
        if entreprise is None:
            return queryset.none()
        if user.role == 'transporteur':
            return queryset.filter(transporteur=entreprise)
        if user.role == 'chargeur':
            return queryset.filter(expedition__entreprise=entreprise)
        return queryset.none()
