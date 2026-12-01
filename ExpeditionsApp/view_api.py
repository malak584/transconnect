from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from config.permissions import IsChargeur, IsOwnerEntrepriseOrAdmin

from .serializers import ExpeditionSerializer
from .models import Expedition


class ExpeditionViewSet(viewsets.ModelViewSet):
    queryset = Expedition.objects.all()
    serializer_class = ExpeditionSerializer

    def get_permissions(self):
        if self.action == 'create':
            return [IsAuthenticated(), IsChargeur()]
        if self.action in ['update', 'partial_update', 'destroy']:
            return [IsAuthenticated(), IsOwnerEntrepriseOrAdmin()]
        return [IsAuthenticated()]
