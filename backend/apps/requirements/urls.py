from django.urls import path

from apps.requirements import views

urlpatterns = [
    path("stories/", views.StoryListView.as_view(), name="stories"),
    path("requests/<int:pk>/story/", views.StoryView.as_view(), name="story"),
    path(
        "requests/<int:pk>/story/generate/",
        views.GenerateStoryView.as_view(),
        name="story-generate",
    ),
    path("traceability/", views.TraceabilityView.as_view(), name="traceability"),
]
