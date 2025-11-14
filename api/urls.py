from django.urls import path
from .views import (
    quote, create_checkout_session, stripe_webhook, book_cash, route_km
)

urlpatterns = [
    path("quote", quote, name="quote"),
    path("create-checkout-session", create_checkout_session, name="create_checkout_session"),
    path("book-cash", book_cash, name="book_cash"),
    path("route-km", route_km, name="route_km"),
    path("stripe-webhook", stripe_webhook, name="stripe_webhook"),
]
