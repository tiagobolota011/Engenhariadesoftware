from django.urls import path

from apps.roadmap import views

urlpatterns = [
    path("roadmap/", views.RoadmapView.as_view(), name="roadmap"),
    path(
        "roadmap/releases/<int:pk>/milestones/",
        views.MilestoneView.as_view(),
        name="roadmap-milestones",
    ),
    path("roadmap/releases/<int:pk>/features/", views.FeatureView.as_view(), name="roadmap-plan"),
    path(
        "roadmap/features/<int:request_id>/",
        views.PlannedFeatureView.as_view(),
        name="roadmap-feature",
    ),
]
