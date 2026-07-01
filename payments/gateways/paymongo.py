import json
import logging
from django.conf import settings
from django.urls import reverse
from .base import PaymentGateway
import requests

logger = logging.getLogger(__name__)

class PayMongoGateway(PaymentGateway):
    """PayMongo payment gateway integration.
    
    Supports GCash, Maya, and Cards natively in PHP.
    """
    
    def get_name(self) -> str:
        return 'paymongo'
    
    def initiate_payment(self, payment, callback_url: str) -> dict:
        api_key = getattr(settings, 'PAYMONGO_SECRET_KEY', '')
        if not api_key:
            logger.error("PAYMONGO_SECRET_KEY is missing from settings.")
            raise ValueError("Payment gateway is not properly configured.")
            
        amount_centavos = int(payment.amount * 100)
        
        if '?' in callback_url:
            callback_url = f"{callback_url}&pid={payment.pk}"
        else:
            callback_url = f"{callback_url}?pid={payment.pk}"
            
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        
        try:
            # 1. Create Payment Intent
            pi_payload = {
                "data": {
                    "attributes": {
                        "amount": amount_centavos,
                        "payment_method_allowed": ["gcash"],
                        "currency": "PHP",
                        "description": f"{payment.course.name} Enrollment"
                    }
                }
            }
            pi_resp = requests.post("https://api.paymongo.com/v1/payment_intents", json=pi_payload, auth=(api_key, ""), headers=headers)
            pi_resp.raise_for_status()
            pi_data = pi_resp.json()
            pi_id = pi_data['data']['id']
            client_key = pi_data['data']['attributes']['client_key']
            
            # 2. Create Payment Method (GCash)
            pm_payload = {
                "data": {
                    "attributes": {
                        "type": "gcash"
                    }
                }
            }
            pm_resp = requests.post("https://api.paymongo.com/v1/payment_methods", json=pm_payload, auth=(api_key, ""), headers=headers)
            pm_resp.raise_for_status()
            pm_id = pm_resp.json()['data']['id']
            
            # 3. Attach Payment Method to Intent
            attach_payload = {
                "data": {
                    "attributes": {
                        "payment_method": pm_id,
                        "client_key": client_key,
                        "return_url": callback_url
                    }
                }
            }
            attach_resp = requests.post(f"https://api.paymongo.com/v1/payment_intents/{pi_id}/attach", json=attach_payload, auth=(api_key, ""), headers=headers)
            attach_resp.raise_for_status()
            
            attach_data = attach_resp.json()
            next_action = attach_data['data']['attributes'].get('next_action')
            
            if not next_action:
                raise Exception("No redirect URL provided by PayMongo.")
                
            redirect_url = next_action['redirect']['url']
            logger.info("PayMongo Payment Intent created: %s", pi_id)
            
            return {
                "redirect_url": redirect_url,
                "gateway_ref": pi_id
            }
            
        except requests.exceptions.RequestException as e:
            logger.error("PayMongo API error: %s", str(e))
            if hasattr(e, 'response') and e.response is not None:
                logger.error("PayMongo API response: %s", e.response.text)
            raise Exception("Failed to connect to PayMongo.") from e

    def verify_callback(self, request_data: dict, payment) -> dict:
        """Verify the payment status after redirection."""
        session_id = payment.gateway_ref
        
        if not session_id:
            return {
                "verified": False,
                "status": "FAILED",
                "message": "Missing gateway reference.",
                "raw_response": {}
            }
            
        api_key = getattr(settings, 'PAYMONGO_SECRET_KEY', '')
        url = f"https://api.paymongo.com/v1/payment_intents/{session_id}"
        
        try:
            response = requests.get(url, auth=(api_key, ""), headers={"Accept": "application/json"})
            response.raise_for_status()
            data = response.json()
            
            status = data['data']['attributes']['status']
            
            if status == 'succeeded':
                return {
                    "verified": True,
                    "status": "VERIFIED",
                    "message": "Payment verified via PayMongo Payment Intent.",
                    "raw_response": data
                }
            else:
                return {
                    "verified": False,
                    "status": "FAILED",
                    "message": f"Payment status is {status}.",
                    "raw_response": data
                }
                
        except Exception as e:
            logger.error("PayMongo Verification Error: %s", str(e))
            return {
                "verified": False,
                "status": "FAILED",
                "message": "Failed to verify with PayMongo API.",
                "raw_response": {}
            }
            
    def get_payment_status(self, gateway_ref: str) -> str:
        api_key = getattr(settings, 'PAYMONGO_SECRET_KEY', '')
        url = f"https://api.paymongo.com/v1/payment_intents/{gateway_ref}"
        
        try:
            response = requests.get(url, auth=(api_key, ""), headers={"Accept": "application/json"})
            if response.status_code == 200:
                data = response.json()
                if data['data']['attributes']['status'] == 'succeeded':
                    return 'VERIFIED'
            return 'PROCESSING'
        except:
            return 'PROCESSING'
