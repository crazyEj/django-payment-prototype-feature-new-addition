"""Forms for the payments app."""

from django import forms


class PaymentInitiateForm(forms.Form):
    """Form to confirm payment initiation."""

    GATEWAY_CHOICES = [
        ('stripe', 'Credit/Debit Card (Stripe)'),
        ('paymongo', 'GCash / Maya (PayMongo)'),
        ('finance', 'Bank Transfer (Finance)'),
    ]

    gateway = forms.ChoiceField(
        choices=GATEWAY_CHOICES,
        widget=forms.RadioSelect(attrs={'class': 'form-check-input'}),
        label='Payment Method',
        initial='stripe'
    )

    confirm = forms.BooleanField(
        required=True,
        label='I confirm that I want to proceed with this payment',
        widget=forms.CheckboxInput(
            attrs={'class': 'form-check-input', 'id': 'confirmPayment'}
        ),
    )
