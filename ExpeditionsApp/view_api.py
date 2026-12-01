from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers, viewsets
from rest_framework.exceptions import PermissionDenied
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

    def perform_create(self, serializer):
        # entreprise : deduite de l'utilisateur connecte, jamais du corps de la requete
        entreprise = getattr(self.request.user, 'entreprise', None)
        if entreprise is None:
            raise PermissionDenied("Vous devez d'abord créer votre entreprise.")
        try:
            serializer.save(entreprise=entreprise)
        except DjangoValidationError as erreur:
            # regle du modele (l'entreprise doit etre de type chargeur) : 400 et non 500
            raise serializers.ValidationError(erreur.message_dict if hasattr(erreur, 'error_dict') else erreur.messages)
