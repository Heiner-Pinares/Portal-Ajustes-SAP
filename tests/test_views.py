from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from portal.models import Period


class ViewTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("viewer", password="secret")
        self.period = Period.objects.create(year=2026, month=8, mode=Period.Mode.DEMO, source_root="/tmp/not-used")

    def test_dashboard_requires_login(self):
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)

    def test_dashboard_renders(self):
        self.client.login(username="viewer", password="secret")
        response = self.client.get(reverse("dashboard"), {"period": self.period.pk})
        self.assertContains(response, "Recepción y control de ajustes")
        self.assertContains(response, "Demo")
