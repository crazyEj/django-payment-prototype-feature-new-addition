"""
Views for the payment verification and receipt system.

Implements the full payment lifecycle:
    1. course_list        — Browse available courses
    2. initiate_payment   — Confirm and start payment via gateway
    3. payment_callback   — Handle gateway callback, verify payment
    5. payment_result     — Show payment outcome
    6. receipt_view       — View receipt details
    7. receipt_download   — Download receipt PDF
    8. payment_history    — View all past payments
"""

import hashlib
import hmac
import json
import logging
import os

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db import transaction
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django_ratelimit.decorators import ratelimit
from django.urls import reverse
from django.utils import timezone

from .emailer import send_payment_success_email, send_payment_rejected_email, send_receipt_uploaded_email
from .forms import PaymentInitiateForm
from .gateways import get_gateway
from .models import Course, Notification, Payment, Receipt, Student, StudentNotification
from .receipt_generator import generate_receipt_pdf

logger = logging.getLogger(__name__)


@login_required
def course_list(request):
    """Display all active courses available for enrollment."""
    courses = Course.objects.filter(is_active=True)
    return render(request, 'payments/course_list.html', {'courses': courses})


@login_required
@ratelimit(key='ip', rate='5/m', block=True)
def initiate_payment(request, course_id):
    """
    Initiate a payment for a specific course.

    GET: Show payment confirmation form.
    POST: Create a Payment record, initiate with the configured gateway,
          and redirect the user to the gateway's payment page.
    """
    course = get_object_or_404(Course, pk=course_id, is_active=True)

    # Ensure the user has a student profile
    try:
        student = request.user.student_profile
    except Student.DoesNotExist:
        messages.error(
            request,
            'You do not have a student profile. '
            'Please contact the registrar.',
        )
        return redirect('course_list')

    if request.method == 'POST':
        form = PaymentInitiateForm(request.POST)
        if form.is_valid():
            selected_gateway = form.cleaned_data['gateway']

            # Create payment record
            payment = Payment.objects.create(
                student=student,
                course=course,
                amount=course.fee,
                currency='PHP',
                status='PENDING',
            )
            logger.info(
                'Payment %s created for student %s, course %s',
                payment.id,
                student.student_id,
                course.code,
            )

            # Initiate with the payment gateway
            gateway = get_gateway(selected_gateway)
            callback_url = request.build_absolute_uri(
                reverse('payment_callback')
            )
            result = gateway.initiate_payment(payment, callback_url)

            # Update payment with gateway details
            payment.gateway_name = gateway.get_name()
            payment.gateway_ref = result['gateway_ref']
            payment.status = 'PROCESSING'
            payment.save()

            logger.info(
                'Payment %s initiated via %s, ref: %s',
                payment.id,
                gateway.get_name(),
                result['gateway_ref'],
            )

            # Redirect to the gateway's payment page
            return redirect(result['redirect_url'])
    else:
        form = PaymentInitiateForm()

    return render(
        request,
        'payments/payment_initiate.html',
        {
            'course': course,
            'form': form,
        },
    )


