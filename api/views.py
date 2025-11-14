import json, hashlib, requests, stripe
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from decimal import Decimal, ROUND_HALF_UP


from django.conf import settings
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.core.cache import cache
from django.core.mail import send_mail
from django.utils import timezone 
from django.db import OperationalError, ProgrammingError
import stripe

stripe.api_key = settings.STRIPE_SECRET_KEY

# -------- Helpers de precio/tiempos --------

def _is_night(hhmm: str) -> bool:
    try:
        h = int((hhmm or "00:00").split(":")[0])
    except Exception:
        return False
    return (h >= 22) or (h < 6)

VEHICLE_TABLE = {
    "sprinter8":  {"base": 45.0, "included_km": 20, "per_km": 1.20},
    "sprinter15": {"base": 65.0, "included_km": 20, "per_km": 1.50},
    "minivan6":   {"base": 40.0, "included_km": 20, "per_km": 1.10},
}

# --- Helpers de precios ---

# Intenta usar la BD si existen los modelos; si no, cae a VEHICLE_TABLE
try:
    from .models import VehiclePrice  # opcional
except Exception:
    VehiclePrice = None

def _get_vehicle_rule(code: str):
    """
    Devuelve un dict {'base': float, 'included_km': int, 'per_km': float}
    para el vehículo indicado. Prioriza BD; fallback a VEHICLE_TABLE.
    """
    code = (code or "sprinter8").strip()

    # 1) BD (si está disponible)
    if VehiclePrice:
        try:
            vp = VehiclePrice.objects.get(code=code)
            return {
                "base": float(vp.base),
                "included_km": int(vp.included_km),
                "per_km": float(vp.per_km),
            }
        except Exception:
            pass

    # 2) Fallback a la tabla en memoria
    return VEHICLE_TABLE.get(code, VEHICLE_TABLE["sprinter8"])

SPEED_KMH = {  # velocidad media para heurística
    "sprinter8":  95,
    "sprinter15": 90,
    "minivan6":   100,
}

def _compute_amount_cents(p):
    vcode = p.get("vehicle", "sprinter8")
    rule = _get_vehicle_rule(vcode)  # base, included_km, per_km

    km = Decimal(str(p.get("km", 0) or 0))
    base = Decimal(str(rule["base"]))
    included = Decimal(str(rule["included_km"]))
    per_km = Decimal(str(rule["per_km"]))

    extra_km = km - included
    if extra_km < 0:
        extra_km = Decimal("0")

    price = base + extra_km * per_km

    night_mult = Decimal("1.20") if _is_night(p.get("time", "12:00")) else Decimal("1.00")

    weekend_mult = Decimal("1.00")
    try:
        from datetime import datetime
        d = datetime.strptime(p.get("date", ""), "%Y-%m-%d")
        if d.weekday() in (5, 6):
            weekend_mult = Decimal("1.10")
    except Exception:
        pass

    price = price * night_mult * weekend_mult

    cents = (price * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(cents)

def _duration_text(minutes: int) -> str:
    minutes = int(minutes or 0)
    h = minutes // 60
    m = minutes % 60
    return f"{h} h {m:02d} min" if h else f"{m} min"

def _compute_duration_minutes(p: dict) -> int:
    # 1) Duración real de Google si viene del front
    try:
        rd = int(p.get("route_duration_min") or 0)
        if rd > 0:
            return max(rd + 10, 1)  # +10 min operativa
    except Exception:
        pass

    # 2) Heurística por velocidad media
    km = float(p.get("km", 0) or 0)
    vehicle = p.get("vehicle", "sprinter8")
    speed = SPEED_KMH.get(vehicle, 95)
    minutes = int(round((km / max(speed, 1)) * 60))

    # ajustes
    minutes += 10  # operativo
    try:
        hh = int((p.get("time") or "12:00").split(":")[0])
        if 7 <= hh <= 10 or 17 <= hh <= 20:
            minutes += 15  # hora punta
    except Exception:
        pass
    rt = f"{(p.get('from') or '')} {(p.get('to') or '')}".lower()
    if "andorra" in rt or "francia" in rt or "france" in rt:
        minutes += 20  # frontera
    return max(minutes, 1)

def _compute_eta_fields(p: dict, duration_min: int) -> dict:
    tz = ZoneInfo("Europe/Madrid")
    date_str = p.get("date") or ""
    time_str = p.get("time") or "12:00"
    try:
        start_dt = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M").replace(tzinfo=tz)
    except Exception:
        return {}
    eta = start_dt + timedelta(minutes=int(duration_min))
    return {
        "duration_min": int(duration_min),
        "duration_text": _duration_text(duration_min),
        "start_iso": start_dt.isoformat(),
        "eta_iso": eta.isoformat(),
        "eta_human": eta.strftime("%d/%m/%Y %H:%M"),
    }

# -------- API: Directions (km + duración) con caché --------

@csrf_exempt
def route_km(request):
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)
    p = json.loads(request.body or "{}")
    origin = p.get("from") or p.get("origin")
    destination = p.get("to") or p.get("destination")
    if not origin or not destination:
        return JsonResponse({"error": "origin and destination required"}, status=400)

    api_key = getattr(settings, "GOOGLE_MAPS_SERVER_KEY", "")
    if not api_key:
        return JsonResponse({"error": "server_key_missing"}, status=500)

    ck = "route:" + hashlib.sha256(f"{origin}|{destination}".encode("utf-8")).hexdigest()
    cached = cache.get(ck)
    if cached:
        return JsonResponse({**cached, "cached": True})

    params = {
        "origin": origin,
        "destination": destination,
        "mode": "driving",
        "language": p.get("language", "es"),
        "region": p.get("region", "es"),
        "units": "metric",
        "departure_time": "now",
        "key": api_key,
    }
    url = "https://maps.googleapis.com/maps/api/directions/json"
    try:
        r = requests.get(url, params=params, timeout=10)
        data = r.json()
    except Exception as e:
        return JsonResponse({"error": "directions_request_failed", "details": str(e)}, status=502)

    if data.get("status") != "OK" or not data.get("routes"):
        return JsonResponse({"error": "directions_failed",
                             "status": data.get("status"),
                             "details": data.get("error_message")}, status=502)

    route = data["routes"][0]
    legs = route["legs"]
    dist_m = sum(leg["distance"]["value"] for leg in legs)
    dur_s = sum(leg["duration"]["value"] for leg in legs)

    result = {
        "km": round(dist_m / 1000.0, 1),
        "meters": dist_m,
        "duration_seconds": dur_s,
        "duration_min": int(round(dur_s / 60)),
        "polyline": route.get("overview_polyline", {}).get("points"),
        "summary": route.get("summary"),
        "warnings": route.get("warnings", []),
        "from_resolved": legs[0].get("start_address"),
        "to_resolved": legs[-1].get("end_address"),
    }
    cache.set(ck, result, 6 * 60 * 60)  # 6h
    return JsonResponse(result)

