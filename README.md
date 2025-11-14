# BCN Sprinter Bus – Django mínimo (Stripe + CORS)

## Requisitos
- Python 3.10+
- Claves de Stripe (modo test o live)

## Instalación
```bash
python -m venv venv && source venv/bin/activate  # En Windows: venv\Scripts\activate
pip install -r requirements.txt
python manage.py runserver 0.0.0.0:8000
```

## Configuración por variables de entorno (opcional)
- STRIPE_SECRET_KEY
- STRIPE_WEBHOOK_SECRET
- PUBLIC_BASE_URL
- EMAIL_HOST / EMAIL_HOST_USER / EMAIL_HOST_PASSWORD / EMAIL_PORT
- DEFAULT_FROM_EMAIL
- BOOKINGS_TO_EMAIL

## Endpoints
- POST `/api/create-checkout-session`
- POST `/api/stripe-webhook`

En tu `index.html` deja:
```js
const STRIPE_CHECKOUT_ENDPOINT = "/api/create-checkout-session";
```

Sirve el front y Django bajo el **mismo dominio/origen** para evitar CORS con Stripe.
