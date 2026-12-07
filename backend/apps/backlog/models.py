from django.conf import settings
from django.db import models


class Team(models.Model):
    """Equipa de desenvolvimento do workspace (ex.: "Team Alpha")."""

    workspace = models.ForeignKey(
        "collaboration.Workspace", on_delete=models.CASCADE, related_name="teams"
    )
    name = models.CharField(max_length=40)
    members = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name="teams")

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["workspace", "name"], name="team_unique_name")
        ]

    def __str__(self) -> str:
        return self.name


class Sprint(models.Model):
    workspace = models.ForeignKey(
        "collaboration.Workspace", on_delete=models.CASCADE, related_name="sprints"
    )
    name = models.CharField(max_length=40)
    start_date = models.DateField()
    end_date = models.DateField()

    class Meta:
        ordering = ["start_date", "id"]
        constraints = [
            models.UniqueConstraint(fields=["workspace", "name"], name="sprint_unique_name")
        ]

    def __str__(self) -> str:
        return self.name


class BacklogItem(models.Model):
    """Um pedido no backlog: sem sprint está no backlog geral, com sprint no sprint backlog."""

    request = models.OneToOneField(
        "feature_requests.FeatureRequest", on_delete=models.CASCADE, related_name="backlog_item"
    )
    sprint = models.ForeignKey(
        Sprint, null=True, blank=True, on_delete=models.SET_NULL, related_name="items"
    )
    team = models.ForeignKey(
        Team, null=True, blank=True, on_delete=models.SET_NULL, related_name="items"
    )
    # Ordem no backlog: menor primeiro.
    position = models.PositiveIntegerField(default=0)

    def __str__(self) -> str:
        return f"{self.request} · {self.sprint or 'backlog'}"


class TaskStatus(models.TextChoices):
    TODO = "todo", "To do"
    IN_PROGRESS = "in_progress", "In progress"
    REVIEW = "review", "Review"
    DONE = "done", "Done"


class Task(models.Model):
    """Tarefa técnica ligada ao pedido de origem (UC-11)."""

    item = models.ForeignKey(BacklogItem, on_delete=models.CASCADE, related_name="tasks")
    title = models.CharField(max_length=120)
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    status = models.CharField(max_length=20, choices=TaskStatus.choices, default=TaskStatus.TODO)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]

    def __str__(self) -> str:
        return self.title
