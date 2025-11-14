from django.db import models

class VehiclePrice(models.Model):
    code = models.SlugField(unique=True, help_text="Ej: sprinter8, sprinter15, minivan6")
    name = models.CharField(max_length=80)
    base = models.DecimalField(max_digits=8, decimal_places=2, help_text="€ base")
    included_km = models.PositiveIntegerField(default=20)
    per_km = models.DecimalField(max_digits=6, decimal_places=2, help_text="€/km")

    def __str__(self):
        return f"{self.name} ({self.code})"

class Season(models.Model):
    name = models.CharField(max_length=80)
    # Ventana anual (se repite cada año)
    start_month = models.PositiveSmallIntegerField()
    start_day   = models.PositiveSmallIntegerField()
    end_month   = models.PositiveSmallIntegerField()
    end_day     = models.PositiveSmallIntegerField()
    multiplier  = models.DecimalField(max_digits=5, decimal_places=2, default=1.00,
                                      help_text="Factor: 1.15 = +15%")
    active      = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Temporada (ventana anual)"
        verbose_name_plural = "Temporadas (ventanas anuales)"

    def __str__(self):
        return f"{self.name} {self.start_day:02}/{self.start_month:02}–{self.end_day:02}/{self.end_month:02} x{self.multiplier}"
