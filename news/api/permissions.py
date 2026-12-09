"""Role based permissions for the API."""
from rest_framework.permissions import SAFE_METHODS, BasePermission

from news.models import CustomUser

READER = CustomUser.READER
EDITOR = CustomUser.EDITOR
JOURNALIST = CustomUser.JOURNALIST
ALL_ROLES = {READER, EDITOR, JOURNALIST}


class RolePermission(BasePermission):
    """Allow an action only for the roles listed in action_roles.

    Unsafe requests on a single object are further limited: editors may
    change any object, journalists only their own.
    """

    action_roles = {}

    def has_permission(self, request, view):
        """Check that the user's role is allowed to run this action.

        Args:
            request: The incoming request.
            view: The viewset handling it (its ``action`` is looked up).

        Returns:
            bool: True if the user is logged in and their role is listed
            for the action in ``action_roles``.
        """
        user = request.user
        if not user or not user.is_authenticated:
            return False
        allowed_roles = self.action_roles.get(view.action, set())
        return user.role in allowed_roles

    def has_object_permission(self, request, view, obj):
        """Limit changes to one object: editors any, journalists their own.

        Args:
            request: The incoming request.
            view: The viewset handling it.
            obj: The article or newsletter being accessed.

        Returns:
            bool: True if the request may touch this object.
        """
        if request.method in SAFE_METHODS:
            return True
        if request.user.is_editor:
            return True
        return obj.author_id == request.user.pk


class ArticlePermission(RolePermission):
    """Which roles may do what with articles."""

    action_roles = {
        "list": ALL_ROLES,
        "retrieve": ALL_ROLES,
        "metadata": ALL_ROLES,
        "subscribed": {READER},
        "create": {JOURNALIST},          # only journalists can POST
        "update": {EDITOR, JOURNALIST},
        "partial_update": {EDITOR, JOURNALIST},
        "destroy": {EDITOR, JOURNALIST},
        "approve": {EDITOR},             # only editors can approve
        "pending": {EDITOR},
    }


class NewsletterPermission(RolePermission):
    """Which roles may do what with newsletters."""

    action_roles = {
        "list": ALL_ROLES,
        "retrieve": ALL_ROLES,
        "metadata": ALL_ROLES,
        "create": {JOURNALIST},
        "update": {EDITOR, JOURNALIST},
        "partial_update": {EDITOR, JOURNALIST},
        "destroy": {EDITOR, JOURNALIST},
    }
