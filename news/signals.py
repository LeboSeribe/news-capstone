"""Signals: tell subscribers when an article has been approved."""
from django.db.models.signals import post_save
from django.dispatch import receiver

from . import services
from .models import Article


@receiver(post_save, sender=Article)
def notify_subscribers_on_approval(sender, instance, **kwargs):
    """Email subscribers and post to X once an article is approved."""
    if not instance.approved or instance.subscribers_notified:
        return

    # Mark it first so that saving again can never send it twice.
    Article.objects.filter(pk=instance.pk).update(subscribers_notified=True)
    instance.subscribers_notified = True

    services.send_article_email(instance)
    services.post_article_to_x(instance)
