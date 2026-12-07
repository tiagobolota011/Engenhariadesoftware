from rest_framework.permissions import IsAuthenticated

from apps.collaboration.models import Role


def membership_of(user):
    return getattr(user, "membership", None)


class IsMember(IsAuthenticated):
    """Sessão iniciada e utilizador associado a um workspace."""

    def has_permission(self, request, view) -> bool:
        return super().has_permission(request, view) and membership_of(request.user) is not None


class IsProductOwner(IsMember):
    def has_permission(self, request, view) -> bool:
        return (
            super().has_permission(request, view)
            and request.user.membership.role == Role.PRODUCT_OWNER
        )


class IsTeam(IsMember):
    """Qualquer membro da equipa (PO, programador, gestor); os clientes ficam de fora."""

    def has_permission(self, request, view) -> bool:
        return (
            super().has_permission(request, view) and request.user.membership.role != Role.CUSTOMER
        )


class IsPlanner(IsMember):
    """Quem planeia o roadmap: o Product Owner e o Project Manager."""

    def has_permission(self, request, view) -> bool:
        return super().has_permission(request, view) and request.user.membership.role in (
            Role.PRODUCT_OWNER,
            Role.PROJECT_MANAGER,
        )
