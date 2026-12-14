import hashlib

from django.conf import settings
from stripe import StripeClient


def create_checkout_url(course, user):
    client = StripeClient(settings.STRIPE_SECRET_KEY, max_network_retries=2)
    name_hash = hashlib.sha256(course.name.encode()).hexdigest()
    product = client.v1.products.create(
        {"name": course.name, "metadata": {"course_id": str(course.pk)}},
        options={"idempotency_key": f"course-product-{course.pk}-{name_hash}"},
    )
    price = client.v1.prices.create(
        {"product": product.id, "unit_amount": course.price_in_cents, "currency": "usd"},
        options={"idempotency_key": f"course-price-{product.id}-{course.price_in_cents}"},
    )
    session = client.v1.checkout.sessions.create({
        "mode": "payment",
        "line_items": [{"price": price.id, "quantity": 1}],
        "customer_email": user.email,
        "metadata": {"course_id": str(course.pk), "user_id": str(user.pk)},
        "success_url": settings.STRIPE_SUCCESS_URL,
        "cancel_url": settings.STRIPE_CANCEL_URL,
    })
    return session.url
