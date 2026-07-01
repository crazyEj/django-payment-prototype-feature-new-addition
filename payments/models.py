"""
Models for the payment verification and receipt system.

This module defines the core data models:
- Course: Represents a course offering with fees
- Student: Links a Django User to a student profile
- Payment: Tracks payment transactions through gateway lifecycle
- Receipt: Generated upon successful payment verification
"""

import random
import uuid

from django.conf import settings
from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone


class Course(models.Model):
    """Represents a course offering on the educational platform."""

    name = models.CharField(max_length=255)
    code = models.CharField(max_length=20, unique=True)
    description = models.TextField(blank=True)
    fee = models.DecimalField(max_digits=10, decimal_places=2)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.code} - {self.name}'

    class Meta:
        ordering = ['code']


class Student(models.Model):
    """Student profile linked to a Django User account."""

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='student_profile',
    )
    student_id = models.CharField(max_length=20, unique=True)
    program = models.CharField(max_length=100)

    def __str__(self):
        return f'{self.student_id} - {self.user.get_full_name()}'


class Payment(models.Model):
    """
    Tracks a payment transaction through its lifecycle.

    Status flow: PENDING → PROCESSING → VERIFIED or FAILED
    The gateway_response JSONField stores the raw response from the payment
    gateway for audit and debugging purposes.
    """

    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('PROCESSING', 'Processing'),
        ('UNDER_REVIEW', 'Under Review'),
        ('VERIFIED', 'Verified'),
        ('FAILED', 'Failed'),
        ('REJECTED', 'Rejected'),
        ('EXPIRED', 'Expired'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name='payments',
    )
    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name='payments',
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default='PHP')
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='PENDING',
    )
    gateway_name = models.CharField(max_length=50, default='paymongo')
    gateway_ref = models.CharField(max_length=255, blank=True)
    gateway_response = models.JSONField(blank=True, null=True)
    
    # Finance Workflow Fields
    invoice_number = models.CharField(max_length=20, unique=True, blank=True, null=True)
    proof_of_payment = models.FileField(upload_to='proofs/', blank=True, null=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Payment {self.id} - {self.status}'

    def save(self, *args, **kwargs):
        """Auto-generate invoice_number if not set."""
        if not self.invoice_number:
            now = timezone.now()
            date_str = now.strftime('%Y%m%d')
            random_suffix = random.randint(100000, 999999)
            self.invoice_number = f'INV-{date_str}-{random_suffix}'
        super().save(*args, **kwargs)


class Receipt(models.Model):
    """
    Receipt issued upon successful payment verification.

    The receipt_number is auto-generated in the format RCT-YYYYMMDD-XXXX
    where XXXX is a random 4-digit number.
    """

    payment = models.OneToOneField(
        Payment,
        on_delete=models.CASCADE,
        related_name='receipt',
    )
    receipt_number = models.CharField(max_length=20, unique=True)
    issued_at = models.DateTimeField(auto_now_add=True)
    pdf_file = models.FileField(upload_to='receipts/', blank=True)

    def __str__(self):
        return f'Receipt {self.receipt_number}'

    def save(self, *args, **kwargs):
        """Auto-generate receipt_number if not set."""
        if not self.receipt_number:
            now = timezone.now()
            date_str = now.strftime('%Y%m%d')
            random_suffix = random.randint(1000, 9999)
            self.receipt_number = f'RCT-{date_str}-{random_suffix}'
        super().save(*args, **kwargs)


class Notification(models.Model):
    """Notification generated for administrative tracking of payment events."""

    payment = models.ForeignKey(
        Payment,
        on_delete=models.CASCADE,
        related_name='notifications',
        null=True,
        blank=True,
    )
    title = models.CharField(max_length=255)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.title} - {"Read" if self.is_read else "Unread"}'


class StudentNotification(models.Model):
    """Notification shown to the student after a successful payment."""

    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name='student_notifications',
    )
    payment = models.ForeignKey(
        Payment,
        on_delete=models.CASCADE,
        related_name='student_notifications',
        null=True,
        blank=True,
    )
    title = models.CharField(max_length=255)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'[Student] {self.title} — {"Read" if self.is_read else "Unread"}'