@login_required
def payment_callback(request):
    """
    Handle the callback from the payment gateway.

    Processes GET callbacks (used by real gateways):
    - Retrieves the payment by ID
    - Verifies the callback data using the gateway's verify_callback()
    - Updates payment status and creates receipt if verified
    - Redirects to the payment result page
    """
    payment_id = request.GET.get('payment_id') or request.GET.get('pid')
    if not payment_id:
        messages.error(request, 'Missing payment reference.')
        return redirect('course_list')

    # We use select_for_update to lock the row and prevent race conditions
    with transaction.atomic():
        payment = get_object_or_404(Payment.objects.select_for_update(), id=payment_id, student__user=request.user)

        # Don't re-process already verified payments
        if payment.status == 'VERIFIED':
            messages.info(request, 'This payment has already been verified.')
            return redirect('payment_result', payment_id=payment.id)

        # Get the exact gateway this payment was initiated with
        gateway = get_gateway(payment.gateway_name)

    # Verify the callback data securely using the gateway's implementation
    callback_data = request.GET.dict()
    result = gateway.verify_callback(callback_data, payment)

    if result['verified']:
        # Payment verified successfully
        payment.status = 'VERIFIED'
        payment.verified_at = timezone.now()
        payment.gateway_response = result['raw_response']
        payment.save()

        logger.info('Payment %s verified successfully.', payment.id)

        # Create notification for admin
        student_name = payment.student.user.get_full_name() or payment.student.user.username
        Notification.objects.create(
            payment=payment,
            title="Payment Successful",
            message=f"Student {student_name} ({payment.student.student_id}) successfully paid {payment.currency} {payment.amount} for {payment.course.code}.",
        )

        # Create notification for the student
        StudentNotification.objects.create(
            student=payment.student,
            payment=payment,
            title="Payment Successful! 🎉",
            message=(
                f"Your payment of ₱{payment.amount:,.2f} for "
                f"{payment.course.code} — {payment.course.name} has been verified. "
                f"Your receipt is ready to download."
            ),
        )

        # Create receipt and generate PDF
        receipt = Receipt.objects.create(payment=payment)
        try:
            generate_receipt_pdf(receipt)
            logger.info(
                'Receipt %s generated for payment %s.',
                receipt.receipt_number,
                payment.id,
            )
        except Exception as e:
            logger.error(
                'Failed to generate receipt PDF for payment %s: %s',
                payment.id,
                str(e),
            )

        # Send Mailgun confirmation email to the student + admin copy.
        # Failures here are logged internally and never raise, so a
        # flaky email provider can't break the payment confirmation flow.
        send_payment_success_email(payment)

        messages.success(
            request,
            f'Payment verified! Receipt {receipt.receipt_number} has been generated.',
        )
    else:
        # Payment failed
        payment.status = result['status']
        payment.gateway_response = result['raw_response']
        payment.save()

        logger.warning(
            'Payment %s failed: %s', payment.id, result['message']
        )
        messages.error(request, result['message'])

    return redirect('payment_result', payment_id=payment.id)


@login_required
def payment_result(request, payment_id):
    """Display the result of a payment attempt."""
    payment = get_object_or_404(Payment, pk=payment_id)

    # Check if receipt exists
    receipt = None
    try:
        receipt = payment.receipt
    except Receipt.DoesNotExist:
        pass

    return render(
        request,
        'payments/payment_result.html',
        {
            'payment': payment,
            'receipt': receipt,
        },
    )


@login_required
def receipt_view(request, receipt_number):
    """Display receipt details."""
    receipt = get_object_or_404(Receipt, receipt_number=receipt_number)
    return render(
        request,
        'payments/receipt_view.html',
        {'receipt': receipt},
    )


@login_required
def receipt_download(request, receipt_number):
    """
    Download receipt as PDF.

    If the PDF file already exists on disk, serve it directly.
    Otherwise, generate it on the fly and return it.
    """
    receipt = get_object_or_404(Receipt, receipt_number=receipt_number)

    if receipt.pdf_file and receipt.pdf_file.storage.exists(receipt.pdf_file.name):
        # Serve existing PDF
        response = FileResponse(
            receipt.pdf_file.open('rb'),
            content_type='application/pdf',
        )
        response[
            'Content-Disposition'
        ] = f'attachment; filename="receipt_{receipt.receipt_number}.pdf"'
        return response
    else:
        # Generate on the fly
        try:
            pdf_content = generate_receipt_pdf(receipt)
            response = HttpResponse(
                pdf_content, content_type='application/pdf'
            )
            response[
                'Content-Disposition'
            ] = f'attachment; filename="receipt_{receipt.receipt_number}.pdf"'
            return response
        except Exception as e:
            logger.error(
                'Failed to generate receipt PDF for %s: %s',
                receipt.receipt_number,
                str(e),
            )
            raise Http404('Unable to generate receipt PDF.')


@login_required
def payment_history(request):
    """Display all payments for the current student."""
    try:
        student = request.user.student_profile
    except Student.DoesNotExist:
        messages.error(
            request,
            'You do not have a student profile. '
            'Please contact the registrar.',
        )
        return redirect('course_list')

    payments = (
        Payment.objects.filter(student=student)
        .select_related('course')
        .prefetch_related('receipt')
    )

    return render(
        request,
        'payments/payment_history.html',
        {
            'payments': payments,
            'student': student,
        },
    )


@user_passes_test(lambda u: u.is_staff)
def admin_dashboard(request):
    """
    Dashboard for admins/staff to view all student transactions.
    """
    payments = Payment.objects.select_related('student__user', 'course').order_by('-created_at')
    return render(request, 'payments/admin_dashboard.html', {'payments': payments})


