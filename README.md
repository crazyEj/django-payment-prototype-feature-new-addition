Payment Gateway Test — Django Payment & Enrollment Prototype - This is just a testing payment simulation that I've got from Kirk Sanchez that have some Email Notif.

A fully functional Django-based educational payment and enrollment prototype. Simulates a university/e-learning platform where students can browse courses, choose a payment method, and complete enrollment — with real email notifications powered by Brevo.


Features


Multiple Payment Gateways — Stripe, PayMongo, and manual Bank Transfer
Email Notifications via Brevo — Students and admins get emails on payment success, receipt upload, approval, and rejection
Role-Based Dashboards — Separate views for Students and Admin/Finance staff
PDF Receipts — Auto-generated on every verified payment
Real-Time Bell Notifications — In-app alerts for students and admins



Prerequisites


Python 3.11 or 3.12 recommended (Python 3.14 has known compatibility issues with Django 4.2)
pip



Setup & Installation

1. Clone the repository

bashgit clone <repository_url>
cd django-payment-prototype-feature-new-addition

2. Install dependencies

bashpy -m pip install -r requirements.txt
py -m pip install django-ratelimit

3. Create your .env file

Create a file named .env in the root of the project (same folder as manage.py) and fill in the values below:

env# Django
SECRET_KEY=django-insecure-changeme
DEBUG=True
SITE_URL=http://localhost:8000

# Payment Gateways — paste your actual keys here
PAYMENT_GATEWAY=stripe
PAYMONGO_SECRET_KEY=sk_test_your_paymongo_key_here
STRIPE_SECRET_KEY=sk_test_your_stripe_key_here

# Brevo Email — https://app.brevo.com -> Settings -> SMTP & API -> API Keys
BREVO_API_KEY=xkeysib-your-brevo-api-key-here
BREVO_API_BASE_URL=https://api.brevo.com/v3

# The email address Brevo sends FROM — must be verified in Brevo dashboard
# Settings -> Senders, Domains & Dedicated IPs -> Senders -> Add sender
DEFAULT_FROM_EMAIL=your.verified.email@gmail.com
DEFAULT_FROM_NAME=Payments

# Where admin/finance notification copies are sent
ADMIN_NOTIFICATION_EMAIL=your.email@gmail.com


Never commit .env to Git. It is already listed in .gitignore.




📧 Brevo sender verification required — the email in DEFAULT_FROM_EMAIL must be verified in your Brevo account before any emails will send. Go to Settings → Senders, Domains & Dedicated IPs → Senders → Add sender, and click the confirmation link Brevo emails you.




4. Run database migrations

bashpy manage.py migrate

5. Seed the database with sample data

This creates the test courses and user accounts:

bashpy manage.py seed_data


Before running this, open payments/management/commands/seed_data.py and change the student email on line 102 from the placeholder to a real email address you can receive at — otherwise payment confirmation emails will go nowhere.



6. Start the development server

bashpy manage.py runserver 8000

Open your browser and go to: http://127.0.0.1:8000/


 Test Accounts

RoleUsernamePasswordStudentstudentstudent123Admin / Financeadminadmin123


💳 Testing Payments

GatewayHow to testStripeUse test card 4242 4242 4242 4242, any future expiry, any CVCPayMongoUse PayMongo test credentials from their dashboardBank TransferUpload any image as a fake receipt, then approve via Admin dashboard


📧 Email Notifications

The following emails are sent automatically via Brevo:

TriggerWho receives itPayment verified (Stripe/PayMongo)Student (confirmation) + Admin (copy)Student uploads bank transfer receiptStudent (receipt received) + Admin (action required)Admin approves bank transferStudent (payment confirmed) + Admin (copy)Admin rejects bank transferStudent (rejection notice)


Project Structure

payments/
├── gateways/          # Stripe, PayMongo, and Bank Transfer gateway logic
├── management/        # seed_data and seed_demo_data commands
├── templates/         # HTML templates
├── emailer.py         # Brevo email transport layer
├── models.py          # Payment, Student, Course, Receipt models
├── views.py           # All request handling logic
└── receipt_generator.py  # PDF receipt generation via ReportLab


Common Issues

python-dotenv could not parse statement — Your .env file has comment lines without a # prefix. Make sure every comment line starts with #.

Failed to connect to Stripe — Your STRIPE_SECRET_KEY in .env is missing or invalid. Grab a fresh sk_test_ key from your Stripe dashboard (Developers → API keys).

No emails arriving — Check that DEFAULT_FROM_EMAIL is verified as a sender in your Brevo dashboard, and that BREVO_API_KEY is correctly set in .env. Restart the server after any .env changes.

Python version errors (e.g. super object has no attribute dicts) — You are running Python 3.14 which is not fully compatible with Django 4.2. Use Python 3.11 or 3.12 instead.



