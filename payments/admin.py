"""Admin configuration for payment models."""

from django.contrib import admin
from .models import Course, Notification, Student, Payment, Receipt


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    """Admin interface for Course model."""

    list_display = ['code', 'name', 'fee', 'is_active']
    list_filter = ['is_active']
    search_fields = ['name', 'code']


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    """Admin interface for Student model."""

    list_display = ['student_id', 'user', 'program']
    search_fields = ['student_id', 'user__username']


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    """Admin interface for Payment model."""

    list_display = [
        'id', 'student', 'course', 'amount', 'currency',
        'status', 'gateway_name', 'created_at',
    ]
    list_filter = ['status', 'gateway_name']
    search_fields = ['id', 'student__student_id']
    readonly_fields = ['id', 'created_at', 'updated_at', 'verified_at']


@admin.register(Receipt)
class ReceiptAdmin(admin.ModelAdmin):
    """Admin interface for Receipt model."""

    list_display = ['receipt_number', 'payment', 'issued_at']
    search_fields = ['receipt_number']
    readonly_fields = ['receipt_number', 'issued_at']


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    """Admin interface for Notification model."""

    list_display = ['title', 'message', 'is_read', 'created_at']
    list_filter = ['is_read']
    search_fields = ['title', 'message']
    readonly_fields = ['created_at']
    actions = ['mark_as_read']

    @admin.action(description='Mark selected notifications as read')
    def mark_as_read(self, request, queryset):
        queryset.update(is_read=True)
