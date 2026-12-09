from django.db import models
from django.contrib.auth.models import User
# Create your models here.
from django.conf import settings


# 1. Business Model
class Business(models.Model):
    owner = models.ForeignKey(
        User,
        on_delete=models.CASCADE
    )
    name = models.CharField(max_length=200)
    address = models.TextField(blank=True)
    phone = models.CharField(max_length=20, blank=True)

    def __str__(self):
        return self.name

# 2. Category Model
class Category(models.Model):
    business = models.ForeignKey(
        Business,
        on_delete=models.CASCADE
    )
    name = models.CharField(max_length=100)

    def __str__(self):
        return self.name

# 3. Supplier Model
class Supplier(models.Model):
    business = models.ForeignKey(
        Business,
        on_delete=models.CASCADE
    )
    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=20, blank=True)

    def __str__(self):
        return self.name
#4. Product model 
class Product(models.Model):
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="products"
    )
    name = models.CharField(max_length=100)
    sku = models.CharField(max_length=50, unique=True)
    cost_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    stock = models.IntegerField(default=0)
    description = models.TextField(blank=True, null=True)

    def __str__(self):
        return self.name
#5.Class Customer model
class Customer(models.Model):
    business = models.ForeignKey(
        Business,
        on_delete=models.CASCADE
    )
    name = models.CharField(max_length=100)
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)

    def __str__(self):
        return self.name
#6.Class Sale model
class Sale(models.Model):
    business = models.ForeignKey(
        Business,
        on_delete=models.CASCADE
    )
    customer = models.ForeignKey(
        Customer,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    total_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )
    paid_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )
    due_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )
    date = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        self.due_amount = self.total_amount - self.paid_amount
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Sale #{self.id}"
# 7. SaleItem Model
class SaleItem(models.Model):
    sale = models.ForeignKey(
        Sale,
        on_delete=models.CASCADE,
        related_name="items"
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE
    )
    quantity = models.PositiveIntegerField()
    price = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return self.product.name

# 8. Purchase Model
class Purchase(models.Model):
    business = models.ForeignKey(
        Business,
        on_delete=models.CASCADE
    )
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    total_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )
    date = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Purchase #{self.id}"

# 9. PurchaseItem Model
class PurchaseItem(models.Model):
    purchase = models.ForeignKey(
        Purchase,
        on_delete=models.CASCADE,
        related_name="items"
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE
    )
    quantity = models.PositiveIntegerField()
    price = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return self.product.name

#10. Expense Model
class Expense(models.Model):
    business = models.ForeignKey(
        Business,
        on_delete=models.CASCADE
    )
    title = models.CharField(max_length=200)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    date = models.DateField(auto_now_add=True)

    def __str__(self):
        return self.title


# 11. Payment Model
class Payment(models.Model):
    business = models.ForeignKey(
        Business,
        on_delete=models.CASCADE
    )
    sale = models.ForeignKey(
        Sale,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payments"
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )
    payment_method = models.CharField(
        max_length=50,
        default="Cash"
    )
    date = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Payment #{self.id}"
 # 12. StockMovement Model
class StockMovement(models.Model):
    MOVEMENT_TYPES = (
        ('IN', 'Stock In'),
        ('OUT', 'Stock Out'),
    )
    business = models.ForeignKey(
        Business,
        on_delete=models.CASCADE
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE
    )
    quantity = models.IntegerField()
    movement_type = models.CharField(max_length=3, choices=MOVEMENT_TYPES)
    date = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.product.name} - {self.movement_type} ({self.quantity})"
