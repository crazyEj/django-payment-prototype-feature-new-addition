import logging
import stripe
from django.conf import settings
from django.urls import reverse

from .base import PaymentGateway
from payments.models import Payment

logger = logging.getLogger(__name__)

class StripeGateway(PaymentGateway):
    """
    Real integration with Stripe's Checkout API.
    """

    name = "stripe"
    display_name = "Stripe"

    def get_name(self) -> str:
        return self.name

    def initiate_payment(self, payment, callback_url=None) -> dict:
        """
        Creates a Checkout Session via the Stripe API and returns the checkout URL.
        """
        stripe.api_key = settings.STRIPE_SECRET_KEY
        
        # Ensure callback_url has the payment pk (pid) so the callback view can find it
        if not callback_url:
            callback_url = f"{settings.SITE_URL}{reverse('payment_callback')}?pid={payment.pk}"
        elif '?' not in callback_url:
            callback_url = f"{callback_url}?pid={payment.pk}"
        elif 'pid=' not in callback_url:
            callback_url = f"{callback_url}&pid={payment.pk}"
        
        # Stripe expects the amount in centavos (PHP 1.00 = 100 centavos)
        amount_cents = int(payment.amount * 100)
        
        try:
            session = stripe.checkout.Session.create(
                payment_method_types=['card'],
                line_items=[{
                    'price_data': {
                        'currency': 'php',
                        'product_data': {
                            'name': payment.course.name,
                            'description': payment.course.description[:255] if payment.course.description else "Course Fee",
                        },
                        'unit_amount': amount_cents,
                    },
                    'quantity': 1,
                }],
                mode='payment',
                # Stripe magically replaces {CHECKOUT_SESSION_ID} with the actual session ID
                success_url=f"{callback_url}&gateway_ref={{CHECKOUT_SESSION_ID}}",
                cancel_url=f"{callback_url}&gateway_ref={{CHECKOUT_SESSION_ID}}",
                client_reference_id=str(payment.pk),
            )
            
            # Save the Stripe checkout session ID on the payment record
            payment.gateway_ref = session.id
            payment.save(update_fields=["gateway_ref"])
            
            return {"redirect_url": session.url, "gateway_ref": session.id}
            
        except Exception as e:
            logger.error("Stripe API Error during initiate: %s", e)
            raise Exception("Failed to connect to Stripe.")

    def verify_callback(self, request_data: dict, payment) -> dict:
        """
        When the user is redirected back to the site, we query the Stripe API
        to check if the checkout session was successfully paid.
        """
        gateway_ref = request_data.get("gateway_ref", "") or payment.gateway_ref
        
        if not gateway_ref or not gateway_ref.startswith("cs_test_") and not gateway_ref.startswith("cs_live_"):
            # Depending on test/live keys Stripe session IDs start with cs_test_ or cs_live_
            if not gateway_ref.startswith("cs_"):
                logger.warning("Payment %s has no valid Stripe checkout session ID.", payment.pk)
                return {'verified': False, 'status': 'FAILED', 'message': 'Invalid Stripe session ID.', 'raw_response': {}}
            
        stripe.api_key = settings.STRIPE_SECRET_KEY
        
        try:
            session = stripe.checkout.Session.retrieve(gateway_ref)
            
            if session.payment_status == 'paid':
                return {
                    'verified': True,
                    'status': 'VERIFIED',
                    'message': 'Payment verified successfully (Stripe)',
                    'raw_response': session.to_dict(),
                }
                
            logger.info("Stripe session %s is not paid yet.", gateway_ref)
            return {
                'verified': False,
                'status': 'FAILED',
                'message': 'Payment is still processing or failed.',
                'raw_response': session.to_dict(),
            }
            
        except Exception as e:
            logger.error("Stripe API Error during verify: %s", e)
            return {'verified': False, 'status': 'FAILED', 'message': 'Stripe API Error.', 'raw_response': {}}

    def get_payment_status(self, gateway_ref: str) -> str:
        """
        Query Stripe to get the current status of the payment.
        """
        if not gateway_ref or not gateway_ref.startswith("cs_"):
            return Payment.Status.FAILED

        stripe.api_key = settings.STRIPE_SECRET_KEY
        
        try:
            session = stripe.checkout.Session.retrieve(gateway_ref)
            if session.payment_status == 'paid':
                return Payment.Status.VERIFIED
            
            return Payment.Status.PROCESSING
            
        except Exception:
            return Payment.Status.PROCESSING
