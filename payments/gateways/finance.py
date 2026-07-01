from django.urls import reverse
from .base import PaymentGateway

class FinanceGateway(PaymentGateway):
    """
    Manual Bank Transfer (Finance) Gateway.
    
    Instead of redirecting to an external provider, this redirects to a local 
    page where the user views transfer instructions and uploads a proof of payment.
    """
    
    def get_name(self) -> str:
        return 'finance'
    
    def initiate_payment(self, payment, callback_url: str) -> dict:
        """
        Initiate a finance payment.
        
        Args:
            payment: Payment model instance
            callback_url: URL for the gateway to send callbacks to (not used directly here)
            
        Returns:
            dict with keys:
                - 'redirect_url': URL to the proof upload page
                - 'gateway_ref': The local invoice number
        """
        # The redirect URL points to our upload proof page
        redirect_url = reverse('finance_upload_proof', kwargs={'payment_id': payment.id})
        
        return {
            'redirect_url': redirect_url,
            'gateway_ref': payment.invoice_number,
        }
    
    def verify_callback(self, request_data: dict, payment) -> dict:
        """
        Verify callback is not strictly used for finance, as verification is done
        manually by an admin. We just return the current status.
        """
        if payment.status == 'VERIFIED':
            return {
                'verified': True,
                'status': 'VERIFIED',
                'message': 'Payment manually verified by admin.',
                'raw_response': {},
            }
        
        return {
            'verified': False,
            'status': payment.status,
            'message': f'Payment is currently {payment.status}.',
            'raw_response': {},
        }
    
    def get_payment_status(self, gateway_ref: str) -> str:
        """
        Payment status is determined by the local database for manual payments.
        We can't easily query this without the payment object, but typically
        it's handled by the models directly.
        """
        return 'PROCESSING'
