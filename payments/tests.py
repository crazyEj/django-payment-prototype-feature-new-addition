"""
payments/tests.py
──────────────────
Automated tests for the Pay → Verify → Receipt flow.

Run with:
    python manage.py test payments
"""

import hashlib
import hmac

from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .gateways.mock import MockGateway
from .models import Course, Payment, Receipt, Student
from .receipt_generator import generate_receipt_pdf


def _make_student(username="teststudent", student_id="2024-TEST"):
    user = User.objects.create_user(
        username=username,
        password="testpass123",
        first_name="Test",
        last_name="Student",
    )
    student = Student.objects.create(user=user, student_id=student_id, program="BS IT")
    return user, student


def _make_course(code="TEST101", fee=1000.00):
    return Course.objects.create(
        code=code,
        name="Test Course",
        description="A test course.",
        fee=fee,
        unit_count=3,
    )


# ─────────────────────────────────────────────────────────────────────────────
# MODEL TESTS
# ─────────────────────────────────────────────────────────────────────────────

class PaymentModelTest(TestCase):
    """Test Payment model status transitions."""

    def setUp(self):
        _, self.student = _make_student()
        self.course = _make_course()
        self.payment = Payment.objects.create(
            student=self.student,
            course=self.course,
            amount=self.course.fee,
        )

    def test_initial_status_is_pending(self):
        self.assertEqual(self.payment.status, Payment.Status.PENDING)

    def test_mark_processing(self):
        self.payment.mark_processing()
        self.assertEqual(self.payment.status, Payment.Status.PROCESSING)

    def test_mark_verified_sets_timestamp(self):
        self.payment.mark_verified()
        self.assertEqual(self.payment.status, Payment.Status.VERIFIED)
        self.assertIsNotNone(self.payment.verified_at)

    def test_mark_failed(self):
        self.payment.mark_failed()
        self.assertEqual(self.payment.status, Payment.Status.FAILED)

    def test_is_verified_property(self):
        self.assertFalse(self.payment.is_verified)
        self.payment.mark_verified()
        self.assertTrue(self.payment.is_verified)


class ReceiptNumberTest(TestCase):
    """Test receipt number generation uniqueness and format."""

    def test_receipt_number_format(self):
        from django.utils import timezone
        number = Receipt.generate_receipt_number()
        year = timezone.now().year
        self.assertTrue(number.startswith(f"REC-{year}-"))

    def test_sequential_receipt_numbers(self):
        _, student = _make_student()
        course = _make_course()
        # Create two payments and their receipts.
        for i in range(2):
            p = Payment.objects.create(student=student, course=course, amount=course.fee)
            p.mark_verified()
            rn = Receipt.generate_receipt_number()
            Receipt.objects.create(payment=p, receipt_number=rn, snapshot={})

        receipts = Receipt.objects.order_by("receipt_number")
        self.assertEqual(receipts.count(), 2)
        # Second receipt number seq must be greater than first.
        n1 = int(receipts[0].receipt_number.split("-")[-1])
        n2 = int(receipts[1].receipt_number.split("-")[-1])
        self.assertGreater(n2, n1)


# ─────────────────────────────────────────────────────────────────────────────
# GATEWAY TESTS
# ─────────────────────────────────────────────────────────────────────────────

class MockGatewayTest(TestCase):
    """Test MockGateway initiate, verify, and status methods."""

    def setUp(self):
        _, self.student = _make_student("gwtest", "2024-GW01")
        self.course = _make_course("GW101")
        self.payment = Payment.objects.create(
            student=self.student,
            course=self.course,
            amount=self.course.fee,
        )
        self.gateway = MockGateway()

    def test_initiate_sets_gateway_ref(self):
        result = self.gateway.initiate_payment(self.payment)
        self.payment.refresh_from_db()
        self.assertTrue(self.payment.gateway_ref.startswith("MOCK-"))
        self.assertIn("redirect_url", result)

    def test_initiate_transitions_to_processing(self):
        self.gateway.initiate_payment(self.payment)
        self.payment.refresh_from_db()
        self.assertEqual(self.payment.status, Payment.Status.PROCESSING)

    def test_verify_callback_success(self):
        self.gateway.initiate_payment(self.payment)
        self.payment.refresh_from_db()
        ref = self.payment.gateway_ref
        sig = MockGateway.build_signature(ref, "success")
        result = self.gateway.verify_callback(
            {"gateway_ref": ref, "status": "success", "signature": sig},
            self.payment,
        )
        self.assertTrue(result)

    def test_verify_callback_failure_declined(self):
        self.gateway.initiate_payment(self.payment)
        self.payment.refresh_from_db()
        ref = self.payment.gateway_ref
        sig = MockGateway.build_signature(ref, "failed")
        result = self.gateway.verify_callback(
            {"gateway_ref": ref, "status": "failed", "signature": sig},
            self.payment,
        )
        self.assertFalse(result)

    def test_verify_callback_fails_on_bad_signature(self):
        self.gateway.initiate_payment(self.payment)
        self.payment.refresh_from_db()
        ref = self.payment.gateway_ref
        result = self.gateway.verify_callback(
            {"gateway_ref": ref, "status": "success", "signature": "bad-signature"},
            self.payment,
        )
        self.assertFalse(result)

    def test_verify_callback_fails_on_wrong_ref(self):
        self.gateway.initiate_payment(self.payment)
        self.payment.refresh_from_db()
        sig = MockGateway.build_signature("WRONG-REF", "success")
        result = self.gateway.verify_callback(
            {"gateway_ref": "WRONG-REF", "status": "success", "signature": sig},
            self.payment,
        )
        self.assertFalse(result)

    def test_get_payment_status(self):
        self.gateway.initiate_payment(self.payment)
        self.payment.refresh_from_db()
        status = self.gateway.get_payment_status(self.payment.gateway_ref)
        self.assertEqual(status, Payment.Status.PROCESSING)


