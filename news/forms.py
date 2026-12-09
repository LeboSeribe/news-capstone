"""Forms used by the website."""
from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import Article, CustomUser, Newsletter


class RegistrationForm(UserCreationForm):
    """Sign-up form where the user picks a role."""

    email = forms.EmailField(required=True)
    role = forms.ChoiceField(
        choices=CustomUser.ROLE_CHOICES, initial=CustomUser.READER
    )

    class Meta(UserCreationForm.Meta):
        model = CustomUser
        fields = ("username", "email", "role")


class ArticleForm(forms.ModelForm):
    """Create or edit an article.

    The form must be given an instance that already has its author set, so
    the publisher list only shows the author's own publishers.
    """

    class Meta:
        model = Article
        fields = ["title", "content", "publisher"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        author = self.instance.author
        self.fields["publisher"].queryset = (
            author.journalist_of_publishers.all()
        )
        self.fields["publisher"].required = False
        self.fields["publisher"].empty_label = "Independent (no publisher)"


class NewsletterForm(forms.ModelForm):
    """Create or edit a newsletter made of approved articles."""

    class Meta:
        model = Newsletter
        fields = ["title", "description", "articles"]
        widgets = {"articles": forms.CheckboxSelectMultiple}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["articles"].queryset = Article.objects.filter(
            approved=True
        )
