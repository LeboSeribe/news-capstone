"""DRF serializers for the API."""
from rest_framework import serializers

from news.models import Article, CustomUser, Newsletter, Publisher


class PublisherSerializer(serializers.ModelSerializer):
    """A publisher with the ids of its editors and journalists."""

    class Meta:
        model = Publisher
        fields = ["id", "name", "description", "editors", "journalists"]
        read_only_fields = fields


class UserSerializer(serializers.ModelSerializer):
    """A user. Fields that do not suit the user's role are None."""

    independent_articles = serializers.SerializerMethodField()
    independent_newsletters = serializers.SerializerMethodField()

    class Meta:
        model = CustomUser
        fields = [
            "id", "username", "email", "role",
            "subscribed_publishers", "subscribed_journalists",
            "independent_articles", "independent_newsletters",
        ]
        read_only_fields = fields

    def get_independent_articles(self, user):
        articles = user.get_independent_articles()
        return None if articles is None else [a.pk for a in articles]

    def get_independent_newsletters(self, user):
        newsletters = user.get_independent_newsletters()
        return None if newsletters is None else [n.pk for n in newsletters]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if not instance.is_reader:
            data["subscribed_publishers"] = None
            data["subscribed_journalists"] = None
        return data


class ArticleSerializer(serializers.ModelSerializer):
    """An article. Approval is done by editors through /approve/ only."""

    author = serializers.PrimaryKeyRelatedField(read_only=True)
    author_name = serializers.CharField(
        source="author.username", read_only=True
    )
    publisher = serializers.PrimaryKeyRelatedField(
        queryset=Publisher.objects.all(), required=False, allow_null=True
    )

    class Meta:
        model = Article
        fields = [
            "id", "title", "content", "author", "author_name",
            "publisher", "created_at", "approved",
        ]
        read_only_fields = ["id", "created_at", "approved"]

    def validate(self, attrs):
        """The author must write for the chosen publisher."""
        if self.instance is not None:
            author = self.instance.author
            publisher = attrs.get("publisher", self.instance.publisher)
        else:
            author = self.context["request"].user
            publisher = attrs.get("publisher")
        if publisher and not publisher.journalists.filter(
                pk=author.pk).exists():
            raise serializers.ValidationError(
                {"publisher": "The author does not write for this publisher."}
            )
        return attrs


class NewsletterSerializer(serializers.ModelSerializer):
    """A newsletter; it can only contain approved articles."""

    author = serializers.PrimaryKeyRelatedField(read_only=True)
    author_name = serializers.CharField(
        source="author.username", read_only=True
    )
    articles = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Article.objects.filter(approved=True),
        required=False,
    )

    class Meta:
        model = Newsletter
        fields = [
            "id", "title", "description", "created_at",
            "author", "author_name", "articles",
        ]
        read_only_fields = ["id", "created_at"]
