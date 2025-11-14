from django.contrib import admin
from .models import VehiclePrice, Season

@admin.register(VehiclePrice)
class VehiclePriceAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "base", "included_km", "per_km")
    search_fields = ("name", "code")

@admin.register(Season)
class SeasonAdmin(admin.ModelAdmin):
    list_display = ("name", "start_day", "start_month", "end_day", "end_month", "multiplier", "active")
    list_filter = ("active",)
