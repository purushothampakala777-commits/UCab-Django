import os

from django.core.management.base import BaseCommand, CommandError
from accounts.models import User


class Command(BaseCommand):
    help = "Create the UCAB platform administrator account"

    def handle(self, *args, **options):
        email = os.environ.get("ADMIN_EMAIL", "admin@ucab.com")
        password = os.environ.get("ADMIN_PASSWORD")
        if not password:
            raise CommandError("Set the ADMIN_PASSWORD environment variable")
        if User.objects.filter(email=email).exists():
            self.stdout.write(self.style.WARNING("Admin already exists"))
            return
        User.objects.create_superuser(username=email, email=email,
                                      password=password, name="Admin",
                                      role=User.Role.ADMIN)
        self.stdout.write(self.style.SUCCESS(f"Admin {email} created"))
