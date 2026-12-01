from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from config.api_mixins import EntrepriseDeLUtilisateurMixin
from config.permissions import IsChargeur, IsOwnerEntrepriseOrAdmin
from OffresApp.serializers import OffreSerializer

from .serializers import ExpeditionSerializer
from .models import Expedition


class ExpeditionViewSet(EntrepriseDeLUtilisateurMixin, viewsets.ModelViewSet):
    queryset = Expedition.objects.all()
    serializer_class = ExpeditionSerializer

    def get_permissions(self):
        if self.action == 'create':
            return [IsAuthenticated(), IsChargeur()]
        if self.action in ['update', 'partial_update', 'destroy', 'offres']:
            return [IsAuthenticated(), IsOwnerEntrepriseOrAdmin()]
        return [IsAuthenticated()]

    @action(detail=True, methods=['get'])
    def offres(self, request, pk=None):
        """Offres recues sur l'expedition : prix de tous les transporteurs, donc reserve au chargeur proprietaire (ou admin)."""
        expedition = self.get_object()  # declenche has_object_permission
        offres = expedition.offres.select_related('expedition', 'transporteur', 'vehicule').order_by('-created_at')
        return Response(OffreSerializer(offres, many=True, context={'request': request}).data)
