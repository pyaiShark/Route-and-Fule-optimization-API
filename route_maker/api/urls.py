from django.urls import path
from . import views
urlpatterns = [
    path('', views.RouteAPIView.as_view(), name='route'),
]