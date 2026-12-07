from django.urls import path

from apps.backlog import views

urlpatterns = [
    path("backlog/", views.BacklogView.as_view(), name="backlog"),
    path("backlog/sprints/", views.SprintCreateView.as_view(), name="backlog-sprints"),
    path("backlog/teams/", views.TeamCreateView.as_view(), name="backlog-teams"),
    path("backlog/items/<int:request_id>/", views.ItemView.as_view(), name="backlog-item"),
    path(
        "backlog/items/<int:request_id>/tasks/",
        views.TaskCreateView.as_view(),
        name="backlog-tasks",
    ),
    path("backlog/tasks/<int:pk>/", views.TaskView.as_view(), name="backlog-task"),
]