@user_passes_test(lambda u: u.is_staff)
def get_unread_notifications(request):
    """Return list of unread notifications for staff members in JSON."""
    notifications = Notification.objects.filter(is_read=False).order_by('-created_at')[:10]
    data = [
        {
            'id': n.id,
            'title': n.title,
            'message': n.message,
            'created_at': n.created_at.strftime('%b %d, %H:%M'),
            'payment_id': str(n.payment.id) if n.payment else None,
        }
        for n in notifications
    ]
    total_unread = Notification.objects.filter(is_read=False).count()
    return JsonResponse({'unread_count': total_unread, 'notifications': data})


@user_passes_test(lambda u: u.is_staff)
def mark_notification_read(request, pk):
    """Mark a specific notification as read."""
    if request.method == 'POST':
        notification = get_object_or_404(Notification, pk=pk)
        notification.is_read = True
        notification.save()
        return JsonResponse({'status': 'success'})
    return JsonResponse({'status': 'invalid method'}, status=400)


@user_passes_test(lambda u: u.is_staff)
def mark_all_notifications_read(request):
    """Mark all notifications as read."""
    if request.method == 'POST':
        Notification.objects.filter(is_read=False).update(is_read=True)
        return JsonResponse({'status': 'success'})
    return JsonResponse({'status': 'invalid method'}, status=400)


@login_required
def finance_upload_proof(request, payment_id):
    """
    View for students to upload proof of payment for a manual bank transfer.
    """
    payment = get_object_or_404(Payment, id=payment_id, student__user=request.user)
    
    if request.method == 'POST':
        # Accept uploaded file
        if 'proof' in request.FILES:
            payment.proof_of_payment = request.FILES['proof']
            payment.status = 'UNDER_REVIEW'
            payment.save()
            
            # Notify finance team
            student_name = payment.student.user.get_full_name() or payment.student.user.username
            Notification.objects.create(
                payment=payment,
                title="Proof of Payment Uploaded",
                message=f"{student_name} has uploaded proof of payment for Invoice #{payment.invoice_number}."
            )
            
            messages.success(request, 'Proof of payment uploaded successfully. Please wait for verification.')

            # Email student (confirmation) + admin (action required alert)
            send_receipt_uploaded_email(payment)

            return redirect('payment_result', payment_id=payment.id)
        else:
            messages.error(request, 'Please select a file to upload.')
            
    return render(request, 'payments/finance_upload.html', {'payment': payment})


@user_passes_test(lambda u: u.is_staff)
def admin_approve_payment(request, payment_id):
    """Admin endpoint to approve a finance payment."""
    if request.method in ['POST', 'PATCH']:
        payment = get_object_or_404(Payment, id=payment_id)
        if payment.status != 'UNDER_REVIEW':
            return JsonResponse({'error': 'Payment is not under review.'}, status=400)
            
        payment.status = 'VERIFIED'
        payment.verified_at = timezone.now()
        payment.save()
        
        # Create receipt
        receipt = Receipt.objects.create(payment=payment)
        try:
            generate_receipt_pdf(receipt)
        except Exception as e:
            logger.error("Failed to generate PDF for approved manual payment: %s", str(e))

        # Send Mailgun confirmation email to the student + admin copy.
        send_payment_success_email(payment)

        # Notify the student
        StudentNotification.objects.create(
            student=payment.student,
            payment=payment,
            title="Payment Approved! 🎉",
            message=(
                f"Your manual bank transfer of ₱{payment.amount:,.2f} for "
                f"{payment.course.code} has been verified by the finance team. "
                f"Your receipt is ready to download."
            ),
        )
            
        return JsonResponse({'status': 'success', 'message': 'Payment approved and course unlocked.'})
    return JsonResponse({'status': 'invalid method'}, status=405)


@user_passes_test(lambda u: u.is_staff)
def admin_reject_payment(request, payment_id):
    """Admin endpoint to reject a finance payment."""
    if request.method in ['POST', 'PATCH']:
        payment = get_object_or_404(Payment, id=payment_id)
        if payment.status != 'UNDER_REVIEW':
            return JsonResponse({'error': 'Payment is not under review.'}, status=400)
            
        payment.status = 'REJECTED'
        payment.save()
        
        # Notify the student
        StudentNotification.objects.create(
            student=payment.student,
            payment=payment,
            title="Payment Rejected ❌",
            message=(
                f"Your manual bank transfer of ₱{payment.amount:,.2f} for "
                f"{payment.course.code} was rejected. Please check your uploaded "
                f"proof of payment or contact support."
            ),
        )

        # Send rejection email to student
        send_payment_rejected_email(payment)

        return JsonResponse({'status': 'success', 'message': 'Payment rejected.'})
    return JsonResponse({'status': 'invalid method'}, status=405)


