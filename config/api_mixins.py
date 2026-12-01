from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied


class EntrepriseDeLUtilisateurMixin:
    """Enregistrement des ressources d'une entreprise.

    - A la creation, le champ proprietaire (`owner_field`) est deduit de l'utilisateur
      connecte, jamais du corps de la requete.
    - Les regles du modele (clean/save) qui levent une ValidationError Django donnent
      une reponse 400 et non une erreur 500.
    """
    owner_field = 'entreprise'  # 'transporteur' pour Offre ; lu aussi par IsOwnerEntrepriseOrAdmin

    def perform_create(self, serializer):
        entreprise = getattr(self.request.user, 'entreprise', None)
        if entreprise is None:
            raise PermissionDenied("Vous devez d'abord créer votre entreprise.")
        self._enregistrer(serializer, **{self.owner_field: entreprise})

    def perform_update(self, serializer):
        self._enregistrer(serializer)

    def _enregistrer(self, serializer, **extra):
        try:
            serializer.save(**extra)
        except DjangoValidationError as erreur:
            raise serializers.ValidationError(
                erreur.message_dict if hasattr(erreur, 'error_dict') else erreur.messages)
