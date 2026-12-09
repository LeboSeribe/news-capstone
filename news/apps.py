"""Application configuration."""
from django.apps import AppConfig
from django.db.models.signals import post_migrate


def create_role_groups(sender, **kwargs):
    """Create the Reader, Editor and Journalist groups after migrating."""
    from .permissions import GROUP_NAMES, get_role_group

    for role in GROUP_NAMES:
        get_role_group(role)


class NewsConfig(AppConfig):
    """Configuration for the news app."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "news"

    def ready(self):
        """Register the signal receivers and create the role groups."""
        from . import signals  # noqa: F401  (registers the receivers)

        post_migrate.connect(create_role_groups, sender=self)