# ─── Student Notification API ────────────────────────────────────────────────

@login_required
def student_get_notifications(request):
    """Return unread student notifications as JSON."""
    try:
        student = request.user.student_profile
    except Student.DoesNotExist:
        return JsonResponse({'unread_count': 0, 'notifications': []})

    notifications = StudentNotification.objects.filter(
        student=student, is_read=False
    ).order_by('-created_at')[:10]

    data = [
        {
            'id': n.id,
            'title': n.title,
            'message': n.message,
            'created_at': n.created_at.strftime('%b %d, %H:%M'),
            'payment_id': str(n.payment.id) if n.payment else None,
        }
        for n in notifications
    ]
    total_unread = StudentNotification.objects.filter(
        student=student, is_read=False
    ).count()
    return JsonResponse({'unread_count': total_unread, 'notifications': data})


@login_required
def student_mark_notification_read(request, pk):
    """Mark a specific student notification as read."""
    if request.method == 'POST':
        try:
            notification = StudentNotification.objects.get(
                pk=pk, student=request.user.student_profile
            )
            notification.is_read = True
            notification.save()
            return JsonResponse({'status': 'success'})
        except (StudentNotification.DoesNotExist, Student.DoesNotExist):
            return JsonResponse({'status': 'not found'}, status=404)
    return JsonResponse({'status': 'invalid method'}, status=400)


@login_required
def student_mark_all_read(request):
    """Mark all student notifications as read."""
    if request.method == 'POST':
        try:
            student = request.user.student_profile
            StudentNotification.objects.filter(student=student, is_read=False).update(is_read=True)
            return JsonResponse({'status': 'success'})
        except Student.DoesNotExist:
            return JsonResponse({'status': 'no profile'}, status=400)
    return JsonResponse({'status': 'invalid method'}, status=400)


# ─── Webhook Endpoints ───────────────────────────────────────────────────────

@csrf_exempt
@require_POST
@ratelimit(key='ip', rate='30/m', block=True)
def paymongo_webhook(request):
    """
    Cryptographically secure webhook endpoint for PayMongo.
    """
    payload = request.body
    signature_header = request.headers.get('Paymongo-Signature', '')
    webhook_secret = os.environ.get('PAYMONGO_WEBHOOK_SECRET', '')

    if not webhook_secret:
        logger.error("PAYMONGO_WEBHOOK_SECRET is not set in environment.")
        return HttpResponse(status=500)

    # Verify signature
    # Paymongo-Signature format: t=<timestamp>,te=<test_signature>,li=<live_signature>
    # We will simply verify the signature part.
    try:
        parts = dict(item.split('=') for item in signature_header.split(','))
        timestamp = parts.get('t', '')
        # Determine if test or live based on presence in parts
        received_signature = parts.get('te') or parts.get('li', '')
        
        signed_payload = f"{timestamp}.{payload.decode('utf-8')}"
        expected_signature = hmac.new(
            webhook_secret.encode('utf-8'),
            signed_payload.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(expected_signature, received_signature):
            logger.warning("Invalid webhook signature received.")
            return HttpResponse(status=403)
            
    except Exception as e:
        logger.warning(f"Failed to parse webhook signature: {e}")
        return HttpResponse(status=400)

    try:
        event = json.loads(payload)
        event_type = event.get('data', {}).get('attributes', {}).get('type')
        
        if event_type == 'payment.paid':
            # PayMongo groups by payment intent
            gateway_ref = event['data']['attributes']['data']['attributes']['payment_intent_id']
            
            with transaction.atomic():
                try:
                    payment = Payment.objects.select_for_update().get(gateway_ref=gateway_ref)
                except Payment.DoesNotExist:
                    return HttpResponse(status=200) # Ignore if payment intent unknown
                    
                if payment.status != 'VERIFIED':
                    payment.status = 'VERIFIED'
                    payment.verified_at = timezone.now()
                    payment.gateway_response = event
                    payment.save()
                    
                    # Create notifications and receipt
                    receipt = Receipt.objects.create(payment=payment)
                    generate_receipt_pdf(receipt)
                    
                    StudentNotification.objects.create(
                        student=payment.student,
                        payment=payment,
                        title="Payment Successful! 🎉",
                        message=f"Your payment of ₱{payment.amount:,.2f} for {payment.course.code} has been verified.",
                    )
                    
        return HttpResponse(status=200)
    except Exception as e:
        logger.error(f"Webhook processing error: {e}")
        return HttpResponse(status=500)