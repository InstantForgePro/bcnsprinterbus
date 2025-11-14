from django.db import models

class SeasonRule(models.Model):
    """
    Regla estacional recurrente (se evalúa por mes-día, ignorando el año).
    Si el rango cruza fin de año (p.ej. 12-15 a 01-10), úsalo tal cual.
    Puedes fijar multiplicador general (= price_multiplier) y/o por vehículo (vehicle_overrides).
    """
    name = models.CharField(max_length=50)
    start_mmdd = models.CharField(max_length=5, help_text="MM-DD (ej. 06-01)")
    end_mmdd   = models.CharField(max_length=5, help_text="MM-DD (ej. 09-30)")
    price_multiplier = models.DecimalField(max_digits=5, decimal_places=2, default=1.00)
    vehicle_overrides = models.JSONField(blank=True, null=True, help_text='Ej: {"sprinter8":1.15,"sprinter15":1.10}')
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} {self.start_mmdd}→{self.end_mmdd} x{self.price_multiplier}"

    def matches(self, date_obj):
        """Devuelve True si date_obj cae dentro del rango (por MM-DD, con soporte de wrap de año)."""
        mmdd = date_obj.strftime("%m-%d")
        if self.start_mmdd <= self.end_mmdd:
            return self.start_mmdd <= mmdd <= self.end_mmdd
        # cruza año (wrap)
        return (mmdd >= self.start_mmdd) or (mmdd <= self.end_mmdd)

    def multiplier_for_vehicle(self, vehicle_code: str) -> float:
        if self.vehicle_overrides and vehicle_code in self.vehicle_overrides:
            try:
                return float(self.vehicle_overrides[vehicle_code])
            except Exception:
                pass
        return float(self.price_multiplier or 1.0)
