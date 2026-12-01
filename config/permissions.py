from rest_framework import permissions

ADMIN_ROLE = 'administrateur'  # must match the choices in models.py


class IsChargeur(permissions.BasePermission):
    message = "Réservé aux chargeurs."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated
                    and request.user.role == 'chargeur')


class IsTransporteur(permissions.BasePermission):
    message = "Réservé aux transporteurs."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated
                    and request.user.role == 'transporteur')


class IsOwnerEntrepriseOrAdmin(permissions.BasePermission):
    message = "Vous n'êtes pas propriétaire de cette ressource."

    def has_object_permission(self, request, view, obj):
        if request.user.role == ADMIN_ROLE:
            return True
        # related_name of Entreprise.gerant is 'entreprise'
        entreprise = getattr(request.user, 'entreprise', None)
        owner_field = getattr(view, 'owner_field', 'entreprise')
        return entreprise is not None and getattr(obj, owner_field) == entreprise
