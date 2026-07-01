"""
Management command to seed the database with sample data.

Creates sample courses, a test student user, and an admin superuser
for development and testing purposes.

Usage:
    python manage.py seed_data
"""

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from payments.models import Course, Student


class Command(BaseCommand):
    """Seed the database with sample courses, a test student, and an admin user."""

    help = 'Seeds the database with sample courses and test users.'

    def handle(self, *args, **options):
        """Execute the seed data command."""
        self.stdout.write(self.style.MIGRATE_HEADING('Seeding database...'))
        self.stdout.write('')

        # Create sample courses
        courses_data = [
            {
                'code': 'CS101',
                'name': 'Introduction to Programming',
                'description': (
                    'Learn the fundamentals of programming using Python. '
                    'Covers variables, control structures, functions, '
                    'and basic data structures.'
                ),
                'fee': 5000.00,
            },
            {
                'code': 'MATH201',
                'name': 'Calculus II',
                'description': (
                    'Advanced calculus covering integration techniques, '
                    'series, and multivariable calculus.'
                ),
                'fee': 4500.00,
            },
            {
                'code': 'ENG102',
                'name': 'Technical Writing',
                'description': (
                    'Develop skills in writing technical documents, '
                    'reports, and professional communication.'
                ),
                'fee': 3500.00,
            },
            {
                'code': 'CS202',
                'name': 'Data Structures and Algorithms',
                'description': (
                    'Study fundamental data structures (trees, graphs, '
                    'hash tables) and algorithm design paradigms.'
                ),
                'fee': 5500.00,
            },
            {
                'code': 'PHY101',
                'name': 'Physics for Engineers',
                'description': (
                    'Introductory physics covering mechanics, '
                    'thermodynamics, waves, and electromagnetism.'
                ),
                'fee': 4000.00,
            },
        ]

        created_courses = 0
        for course_data in courses_data:
            course, created = Course.objects.get_or_create(
                code=course_data['code'],
                defaults=course_data,
            )
            if created:
                created_courses += 1
                self.stdout.write(
                    f'  Created course: {course.code} - {course.name} '
                    f'(PHP {course.fee:,.2f})'
                )
            else:
                self.stdout.write(
                    f'  Course already exists: {course.code} - {course.name}'
                )

        self.stdout.write('')

        # Create test student user
        student_user, user_created = User.objects.get_or_create(
            username='student',
            defaults={
                'first_name': 'Juan',
                'last_name': 'Dela Cruz',
                'email': 'erickjamessibayan2004@gmail.com',
            },
        )
        if user_created:
            student_user.set_password('student123')
            student_user.save()
            self.stdout.write('  Created test user: student / student123')
        else:
            self.stdout.write('  Test user already exists: student')

        student_profile, profile_created = Student.objects.get_or_create(
            user=student_user,
            defaults={
                'student_id': 'STU-2024-001',
                'program': 'BS Computer Science',
            },
        )
        if profile_created:
            self.stdout.write(
                f'  Created student profile: {student_profile.student_id} '
                f'({student_profile.program})'
            )
        else:
            self.stdout.write(
                f'  Student profile already exists: '
                f'{student_profile.student_id}'
            )

        self.stdout.write('')

        # Create superuser
        if not User.objects.filter(is_superuser=True).exists():
            admin_user = User.objects.create_superuser(
                username='admin',
                email='admin@university.edu.ph',
                password='admin123',
            )
            self.stdout.write(
                '  Created superuser: admin / admin123'
            )
        else:
            self.stdout.write('  Superuser already exists.')

        # Summary
        self.stdout.write('')
        self.stdout.write(
            self.style.SUCCESS(
                f'Seed complete! '
                f'{created_courses} courses created, '
                f'{"1 student user created" if user_created else "student user already existed"}, '
                f'admin user ready.'
            )
        )
        self.stdout.write('')
        self.stdout.write('Test credentials:')
        self.stdout.write('  Student: username=student, password=student123')
        self.stdout.write('  Admin:   username=admin,   password=admin123')
