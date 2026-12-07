from django.conf import settings
from django.db import models


class UserStory(models.Model):
    """User Story derivada de um pedido (UC-07). Um pedido tem no máximo uma."""

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        APPROVED = "approved", "Approved"

    request = models.OneToOneField(
        "feature_requests.FeatureRequest", on_delete=models.CASCADE, related_name="story"
    )
    # Texto no formato "As a … I want to … so that …".
    text = models.TextField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    # O rascunho veio do Claude (True) ou foi escrito à mão pelo PO (False).
    generated_by_ai = models.BooleanField(default=False)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return self.key

    @property
    def key(self) -> str:
        # Usa o número do pedido: US-042 vem de REQ-042 (rastreabilidade direta).
        return f"US-{self.request.number:03d}"


class AcceptanceCriterion(models.Model):
    story = models.ForeignKey(UserStory, on_delete=models.CASCADE, related_name="criteria")
    text = models.CharField(max_length=300)
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]

    def __str__(self) -> str:
        return self.text
