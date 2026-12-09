"""Role groups and the permissions each group receives."""
from django.contrib.auth.models import Group, Permission

GROUP_NAMES = {
    "reader": "Reader",
    "editor": "Editor",
    "journalist": "Journalist",
}

# Permission codenames per role (see the task description).
ROLE_PERMISSIONS = {
    # Readers can only view articles and newsletters.
    "reader": [
        "view_article",
        "view_newsletter",
    ],
    # Editors can view, update, delete (and approve) articles/newsletters.
    "editor": [
        "view_article", "change_article", "delete_article",
        "approve_article",
        "view_newsletter", "change_newsletter", "delete_newsletter",
    ],
    # Journalists can create, view, update and delete them.
    "journalist": [
        "add_article", "view_article", "change_article", "delete_article",
        "add_newsletter", "view_newsletter", "change_newsletter",
        "delete_newsletter",
    ],
}


def get_role_group(role):
    """Return the group for a role, creating it with its permissions."""
    group, _ = Group.objects.get_or_create(name=GROUP_NAMES[role])
    permissions = Permission.objects.filter(
        content_type__app_label="news",
        codename__in=ROLE_PERMISSIONS[role],
    )
    group.permissions.set(permissions)
    return group


def assign_role_group(user):
    """Put the user in the group for their role and out of the others."""
    wanted_group = get_role_group(user.role)
    other_groups = Group.objects.filter(
        name__in=GROUP_NAMES.values()
    ).exclude(pk=wanted_group.pk)
    user.groups.remove(*other_groups)
    user.groups.add(wanted_group)
