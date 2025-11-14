from django.contrib import admin
from .models import SeasonRule

@admin.register(SeasonRule)
class SeasonRuleAdmin(admin.ModelAdmin):
    list_display = ("name", "start_mmdd", "end_mmdd", "price_multiplier", "is_active")
    list_filter  = ("is_active",)
    search_fields = ("name",)
    fieldsets = (
        (None, {"fields": ("name", "is_active")}),
        ("Ventana", {"fields": ("start_mmdd", "end_mmdd")}),
        ("Precios", {"fields": ("price_multiplier", "vehicle_overrides")}),
    )
