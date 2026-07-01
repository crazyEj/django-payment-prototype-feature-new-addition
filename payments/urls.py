"""
URL configuration for the payments app.

URL patterns:
    /                              — Course listing
    /pay/<course_id>/              — Initiate payment for a course
    /callback/                     — Gateway callback endpoint
    /payment/<payment_id>/result/  — Payment result page
    /receipt/<receipt_number>/     — View receipt details
    /receipt/<receipt_number>/pdf/ — Download receipt PDF
    /history/                      — Student payment history
    /api/notifications/            — Get unread notifications (JSON)
    /api/notifications/read/<pk>/  — Mark notification as read
    /api/notifications/read-all/   — Mark all notifications as read
"""

from django.urls import path

from . import views

urlpatterns = [
    path('', views.course_list, name='course_list'),
    path('pay/<int:course_id>/', views.initiate_payment, name='initiate_payment'),
    path('callback/', views.payment_callback, name='payment_callback'),
    path('api/webhooks/paymongo/', views.paymongo_webhook, name='paymongo_webhook'),
    path(
        'payment/<uuid:payment_id>/result/',
        views.payment_result,
        name='payment_result',
    ),
    path('dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('receipt/<str:receipt_number>/', views.receipt_view, name='receipt_view'),
    path(
        'receipt/<str:receipt_number>/pdf/',
        views.receipt_download,
        name='receipt_download',
    ),
    path('history/', views.payment_history, name='payment_history'),

    # Notification API endpoints (admin/staff)
    path('api/notifications/', views.get_unread_notifications, name='get_unread_notifications'),
    path('api/notifications/read/<int:pk>/', views.mark_notification_read, name='mark_notification_read'),
    path('api/notifications/read-all/', views.mark_all_notifications_read, name='mark_all_notifications_read'),

    # Student notification API endpoints
    path('api/student/notifications/', views.student_get_notifications, name='student_get_notifications'),
    path('api/student/notifications/read/<int:pk>/', views.student_mark_notification_read, name='student_mark_notification_read'),
    path('api/student/notifications/read-all/', views.student_mark_all_read, name='student_mark_all_read'),
    
    # Finance Workflow endpoints
    path('pay/finance/upload/<uuid:payment_id>/', views.finance_upload_proof, name='finance_upload_proof'),
    path('api/admin/invoices/<uuid:payment_id>/approve/', views.admin_approve_payment, name='admin_approve_payment'),
    path('api/admin/invoices/<uuid:payment_id>/reject/', views.admin_reject_payment, name='admin_reject_payment'),
]
