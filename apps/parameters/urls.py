from django.urls import path
from .views import ParameterHomeView, ParameterSectionView

urlpatterns = [
    path("", ParameterHomeView.as_view(), name="parameter_home"),
    path("<slug:kind>/", ParameterSectionView.as_view(), name="parameter_section"),
]