# ─────────────────────────────────────────────────────────────────────────────
# RECEIPT GENERATION TESTS
# ─────────────────────────────────────────────────────────────────────────────

class ReceiptGenerationTest(TestCase):
    """Test PDF receipt generation."""

    def setUp(self):
        _, self.student = _make_student("rectest", "2024-RC01")
        self.course = _make_course("RC101")
        self.payment = Payment.objects.create(
            student=self.student,
            course=self.course,
            amount=self.course.fee,
        )
        self.payment.mark_verified()

    def test_generate_receipt_creates_db_record(self):
        receipt = generate_receipt_pdf(self.payment)
        self.assertIsNotNone(receipt.pk)
        self.assertTrue(receipt.receipt_number.startswith("REC-"))

    def test_generate_receipt_creates_pdf_file(self):
        receipt = generate_receipt_pdf(self.payment)
        import os
        self.assertTrue(receipt.pdf_file)
        # File should actually exist on disk
        self.assertTrue(os.path.exists(receipt.pdf_file.path))

    def test_generate_receipt_snapshot_contains_required_fields(self):
        receipt = generate_receipt_pdf(self.payment)
        for key in ("student_name", "student_id", "course_code", "amount", "gateway_ref"):
            self.assertIn(key, receipt.snapshot)

    def test_cannot_generate_receipt_for_unverified_payment(self):
        unverified = Payment.objects.create(
            student=self.student,
            course=self.course,
            amount=self.course.fee,
        )
        with self.assertRaises(ValueError):
            generate_receipt_pdf(unverified)


# ─────────────────────────────────────────────────────────────────────────────
# VIEW / INTEGRATION TESTS
# ─────────────────────────────────────────────────────────────────────────────

@override_settings(ACTIVE_PAYMENT_GATEWAY="mock")
class PaymentFlowIntegrationTest(TestCase):
    """End-to-end test of the full Pay → Verify → Receipt flow."""

    def setUp(self):
        self.client = Client()
        self.user, self.student = _make_student("flowtest", "2024-FL01")
        self.course = _make_course("FL101")
        self.client.login(username="flowtest", password="testpass123")

    def test_course_list_view(self):
        response = self.client.get(reverse("payments:course_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.course.name)

    def test_initiate_payment_get(self):
        url = reverse("payments:initiate_payment", args=[self.course.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

    def test_initiate_payment_post_creates_payment_and_redirects(self):
        url = reverse("payments:initiate_payment", args=[self.course.pk])
        response = self.client.post(url, {"confirm": "on"})
        # Should redirect to mock gateway
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Payment.objects.filter(student=self.student).count(), 1)

    def test_full_approve_flow(self):
        """POST to initiate → mock gateway → callback approve → receipt generated."""
        # Step 1: Initiate
        self.client.post(
            reverse("payments:initiate_payment", args=[self.course.pk]),
            {"confirm": "on"},
        )
        payment = Payment.objects.get(student=self.student)
        self.assertEqual(payment.status, Payment.Status.PROCESSING)

        # Step 2: Simulate approve callback
        ref = payment.gateway_ref
        sig = MockGateway.build_signature(ref, "success")
        response = self.client.post(
            reverse("payments:payment_callback"),
            {"gateway_ref": ref, "status": "success", "signature": sig},
        )

        # Step 3: Should redirect to result page
        self.assertEqual(response.status_code, 302)
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.VERIFIED)

        # Step 4: Receipt should exist
        self.assertTrue(hasattr(payment, "receipt"))

    def test_full_decline_flow(self):
        """POST to initiate → callback decline → payment FAILED."""
        self.client.post(
            reverse("payments:initiate_payment", args=[self.course.pk]),
            {"confirm": "on"},
        )
        payment = Payment.objects.get(student=self.student)
        ref = payment.gateway_ref
        sig = MockGateway.build_signature(ref, "failed")
        self.client.post(
            reverse("payments:payment_callback"),
            {"gateway_ref": ref, "status": "failed", "signature": sig},
        )
        payment.refresh_from_db()
        self.assertEqual(payment.status, Payment.Status.FAILED)
        self.assertFalse(hasattr(payment, "receipt"))

    def test_payment_history_view(self):
        response = self.client.get(reverse("payments:payment_history"))
        self.assertEqual(response.status_code, 200)
