from rest_framework import viewsets

from .models import Entreprise
from .serializers import EntrepriseSerializer


class EntrepriseViewSet(viewsets.ReadOnlyModelViewSet):
    """Lecture seule pour tout utilisateur authentifie (permission par defaut)."""
    queryset = Entreprise.objects.all().order_by('raison_sociale')
    serializer_class = EntrepriseSerializer
