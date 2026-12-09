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
        user = request.user
        if not user or not user.is_authenticated:
            return False
        allowed_roles = self.action_roles.get(view.action, set())
        return user.role in allowed_roles

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        if request.user.is_editor:
            return True
        return obj.author_id == request.user.pk


class ArticlePermission(RolePermission):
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
    action_roles = {
        "list": ALL_ROLES,
        "retrieve": ALL_ROLES,
        "metadata": ALL_ROLES,
        "create": {JOURNALIST},
        "update": {EDITOR, JOURNALIST},
        "partial_update": {EDITOR, JOURNALIST},
        "destroy": {EDITOR, JOURNALIST},
    }
