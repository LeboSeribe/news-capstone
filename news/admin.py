"""Admin site configuration."""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Article, CustomUser, Newsletter, Publisher


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    """Show the role and subscriptions on the user pages."""

    list_display = ("username", "email", "role", "is_staff")
    list_filter = ("role", "is_staff", "is_superuser")
    fieldsets = UserAdmin.fieldsets + (
        ("News", {"fields": (
            "role", "subscribed_publishers", "subscribed_journalists",
        )}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("News", {"fields": ("email", "role")}),
    )


@admin.register(Publisher)
class PublisherAdmin(admin.ModelAdmin):
    """Manage publishers and choose their editors and journalists."""

    list_display = ("name",)
    filter_horizontal = ("editors", "journalists")


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    """Review articles and filter them by approval or publisher."""

    list_display = ("title", "author", "publisher", "approved", "created_at")
    list_filter = ("approved", "publisher")


@admin.register(Newsletter)
class NewsletterAdmin(admin.ModelAdmin):
    """Manage newsletters and the articles they contain."""

    list_display = ("title", "author", "created_at")
    filter_horizontal = ("articles",)
