from django.db import models


class Release(models.Model):
    """Release do roadmap (UC-04): janela de trabalho que termina na data de entrega."""

    workspace = models.ForeignKey(
        "collaboration.Workspace", on_delete=models.CASCADE, related_name="releases"
    )
    name = models.CharField(max_length=40)
    start_date = models.DateField()
    release_date = models.DateField()

    class Meta:
        ordering = ["release_date", "id"]
        constraints = [
            models.UniqueConstraint(fields=["workspace", "name"], name="release_unique_name")
        ]

    def __str__(self) -> str:
        return self.name


class Milestone(models.Model):
    release = models.ForeignKey(Release, on_delete=models.CASCADE, related_name="milestones")
    name = models.CharField(max_length=80)
    date = models.DateField()

    class Meta:
        ordering = ["date", "id"]

    def __str__(self) -> str:
        return f"{self.release} · {self.name}"


class PlannedFeature(models.Model):
    """Um pedido planeado numa release. Regra: um pedido está no máximo numa release."""

    request = models.OneToOneField(
        "feature_requests.FeatureRequest", on_delete=models.CASCADE, related_name="planned"
    )
    release = models.ForeignKey(Release, on_delete=models.CASCADE, related_name="features")
    # Pedido de que esta funcionalidade depende ("depends on" no WF-09).
    depends_on = models.ForeignKey(
        "feature_requests.FeatureRequest",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    def __str__(self) -> str:
        return f"{self.request} in {self.release}"
