"""
Brevo (formerly Sendinblue) email transport layer.

Sends transactional emails (payment confirmations, admin alerts) via the
Brevo Transactional Email API (https://api.brevo.com/v3/smtp/email).
Credentials are read from Django settings, which in turn read from
environment variables / .env — never hardcoded here.

Usage:
    from payments.emailer import send_payment_success_email
    send_payment_success_email(payment)
"""

import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


class BrevoConfigError(Exception):
    """Raised when Brevo settings are missing or incomplete."""


def _brevo_request(to, subject, text, html=None, from_email=None, from_name=None):
    """
    Low-level call to the Brevo 'smtp/email' API endpoint.

    Returns True if Brevo accepted the message, False otherwise.
    Never raises on delivery failure — logs and returns False instead,
    so a flaky email provider can never break the payment flow itself.
    """
    api_key = settings.BREVO_API_KEY
    base_url = settings.BREVO_API_BASE_URL

    if not api_key:
        logger.error(
            'Brevo is not configured (missing BREVO_API_KEY). '
            'Skipping email to %s: "%s".', to, subject,
        )
        return False

    to_list = to if isinstance(to, list) else [to]

    payload = {
        'sender': {
            'email': from_email or settings.DEFAULT_FROM_EMAIL,
            'name': from_name or settings.DEFAULT_FROM_NAME,
        },
        'to': [{'email': addr} for addr in to_list],
        'subject': subject,
        'textContent': text,
    }
    if html:
        payload['htmlContent'] = html

    try:
        response = requests.post(
            f'{base_url}/smtp/email',
            headers={
                'api-key': api_key,
                'Content-Type': 'application/json',
                'Accept': 'application/json',
            },
            json=payload,
            timeout=10,
        )
        response.raise_for_status()
        logger.info('Brevo email sent to %s: "%s"', to, subject)
        return True
    except requests.RequestException as exc:
        # Surface Brevo's actual error body when available — this is the
        # fastest way to debug things like unverified senders or invalid
        # API keys.
        detail = ''
        if exc.response is not None:
            detail = exc.response.text
        logger.error(
            'Brevo email failed to %s: "%s" — %s %s',
            to, subject, str(exc), detail,
        )
        return False


def send_payment_success_email(payment):
    """
    Send a payment confirmation email to the student, and a copy of the
    notification to the admin inbox. Designed to be called right after a
    payment's status is set to VERIFIED.

    Safe to call even if email isn't configured: failures are logged, not
    raised, so they never break the calling view's response.
    """
    student = payment.student
    student_email = student.user.email
    student_name = student.user.get_full_name() or student.user.username

    subject = f'Payment Confirmed — {payment.course.code}'
    student_text = (
        f'Hi {student_name},\n\n'
        f'We\'ve confirmed your payment of {payment.currency} '
        f'{payment.amount:,.2f} for {payment.course.code} — '
        f'{payment.course.name}.\n\n'
        f'Invoice #: {payment.invoice_number}\n'
        f'Payment ID: {payment.id}\n\n'
        f'Your receipt is available in your student portal under '
        f'Payment History.\n\n'
        f'Thank you!'
    )
    student_html = (
        f'<p>Hi {student_name},</p>'
        f'<p>We\'ve confirmed your payment of <strong>{payment.currency} '
        f'{payment.amount:,.2f}</strong> for <strong>{payment.course.code} '
        f'— {payment.course.name}</strong>.</p>'
        f'<p>Invoice #: {payment.invoice_number}<br>'
        f'Payment ID: {payment.id}</p>'
        f'<p>Your receipt is available in your student portal under '
        f'Payment History.</p>'
        f'<p>Thank you!</p>'
    )

    sent_to_student = False
    if student_email:
        sent_to_student = _brevo_request(
            to=student_email,
            subject=subject,
            text=student_text,
            html=student_html,
        )
    else:
        logger.warning(
            'Student %s has no email on file; skipping confirmation email '
            'for payment %s.', student.student_id, payment.id,
        )

    admin_email = settings.ADMIN_NOTIFICATION_EMAIL
    sent_to_admin = False
    if admin_email:
        admin_subject = f'[Admin Copy] Payment received — {payment.course.code}'
        admin_text = (
            f'Student {student_name} ({student.student_id}) paid '
            f'{payment.currency} {payment.amount:,.2f} for '
            f'{payment.course.code} — {payment.course.name}.\n\n'
            f'Invoice #: {payment.invoice_number}\n'
            f'Payment ID: {payment.id}\n'
            f'Gateway: {payment.gateway_name}\n'
            f'Student email: {student_email or "N/A"}'
        )
        sent_to_admin = _brevo_request(
            to=admin_email,
            subject=admin_subject,
            text=admin_text,
        )
    else:
        logger.warning(
            'ADMIN_NOTIFICATION_EMAIL is not set; skipping admin copy for '
            'payment %s.', payment.id,
        )

    return sent_to_student, sent_to_admin
