"""
Management command: seed_demo_data
────────────────────────────────────
Creates sample courses and a demo student account so you can immediately
walk through the full payment flow without any manual setup.

Usage:
    python manage.py seed_demo_data

Creates:
    - 6 sample courses with realistic names and fees
    - 1 demo student account:  username=demo / password=demo1234
    - Superuser account:       username=admin / password=admin1234  (for /admin/)
"""

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from payments.models import Course, Student


COURSES = [
    {
        "code": "CS101",
        "name": "Introduction to Computer Science",
        "description": "Fundamental concepts of programming, algorithms, and problem-solving using Python.",
        "fee": 4500.00,
        "unit_count": 3,
    },
    {
        "code": "MATH201",
        "name": "Calculus and Analytic Geometry",
        "description": "Limits, derivatives, integrals, and their applications in science and engineering.",
        "fee": 3800.00,
        "unit_count": 3,
    },
    {
        "code": "ENG110",
        "name": "Communication Skills in English",
        "description": "Develops academic writing, oral communication, and critical reading skills.",
        "fee": 2900.00,
        "unit_count": 3,
    },
    {
        "code": "IT305",
        "name": "Web Development Fundamentals",
        "description": "HTML, CSS, JavaScript, and introductory back-end development with Django.",
        "fee": 5200.00,
        "unit_count": 3,
    },
    {
        "code": "BUS201",
        "name": "Principles of Management",
        "description": "Theories and practices of organizational management, leadership, and strategy.",
        "fee": 3200.00,
        "unit_count": 3,
    },
    {
        "code": "DATA401",
        "name": "Data Science and Machine Learning",
        "description": "Statistical modelling, pandas, scikit-learn, and real-world data projects.",
        "fee": 6500.00,
        "unit_count": 3,
    },
]


class Command(BaseCommand):
    help = "Seed the database with demo courses and a student account."

    def handle(self, *args, **options):
        self.stdout.write(self.style.MIGRATE_HEADING("Seeding demo data…"))

        # ── Courses ──────────────────────────────────────────────────────────
        created_courses = 0
        for data in COURSES:
            _, created = Course.objects.get_or_create(
                code=data["code"],
                defaults=data,
            )
            if created:
                created_courses += 1
                self.stdout.write(f"  [OK] Course: [{data['code']}] {data['name']}")

        self.stdout.write(self.style.SUCCESS(f"  {created_courses} courses created (skipped existing)."))

        # ── Demo student ─────────────────────────────────────────────────────
        if not User.objects.filter(username="demo").exists():
            demo_user = User.objects.create_user(
                username="demo",
                password="demo1234",
                first_name="Maria",
                last_name="Santos",
                email="maria.santos@pou.edu.ph",
            )
            Student.objects.create(
                user=demo_user,
                student_id="2024-00001",
                program="Bachelor of Science in Information Technology",
                contact_number="09171234567",
            )
            self.stdout.write(self.style.SUCCESS("  [OK] Demo student: username=demo / password=demo1234"))
        else:
            self.stdout.write("  [SKIP] Demo student already exists -- skipped.")

        # ── Superuser ─────────────────────────────────────────────────────────
        if not User.objects.filter(username="admin").exists():
            User.objects.create_superuser(
                username="admin",
                password="admin1234",
                email="admin@pou.edu.ph",
            )
            self.stdout.write(self.style.SUCCESS("  [OK] Superuser: username=admin / password=admin1234"))
        else:
            self.stdout.write("  [SKIP] Superuser already exists -- skipped.")

        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("  Demo data seeded successfully!"))
        self.stdout.write("")
        self.stdout.write("  Run:  python manage.py runserver")
        self.stdout.write("  Student login:  demo / demo1234")
        self.stdout.write("  Admin panel:    http://127.0.0.1:8000/admin/  (admin / admin1234)")
