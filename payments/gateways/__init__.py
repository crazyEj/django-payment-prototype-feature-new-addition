"""
Payment gateway factory module.

Uses the Strategy Pattern to allow swapping payment gateways via settings.
Currently supports:
    - 'paymongo': PayMongo gateway
    - 'stripe': Stripe gateway
    - 'finance': Manual Bank Transfer gateway
    
Future gateways:
    - 'dragonpay': DragonPay integration
    - 'paynamics': Paynamics integration
"""

from django.conf import settings


def get_gateway(gateway_name=None):
    """
    Factory function to instantiate the configured payment gateway.

    Reads PAYMENT_GATEWAY from Django settings if no gateway_name is provided,
    and returns the corresponding gateway instance.

    Args:
        gateway_name (str, optional): The name of the gateway to load. Defaults to settings.PAYMENT_GATEWAY.

    Returns:
        PaymentGateway: An instance of the configured gateway.

    Raises:
        ValueError: If the configured gateway name is unknown.
    """
    gateway_name = gateway_name or getattr(settings, 'PAYMENT_GATEWAY', 'paymongo')
    if gateway_name == 'paymongo':
        from .paymongo import PayMongoGateway
        return PayMongoGateway()
    elif gateway_name == 'stripe':
        from .stripe_gw import StripeGateway
        return StripeGateway()
    elif gateway_name == 'finance':
        from .finance import FinanceGateway
        return FinanceGateway()
    # Future:
    # elif gateway_name == 'dragonpay':
    #     from .dragonpay import DragonPayGateway
    #     return DragonPayGateway()
    # elif gateway_name == 'finance':
    #     from .finance import FinanceGateway
    #     return FinanceGateway()
    else:
        raise ValueError(f'Unknown payment gateway: {gateway_name}')
