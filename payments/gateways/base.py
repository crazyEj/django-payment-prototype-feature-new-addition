"""
Abstract base class for payment gateway integrations.

To integrate a new gateway (e.g., DragonPay, Paynamics):
1. Create a new file (e.g., dragonpay.py) in this directory
2. Subclass PaymentGateway and implement all abstract methods
3. Register it in __init__.py's get_gateway() factory
"""

from abc import ABC, abstractmethod


class PaymentGateway(ABC):
    """
    Abstract base class for payment gateway integrations.

    All payment gateways must implement these methods to ensure
    a consistent interface for the payment processing workflow:
        initiate → redirect → callback → verify
    """

    @abstractmethod
    def get_name(self) -> str:
        """Return the gateway identifier string."""
        pass

    @abstractmethod
    def initiate_payment(self, payment, callback_url: str) -> dict:
        """
        Initiate a payment with the gateway.

        Args:
            payment: Payment model instance.
            callback_url: URL for the gateway to send callbacks to.

        Returns:
            dict with keys:
                - 'redirect_url': URL to redirect the user to.
                - 'gateway_ref': Reference ID from the gateway.
        """
        pass

    @abstractmethod
    def verify_callback(self, request_data: dict, payment) -> dict:
        """
        Verify and process a callback from the gateway.

        Args:
            request_data: The callback request data (GET or POST params).
            payment: Payment model instance.

        Returns:
            dict with keys:
                - 'verified': bool — whether the payment is verified.
                - 'status': str — new status (VERIFIED or FAILED).
                - 'message': str — human-readable message.
                - 'raw_response': dict — full gateway response for logging.
        """
        pass

    @abstractmethod
    def get_payment_status(self, gateway_ref: str) -> str:
        """
        Query the gateway for current payment status.

        Args:
            gateway_ref: The gateway reference ID.

        Returns:
            Status string: PENDING, PROCESSING, VERIFIED, FAILED.
        """
        pass
