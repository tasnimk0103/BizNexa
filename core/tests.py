from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Business, Category, Product, Sale, SaleItem


class BizNexaFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="tester", password="password123")
        self.business = Business.objects.create(name="Test Shop", owner=self.user)

    def test_root_redirects_based_on_auth(self):
        resp = self.client.get(reverse("home"))
        self.assertRedirects(resp, reverse("login"))

        self.client.login(username="tester", password="password123")
        resp = self.client.get(reverse("home"))
        self.assertRedirects(resp, reverse("dashboard"))

    def test_login_and_register_redirect_when_authenticated(self):
        self.client.login(username="tester", password="password123")
        self.assertRedirects(self.client.get(reverse("login")), reverse("dashboard"))
        self.assertRedirects(self.client.get(reverse("register")), reverse("dashboard"))

    def test_category_crud(self):
        self.client.login(username="tester", password="password123")
        resp = self.client.post(reverse("category"), {"name": "Electronics"})
        self.assertRedirects(resp, reverse("category"))
        cat = Category.objects.get(name="Electronics")

        list_resp = self.client.get(reverse("category"))
        self.assertContains(list_resp, "Electronics")
        self.assertContains(list_resp, "Category Management")

        del_resp = self.client.post(reverse("category_delete", args=[cat.id]))
        self.assertRedirects(del_resp, reverse("category"))
        self.assertFalse(Category.objects.filter(id=cat.id).exists())

    def test_add_product_with_category_and_cost_price(self):
        self.client.login(username="tester", password="password123")

        # Quick add category from add product page
        cat_resp = self.client.post(
            reverse("product_add"),
            {"action": "add_category", "quick_category_name": "Laptops"},
        )
        self.assertEqual(cat_resp.status_code, 200)
        cat = Category.objects.get(name="Laptops")

        # Add product with existing category and cost_price
        prod_resp = self.client.post(
            reverse("product_add"),
            {
                "action": "add_product",
                "name": "Gaming Laptop",
                "sku": "LAP-001",
                "category": str(cat.id),
                "cost_price": "75000.00",
                "price": "95000.00",
                "stock": "10",
                "description": "High performance",
            },
        )
        self.assertRedirects(prod_resp, reverse("product_list"))

        product = Product.objects.get(sku="LAP-001")
        self.assertEqual(product.category, cat)
        self.assertEqual(product.cost_price, Decimal("75000.00"))
        self.assertEqual(product.price, Decimal("95000.00"))

        # Add product with inline new_category
        prod_resp_2 = self.client.post(
            reverse("product_add"),
            {
                "action": "add_product",
                "name": "USB Hub",
                "sku": "ACC-001",
                "new_category": "Accessories",
                "cost_price": "400.00",
                "price": "650.00",
                "stock": "20",
            },
        )
        self.assertRedirects(prod_resp_2, reverse("product_list"))
        hub = Product.objects.get(sku="ACC-001")
        self.assertEqual(hub.category.name, "Accessories")

    def test_product_list_edit_delete_and_sidebar_link(self):
        self.client.login(username="tester", password="password123")
        cat = Category.objects.create(business=self.business, name="Peripherals")
        product = Product.objects.create(
            category=cat,
            name="Mouse",
            sku="MSE-01",
            cost_price=Decimal("300.00"),
            price=Decimal("500.00"),
            stock=8,
        )

        dash_resp = self.client.get(reverse("dashboard"))
        self.assertContains(dash_resp, f'href="{reverse("product_list")}"')

        list_resp = self.client.get(reverse("product_list"))
        self.assertContains(list_resp, "Mouse")
        self.assertContains(list_resp, "Peripherals")

        edit_resp = self.client.post(
            reverse("product_edit", args=[product.id]),
            {
                "name": "Wireless Mouse",
                "sku": "MSE-01",
                "category": str(cat.id),
                "cost_price": "350.00",
                "price": "600.00",
                "stock": "12",
                "description": "Updated",
            },
        )
        self.assertRedirects(edit_resp, reverse("product_list"))
        product.refresh_from_db()
        self.assertEqual(product.name, "Wireless Mouse")
        self.assertEqual(product.cost_price, Decimal("350.00"))

        del_resp = self.client.post(reverse("product_delete", args=[product.id]))
        self.assertRedirects(del_resp, reverse("product_list"))
        self.assertFalse(Product.objects.filter(id=product.id).exists())

    def test_profit_loss_calculates_non_zero_cost(self):
        self.client.login(username="tester", password="password123")
        product = Product.objects.create(
            name="Keyboard",
            sku="KBD-01",
            cost_price=Decimal("1000.00"),
            price=Decimal("1500.00"),
            stock=10,
        )
        sale = Sale.objects.create(
            business=self.business,
            total_amount=Decimal("3000.00"),
            paid_amount=Decimal("3000.00"),
        )
        SaleItem.objects.create(sale=sale, product=product, quantity=2, price=Decimal("1500.00"))

        resp = self.client.get(reverse("profit_loss"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context["total_revenue"], Decimal("3000.00"))
        self.assertEqual(resp.context["total_cost"], Decimal("2000.00"))
        self.assertEqual(resp.context["net_profit"], Decimal("1000.00"))
