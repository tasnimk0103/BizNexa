from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import (
    Business,
    Category,
    Expense,
    Payment,
    Product,
    Purchase,
    Sale,
    SaleItem,
    StockMovement,
    Supplier,
)


class BizNexaFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="tester", password="password123")
        self.admin = User.objects.create_superuser(username="admin", password="admin", email="")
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

    def test_admin_login_redirects_to_admin_panel(self):
        resp = self.client.post(reverse("login"), {"username": "admin", "password": "admin"})
        self.assertRedirects(resp, reverse("admin_dashboard"))
        self.assertRedirects(self.client.get(reverse("home")), reverse("admin_dashboard"))

    def test_non_admin_blocked_from_admin_routes(self):
        self.client.login(username="tester", password="password123")
        for url_name in [
            "admin_dashboard",
            "admin_businesses",
            "admin_expenses",
            "admin_stock_movements",
            "admin_users",
            "profit_loss",
        ]:
            resp = self.client.get(reverse(url_name))
            self.assertRedirects(resp, reverse("dashboard"))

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

        cat_resp = self.client.post(
            reverse("product_add"),
            {"action": "add_category", "quick_category_name": "Laptops"},
        )
        self.assertEqual(cat_resp.status_code, 200)
        cat = Category.objects.get(name="Laptops")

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

    def test_supplier_and_purchase_updates_stock_and_movement(self):
        self.client.login(username="tester", password="password123")
        product = Product.objects.create(
            name="Monitor",
            sku="MON-01",
            cost_price=Decimal("10000.00"),
            price=Decimal("13000.00"),
            stock=2,
        )

        sup_resp = self.client.post(
            reverse("supplier"),
            {"name": "Tech Distributors", "phone": "01700000000"},
        )
        self.assertRedirects(sup_resp, reverse("supplier"))
        supplier = Supplier.objects.get(name="Tech Distributors")

        po_resp = self.client.post(
            reverse("purchase"),
            {
                "supplier": str(supplier.id),
                "product": str(product.id),
                "quantity": "5",
                "price": "10500.00",
            },
        )
        self.assertRedirects(po_resp, reverse("purchase"))

        product.refresh_from_db()
        self.assertEqual(product.stock, 7)
        self.assertEqual(product.cost_price, Decimal("10500.00"))
        self.assertEqual(Purchase.objects.count(), 1)
        self.assertTrue(
            StockMovement.objects.filter(product=product, movement_type="IN", quantity=5).exists()
        )

    def test_admin_pages_expenses_stock_users_and_profit_loss(self):
        self.client.login(username="admin", password="admin")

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

        self.client.post(
            reverse("admin_expenses"),
            {"title": "Electricity", "amount": "200.00", "business": str(self.business.id)},
        )
        self.assertTrue(Expense.objects.filter(title="Electricity").exists())

        pl_resp = self.client.get(reverse("profit_loss"))
        self.assertEqual(pl_resp.status_code, 200)
        self.assertEqual(pl_resp.context["total_revenue"], Decimal("3000.00"))
        self.assertEqual(pl_resp.context["total_cost"], Decimal("2000.00"))
        self.assertEqual(pl_resp.context["gross_profit"], Decimal("1000.00"))
        self.assertEqual(pl_resp.context["total_expenses"], Decimal("200.00"))
        self.assertEqual(pl_resp.context["net_profit"], Decimal("800.00"))

        self.client.post(
            reverse("admin_stock_movements"),
            {"product": str(product.id), "movement_type": "OUT", "quantity": "3"},
        )
        product.refresh_from_db()
        self.assertEqual(product.stock, 7)

        self.client.post(reverse("admin_user_toggle", args=[self.user.id]))
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_staff)

        for url_name in [
            "admin_dashboard",
            "admin_businesses",
            "admin_expenses",
            "admin_stock_movements",
            "admin_users",
        ]:
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 200)

    def test_payment_and_expense_are_separate_and_logged_on_sales(self):
        self.client.login(username="tester", password="password123")
        product = Product.objects.create(
            name="Headset",
            sku="HDS-01",
            cost_price=Decimal("500.00"),
            price=Decimal("1000.00"),
            stock=5,
        )

        # Partial payment on sale
        sale_resp = self.client.post(
            reverse("sales"),
            {
                "product": str(product.id),
                "quantity": "1",
                "paid_amount": "600.00",
                "payment_method": "Card",
            },
        )
        self.assertRedirects(sale_resp, reverse("sales"))
        sale = Sale.objects.latest("id")
        self.assertEqual(Payment.objects.filter(sale=sale).count(), 1)
        first_payment = Payment.objects.get(sale=sale)
        self.assertEqual(first_payment.amount, Decimal("600.00"))
        self.assertEqual(first_payment.payment_method, "Card")
        self.assertEqual(Expense.objects.count(), 0)

        # Pay remaining due
        due_resp = self.client.post(
            reverse("pay_due", args=[sale.id]),
            {"due_pay_amount": "400.00", "payment_method": "Mobile Banking"},
        )
        self.assertRedirects(due_resp, reverse("sales"))
        self.assertEqual(Payment.objects.filter(sale=sale).count(), 2)

        pay_list = self.client.get(reverse("payments"))
        self.assertEqual(pay_list.status_code, 200)
        self.assertEqual(pay_list.context["total_received"], Decimal("1000.00"))
        self.assertContains(pay_list, "Mobile Banking")
        self.assertContains(pay_list, "600.00")
        self.assertContains(pay_list, "400.00")
