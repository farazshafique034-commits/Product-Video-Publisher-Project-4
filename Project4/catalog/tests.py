from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Product


class AccountTests(TestCase):
    def test_register_login_and_logout(self):
        password = "Demo-Orange-Maple-47"
        response = self.client.post(
            reverse("signup"),
            {"username": "demo_owner", "password1": password, "password2": password},
        )
        self.assertRedirects(response, reverse("login"))

        response = self.client.post(
            reverse("login"),
            {"username": "demo_owner", "password": password},
        )
        self.assertRedirects(response, reverse("product_list"))
        self.assertRedirects(self.client.post(reverse("logout")), reverse("home"))


class ProductTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        cls.owner = user_model.objects.create_user(username="owner")
        cls.other = user_model.objects.create_user(username="other")
        cls.product = Product.objects.create(
            owner=cls.owner,
            name="Desk Lamp",
            description="Adjustable desk light.",
        )

    def test_product_list_requires_login(self):
        response = self.client.get(reverse("product_list"))
        self.assertRedirects(response, f"{reverse('login')}?next={reverse('product_list')}")

    def test_create_assigns_product_to_signed_in_user(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("product_create"),
            {"name": "Travel Mug", "description": "Insulated steel mug."},
        )
        self.assertRedirects(response, reverse("product_list"))
        self.assertEqual(Product.objects.get(name="Travel Mug").owner, self.owner)

    def test_owner_can_edit_product(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("product_edit", args=[self.product.pk]),
            {"name": "Reading Lamp", "description": "Designed for a desk."},
        )
        self.assertRedirects(response, reverse("product_list"))
        self.product.refresh_from_db()
        self.assertEqual(self.product.name, "Reading Lamp")

    def test_other_user_cannot_see_or_edit_product(self):
        self.client.force_login(self.other)
        response = self.client.get(reverse("product_list"))
        self.assertNotContains(response, "Desk Lamp")

        edit_url = reverse("product_edit", args=[self.product.pk])
        self.assertEqual(self.client.get(edit_url).status_code, 404)
        response = self.client.post(
            edit_url,
            {"name": "Changed", "description": "Changed."},
        )
        self.assertEqual(response.status_code, 404)
        self.product.refresh_from_db()
        self.assertEqual(self.product.name, "Desk Lamp")
