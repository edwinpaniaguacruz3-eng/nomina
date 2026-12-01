from django.urls import path
from .views import ApproveNoveltyView, NoveltyHomeView, NoveltySectionView

urlpatterns = [
    path("", NoveltyHomeView.as_view(), name="novelty_home"),
    path("<slug:kind>/", NoveltySectionView.as_view(), name="novelty_section"),
    path("<slug:kind>/<int:pk>/aprobar/", ApproveNoveltyView.as_view(), name="novelty_approve"),
]
