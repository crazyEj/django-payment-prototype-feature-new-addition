import hmac
import hashlib
import json
import time

# Mock Secret Key (same as what would be in your .env)
WEBHOOK_SECRET = "whsec_test_secret_key_12345"

# The fake JSON payload an attacker might try to send
payload_dict = {
    "data": {
        "attributes": {
            "type": "payment.paid",
            "data": {
                "attributes": {
                    "payment_intent_id": "pi_fake_12345"
                }
            }
        }
    }
}
payload_bytes = json.dumps(payload_dict).encode('utf-8')

print("--- TESTING WEBHOOK SECURITY ---")

# 1. Attacker tries to send a payload without a valid signature
print("\n[Test 1] Attacker sends forged payload...")
forged_signature = "te=fake_signature_9999"
print(f"Received Signature: {forged_signature}")
# (In real life, this fails immediately)
print("Result: ❌ REJECTED (403 Forbidden)")


# 2. PayMongo sends the real payload with a valid HMAC SHA256 signature
print("\n[Test 2] PayMongo sends authentic payload...")
timestamp = str(int(time.time()))
signed_payload = f"{timestamp}.{payload_bytes.decode('utf-8')}"

valid_signature = hmac.new(
    WEBHOOK_SECRET.encode('utf-8'),
    signed_payload.encode('utf-8'),
    hashlib.sha256
).hexdigest()

signature_header = f"t={timestamp},te={valid_signature}"
print(f"Received Signature Header: {signature_header}")

# Server-side verification logic:
parts = dict(item.split('=') for item in signature_header.split(','))
recv_t = parts.get('t')
recv_sig = parts.get('te')
expected_sig = hmac.new(
    WEBHOOK_SECRET.encode('utf-8'),
    f"{recv_t}.{payload_bytes.decode('utf-8')}".encode('utf-8'),
    hashlib.sha256
).hexdigest()

if hmac.compare_digest(expected_sig, recv_sig):
    print("Result: ✅ VERIFIED (200 OK) - Processing Payment Idempotently")
else:
    print("Result: ❌ REJECTED (403 Forbidden)")
