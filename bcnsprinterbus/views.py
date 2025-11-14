# bcnsprinterbus/views.py
from django.conf import settings
from django.shortcuts import render

def home(request):
    return render(request, "index.html", {
        "GMAPS_API_KEY": getattr(settings, "GOOGLE_MAPS_API_KEY", "")
    })
