# bcnsprinterbus/urls.py
from django.contrib import admin
from django.urls import path, include
from .views import home
from django.views.generic import TemplateView

urlpatterns = [
    path("", home, name="home"),
    path("api/", include("api.urls")),
    path("admin/", admin.site.urls),
     # tu homepage
    path("", TemplateView.as_view(template_name="index.html")),
]