# -------- API: Quote --------

@csrf_exempt
def quote(request):
    try:
        if request.method != "POST":
            return JsonResponse({"error": "POST required"}, status=405)

        p = json.loads(request.body or "{}")

        amount_cents = _compute_amount_cents(p)
        duration_min = _compute_duration_minutes(p)
        eta_fields   = _compute_eta_fields(p, duration_min)

        vehicle_code = p.get("vehicle", "sprinter8")
        rule = VEHICLE_TABLE.get(vehicle_code, VEHICLE_TABLE["sprinter8"])

        # multiplicador fin de semana
        weekend_mult = 1.00
        try:
            if p.get("date"):
                d = datetime.strptime(p["date"], "%Y-%m-%d")
                if d.weekday() in (5, 6):
                    weekend_mult = 1.10
        except Exception:
            pass

        body = {
            "currency": "eur",
            "amount": amount_cents,
            "price": round(amount_cents / 100.0, 2),
            "km": round(float(p.get("km", 0) or 0), 1),
            "included_km": rule["included_km"],
            "per_km": rule["per_km"],
            "night_multiplier": 1.20 if _is_night(p.get("time", "12:00")) else 1.00,
            "weekend_multiplier": weekend_mult,
            "season": "DEFAULT",
            "vehicle": vehicle_code,
            "duration_min": duration_min,
            "duration_text": f"{duration_min // 60} h {duration_min % 60} min",
            **eta_fields,  # incluye eta_iso, eta_human, start_iso, etc.
        }

        return JsonResponse(body)

    except (OperationalError, ProgrammingError):
        return JsonResponse(
            {"error": "Base de datos no inicializada. Ejecuta 'makemigrations' y 'migrate'."},
            status=500
        )
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)

# -------- API: Stripe (Pay Now) --------

@csrf_exempt
def create_checkout_session(request):
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)
    payload = json.loads(request.body or "{}")

    # validar fecha/hora futura
    _, err = _ensure_future_dt_or_error(payload)
    if err:  # si es pasada -> error 400
        return err

    desc = (f"Traslado {payload.get('from')} → {payload.get('to')} | "
            f"{payload.get('date')} {payload.get('time')} | "
            f"{payload.get('vehicle')} | {payload.get('pax')} pax | {payload.get('km')} km")

    amount_cents = _compute_amount_cents(payload)  # ya lo tienes en tu código

    session = stripe.checkout.Session.create(
        mode="payment",
        customer_email=payload.get("email"),
        invoice_creation={"enabled": True},
        locale=payload.get("locale","es"),
        line_items=[{
            "price_data": {
                "currency": payload.get("currency","eur"),
                "product_data": {"name":"BCN Sprinter Bus", "description": desc},
                "unit_amount": amount_cents
            },
            "quantity": 1
        }],
        metadata=payload,
        success_url=f"{payload.get('baseUrl', settings.PUBLIC_BASE_URL)}/?success=1",
        cancel_url=f"{payload.get('baseUrl', settings.PUBLIC_BASE_URL)}/?canceled=1",
    )
    return JsonResponse({"url": session.url})

# -------- API: Webhook Stripe --------

