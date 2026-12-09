from django.contrib import admin
# Register your models here.
from .models import (
    Business,
    Category,
    Product,
    Customer,
    Supplier,
    Purchase,
    PurchaseItem,
    Sale,
    SaleItem,
    StockMovement,
    Expense,
    Payment,
)

admin.site.register(Business)
admin.site.register(Category)
admin.site.register(Product)
admin.site.register(Customer)
admin.site.register(Supplier)
admin.site.register(Purchase)
admin.site.register(PurchaseItem)
admin.site.register(Sale)
admin.site.register(SaleItem)
admin.site.register(StockMovement)
admin.site.register(Expense)
admin.site.register(Payment)