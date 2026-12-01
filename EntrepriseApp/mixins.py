from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin


class TransporteurRequisMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Reserve la vue aux utilisateurs dont l'entreprise est un transporteur."""

    def test_func(self):
        entreprise = getattr(self.request.user, 'entreprise', None)
        return entreprise is not None and entreprise.type_entreprise == 'transporteur'


class ChargeurRequisMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Reserve la vue aux utilisateurs dont l'entreprise est un chargeur."""

    def test_func(self):
        entreprise = getattr(self.request.user, 'entreprise', None)
        return entreprise is not None and entreprise.type_entreprise == 'chargeur'