@csrf_exempt
def stripe_webhook(request):
    sig = request.headers.get("stripe-signature")
    try:
        event = stripe.Webhook.construct_event(
            request.body, sig, settings.STRIPE_WEBHOOK_SECRET
        )
    except Exception as e:
        return HttpResponse(str(e), status=400)

    if event["type"] == "checkout.session.completed":
        s = event["data"]["object"]
        md = s.get("metadata", {})
        to = [s.get("customer_details",{}).get("email"), settings.BOOKINGS_TO_EMAIL]
        html = (
            f"<h2>Reserva confirmada – BCN Sprinter Bus</h2>"
            f"<p><b>Cliente:</b> {md.get('name','(sin nombre)')} ({to[0] or ''})</p>"
            f"<p><b>Ruta:</b> {md.get('from')} → {md.get('to')}</p>"
            f"<p><b>Fecha/Hora:</b> {md.get('date')} {md.get('time')}</p>"
            f"<p><b>Vehículo:</b> {md.get('vehicle')} · <b>Pasajeros:</b> {md.get('pax')} · "
            f"<b>Distancia:</b> {md.get('km')} km</p>"
            f"<p>La factura oficial la envía Stripe automáticamente con el pago.</p>"
        )
        try:
            send_mail("Reserva confirmada – BCN Sprinter Bus", "", settings.DEFAULT_FROM_EMAIL,
                      [x for x in to if x], html_message=html)
        except Exception:
            pass
    return HttpResponse("ok")

# -------- API: Pre-reserva (pagar después) --------

@csrf_exempt
def book_cash(request):
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)
    payload = json.loads(request.body or "{}")

    # validar fecha/hora futura
    start_dt, err = _ensure_future_dt_or_error(payload)
    if err:
        return err

    # (re)calcular importe seguro
    amount_cents = _compute_amount_cents(payload)

    # … aquí tu lógica de guardar/pre-reserva y enviar emails …
    # ejemplo mínimo:
    try:
        to = [payload.get("email"), settings.BOOKINGS_TO_EMAIL]
        html = (
            f"<h2>Pre-reserva recibida – BCN Sprinter Bus</h2>"
            f"<p><b>Cliente:</b> {payload.get('name','(sin nombre)')} ({payload.get('email')})</p>"
            f"<p><b>Ruta:</b> {payload.get('from')} → {payload.get('to')}</p>"
            f"<p><b>Fecha/Hora:</b> {payload.get('date')} {payload.get('time')}</p>"
            f"<p><b>Vehículo:</b> {payload.get('vehicle')} · <b>Pasajeros:</b> {payload.get('pax')} · "
            f"<b>KM:</b> {payload.get('km')}</p>"
            f"<p><b>Importe estimado:</b> {amount_cents/100:.2f} €</p>"
        )
        send_mail("Pre-reserva recibida – BCN Sprinter Bus", "", settings.DEFAULT_FROM_EMAIL,
                  [x for x in to if x], html_message=html)
    except Exception:
        pass

    # puedes devolver también ETA y duración si ya los calculas en /api/quote
    return JsonResponse({"ok": True, "amount": amount_cents})


# ---- helper: parsea fecha/hora locales del formulario y valida futuro
def _parse_dt_local(date_str: str, time_str: str):
    """Devuelve datetime aware en TZ del proyecto o None si no se puede parsear."""
    try:
        naive = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
    except Exception:
        return None
    return timezone.make_aware(naive, timezone.get_current_timezone())

def _ensure_future_dt_or_error(payload):
    dt = _parse_dt_local(payload.get("date",""), payload.get("time",""))
    if not dt:
        return None, JsonResponse({"error": "Fecha u hora inválida."}, status=400)
    if dt < timezone.now():
        return None, JsonResponse({"error": "La hora seleccionada ya ha pasado. Elige una futura."}, status=400)
    return dt, None


@csrf_exempt
def create_checkout_session(request):
    try:
        if request.method != "POST":
            return JsonResponse({"error": "POST required"}, status=405)

        payload = json.loads(request.body or "{}")

        # Recalcula en servidor (seguro)
        amount_cents = _compute_amount_cents(payload)

        desc = (f"Traslado {payload.get('from')} → {payload.get('to')} | "
                f"{payload.get('date')} {payload.get('time')} | "
                f"{payload.get('vehicle')} | {payload.get('pax')} pax | {payload.get('km')} km")

        session = stripe.checkout.Session.create(
            mode="payment",
            customer_email=payload.get("email"),
            invoice_creation={"enabled": True},
            locale=payload.get("locale", "es"),
            line_items=[{
                "price_data": {
                    "currency": payload.get("currency", "eur"),
                    "product_data": {"name": "BCN Sprinter Bus", "description": desc},
                    "unit_amount": amount_cents
                },
                "quantity": 1
            }],
            metadata=payload | {"amount": amount_cents},  # guardamos el importe real
            success_url=f"{payload.get('baseUrl', settings.PUBLIC_BASE_URL)}/?success=1",
            cancel_url=f"{payload.get('baseUrl', settings.PUBLIC_BASE_URL)}/?canceled=1",
        )
        return JsonResponse({"url": session.url})

    except stripe.error.AuthenticationError:
        return JsonResponse({"error": "Stripe API key inválida."}, status=400)
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)