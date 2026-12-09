from decimal import Decimal, InvalidOperation
from functools import wraps

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import IntegrityError
from django.db.models import Count, F, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .models import (
    Business,
    Category,
    Customer,
    Expense,
    Payment,
    Product,
    Purchase,
    PurchaseItem,
    Sale,
    SaleItem,
    StockMovement,
    Supplier,
)


def _is_admin(user):
    return user.is_authenticated and (user.is_staff or user.is_superuser)


def admin_required(view_func):
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("login")
        if not _is_admin(request.user):
            messages.error(request, "Access denied. Admin privileges required.")
            return redirect("dashboard")
        return view_func(request, *args, **kwargs)

    return _wrapped


def _get_or_create_business(user):
    business = Business.objects.first()
    if not business:
        business = Business.objects.create(name="My Shop", owner=user)
    return business


def _parse_decimal(value, default=Decimal("0")):
    try:
        return Decimal(str(value).strip())
    except (InvalidOperation, ValueError, TypeError):
        return default


def _parse_int(value, default=0):
    try:
        return int(str(value).strip())
    except (ValueError, TypeError):
        return default


def _resolve_category(request, business):
    new_category = request.POST.get("new_category", "").strip()
    if new_category:
        existing = Category.objects.filter(name__iexact=new_category).first()
        if existing:
            return existing
        return Category.objects.create(business=business, name=new_category)

    category_id = request.POST.get("category", "").strip()
    if category_id:
        return Category.objects.filter(id=category_id).first()
    return None


def _post_login_redirect(user):
    if _is_admin(user):
        return redirect("admin_dashboard")
    return redirect("dashboard")


def home_view(request):
    if request.user.is_authenticated:
        return _post_login_redirect(request.user)
    return redirect("login")


def login_view(request):
    if request.user.is_authenticated:
        return _post_login_redirect(request.user)

    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")

        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return _post_login_redirect(user)
        messages.error(request, "Invalid username or password")

    return render(request, "login.html")


def register_view(request):
    if request.user.is_authenticated:
        return _post_login_redirect(request.user)

    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        if not username or not password:
            messages.error(request, "All fields are required")
        elif User.objects.filter(username__iexact=username).exists():
            messages.error(request, "Username already exists")
        else:
            try:
                User.objects.create_user(username=username, password=password)
                messages.success(request, "Registration successful")
                return redirect("login")
            except IntegrityError:
                messages.error(request, "Username already exists")

    return render(request, "register.html")


def logout_view(request):
    logout(request)
    return redirect("login")


# -------------------------
# Store Operations (All Roles)
# -------------------------

@login_required(login_url="login")
def dashboard_view(request):
    today = timezone.now().date()

    total_products = Product.objects.count()
    total_customers = Customer.objects.count()
    total_sales_count = Sale.objects.count()

    sales_data = Sale.objects.aggregate(
        total_sales_amount=Sum("total_amount"),
        total_revenue=Sum("paid_amount"),
        total_due=Sum("due_amount"),
    )

    total_sales_amount = sales_data["total_sales_amount"] or 0
    total_revenue = sales_data["total_revenue"] or 0
    total_due = sales_data["total_due"] or 0

    today_sales = (
        Sale.objects.filter(date__date=today).aggregate(total=Sum("total_amount"))["total"] or 0
    )
    low_stock_products = Product.objects.filter(stock__lte=5).order_by("stock")
    recent_sales = Sale.objects.select_related("customer").all().order_by("-date")[:5]

    context = {
        "total_products": total_products,
        "total_customers": total_customers,
        "total_sales_count": total_sales_count,
        "total_sales_amount": total_sales_amount,
        "total_revenue": total_revenue,
        "total_due": total_due,
        "today_sales": today_sales,
        "low_stock_products": low_stock_products,
        "recent_sales": recent_sales,
    }
    return render(request, "dashboard.html", context)


@login_required(login_url="login")
def product_list_view(request):
    search_query = request.GET.get("q", "").strip()
    category_filter = request.GET.get("category", "").strip()

    products = Product.objects.select_related("category").annotate(
        unit_profit=F("price") - F("cost_price")
    ).order_by("-id")

    if search_query:
        products = products.filter(
            Q(name__icontains=search_query) | Q(sku__icontains=search_query)
        )
    if category_filter:
        products = products.filter(category_id=category_filter)

    all_products = Product.objects.all()
    total_products = all_products.count()
    low_stock_count = all_products.filter(stock__lte=5).count()
    total_stock_units = all_products.aggregate(total=Sum("stock"))["total"] or 0
    categories = Category.objects.all().order_by("name")

    return render(
        request,
        "products.html",
        {
            "products": products,
            "categories": categories,
            "search_query": search_query,
            "category_filter": category_filter,
            "total_products": total_products,
            "low_stock_count": low_stock_count,
            "total_stock_units": total_stock_units,
        },
    )


@login_required(login_url="login")
def product_add_view(request):
    business = _get_or_create_business(request.user)
    categories = Category.objects.all().order_by("name")
    selected_category_id = request.GET.get("category", "")
    form_data = {}

    if request.method == "POST":
        action = request.POST.get("action", "add_product")

        if action == "add_category":
            cat_name = request.POST.get("quick_category_name", "").strip()
            if not cat_name:
                messages.error(request, "Category name cannot be empty.")
            else:
                existing = Category.objects.filter(name__iexact=cat_name).first()
                if existing:
                    messages.info(request, f"Category '{existing.name}' already exists.")
                    selected_category_id = str(existing.id)
                else:
                    new_cat = Category.objects.create(business=business, name=cat_name)
                    messages.success(request, f"Category '{new_cat.name}' added.")
                    selected_category_id = str(new_cat.id)
            categories = Category.objects.all().order_by("name")
            return render(
                request,
                "Product_add.html",
                {
                    "categories": categories,
                    "selected_category_id": selected_category_id,
                    "form_data": form_data,
                },
            )

        name = request.POST.get("name", "").strip()
        sku = request.POST.get("sku", "").strip()
        cost_price = _parse_decimal(request.POST.get("cost_price"), Decimal("0"))
        price = _parse_decimal(request.POST.get("price"), Decimal("0"))
        stock = _parse_int(request.POST.get("stock"), 0)
        description = request.POST.get("description", "").strip()
        category = _resolve_category(request, business)

        form_data = {
            "name": name,
            "sku": sku,
            "cost_price": request.POST.get("cost_price", ""),
            "price": request.POST.get("price", ""),
            "stock": request.POST.get("stock", ""),
            "description": description,
        }
        if category:
            selected_category_id = str(category.id)

        if not name or not sku:
            messages.error(request, "Product name and SKU are required.")
        elif cost_price < 0 or price < 0 or stock < 0:
            messages.error(request, "Cost price, selling price, and stock must be non-negative.")
        else:
            try:
                product = Product.objects.create(
                    category=category,
                    name=name,
                    sku=sku,
                    cost_price=cost_price,
                    price=price,
                    stock=stock,
                    description=description,
                )
                if stock > 0:
                    StockMovement.objects.create(
                        business=business,
                        product=product,
                        quantity=stock,
                        movement_type="IN",
                    )
                messages.success(request, f"Product '{name}' added successfully.")
                return redirect("product_list")
            except IntegrityError:
                messages.error(request, f"A product with SKU '{sku}' already exists.")

        categories = Category.objects.all().order_by("name")

    return render(
        request,
        "Product_add.html",
        {
            "categories": categories,
            "selected_category_id": selected_category_id,
            "form_data": form_data,
        },
    )


@login_required(login_url="login")
def product_edit_view(request, product_id):
    business = _get_or_create_business(request.user)
    product = get_object_or_404(Product, id=product_id)
    categories = Category.objects.all().order_by("name")

    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        sku = request.POST.get("sku", "").strip()
        cost_price = _parse_decimal(request.POST.get("cost_price"), product.cost_price)
        price = _parse_decimal(request.POST.get("price"), product.price)
        stock = _parse_int(request.POST.get("stock"), product.stock)
        description = request.POST.get("description", "").strip()
        category = _resolve_category(request, business)

        if not name or not sku:
            messages.error(request, "Product name and SKU are required.")
        elif cost_price < 0 or price < 0 or stock < 0:
            messages.error(request, "Cost price, selling price, and stock must be non-negative.")
        else:
            try:
                product.name = name
                product.sku = sku
                product.category = category
                product.cost_price = cost_price
                product.price = price
                product.stock = stock
                product.description = description
                product.save()
                messages.success(request, f"Product '{product.name}' updated.")
                return redirect("product_list")
            except IntegrityError:
                messages.error(request, f"A product with SKU '{sku}' already exists.")

    return render(
        request,
        "product_edit.html",
        {
            "product": product,
            "categories": categories,
        },
    )


@login_required(login_url="login")
def product_delete_view(request, product_id):
    if request.method == "POST":
        product = get_object_or_404(Product, id=product_id)
        name = product.name
        product.delete()
        messages.success(request, f"Product '{name}' deleted.")
    return redirect("product_list")


@login_required(login_url="login")
def category_view(request):
    business = _get_or_create_business(request.user)

    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        if not name:
            messages.error(request, "Category name is required.")
        elif Category.objects.filter(name__iexact=name).exists():
            messages.error(request, f"Category '{name}' already exists.")
        else:
            Category.objects.create(business=business, name=name)
            messages.success(request, f"Category '{name}' added.")
        return redirect("category")

    search_query = request.GET.get("q", "").strip()
    categories = Category.objects.annotate(product_count=Count("products")).order_by("name")
    if search_query:
        categories = categories.filter(name__icontains=search_query)

    return render(
        request,
        "category.html",
        {
            "categories": categories,
            "search_query": search_query,
        },
    )


@login_required(login_url="login")
def category_delete_view(request, category_id):
    if request.method == "POST":
        category = get_object_or_404(Category, id=category_id)
        name = category.name
        category.delete()
        messages.success(request, f"Category '{name}' deleted.")
    return redirect("category")


@login_required(login_url="login")
def supplier_view(request):
    business = _get_or_create_business(request.user)

    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        phone = request.POST.get("phone", "").strip()
        if not name:
            messages.error(request, "Supplier name is required.")
        else:
            Supplier.objects.create(business=business, name=name, phone=phone)
            messages.success(request, f"Supplier '{name}' added.")
        return redirect("supplier")

    search_query = request.GET.get("q", "").strip()
    suppliers = Supplier.objects.annotate(purchase_count=Count("purchase")).order_by("name")
    if search_query:
        suppliers = suppliers.filter(
            Q(name__icontains=search_query) | Q(phone__icontains=search_query)
        )

    return render(
        request,
        "supplier.html",
        {
            "suppliers": suppliers,
            "search_query": search_query,
        },
    )


@login_required(login_url="login")
def supplier_delete_view(request, supplier_id):
    if request.method == "POST":
        supplier = get_object_or_404(Supplier, id=supplier_id)
        name = supplier.name
        supplier.delete()
        messages.success(request, f"Supplier '{name}' deleted.")
    return redirect("supplier")


@login_required(login_url="login")
def purchase_view(request):
    business = _get_or_create_business(request.user)
    suppliers = Supplier.objects.all().order_by("name")
    products = Product.objects.all().order_by("name")

    if request.method == "POST":
        supplier_id = request.POST.get("supplier")
        product_id = request.POST.get("product")
        quantity = _parse_int(request.POST.get("quantity"), 0)
        unit_cost = _parse_decimal(request.POST.get("price"), Decimal("0"))

        product = get_object_or_404(Product, id=product_id)
        supplier = Supplier.objects.filter(id=supplier_id).first() if supplier_id else None

        if quantity <= 0:
            messages.error(request, "Quantity must be at least 1.")
        elif unit_cost < 0:
            messages.error(request, "Unit cost price cannot be negative.")
        else:
            total = unit_cost * quantity
            purchase = Purchase.objects.create(
                business=business,
                supplier=supplier,
                total_amount=total,
            )
            PurchaseItem.objects.create(
                purchase=purchase,
                product=product,
                quantity=quantity,
                price=unit_cost,
            )
            product.stock += quantity
            if unit_cost > 0:
                product.cost_price = unit_cost
            product.save()

            StockMovement.objects.create(
                business=business,
                product=product,
                quantity=quantity,
                movement_type="IN",
            )
            messages.success(
                request,
                f"Purchase #{purchase.id} recorded! Added {quantity} pcs of '{product.name}' to stock.",
            )
        return redirect("purchase")

    search_query = request.GET.get("q", "").strip()
    purchases = (
        Purchase.objects.select_related("supplier")
        .prefetch_related("items__product")
        .all()
        .order_by("-date")
    )
    if search_query:
        purchases = purchases.filter(
            Q(supplier__name__icontains=search_query)
            | Q(items__product__name__icontains=search_query)
        ).distinct()

    total_purchases_amount = purchases.aggregate(total=Sum("total_amount"))["total"] or 0

    return render(
        request,
        "purchase.html",
        {
            "suppliers": suppliers,
            "products": products,
            "purchases": purchases,
            "search_query": search_query,
            "total_purchases_amount": total_purchases_amount,
        },
    )


@login_required(login_url="login")
def customer_view(request):
    business = _get_or_create_business(request.user)
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        phone = request.POST.get("phone", "").strip()
        address = request.POST.get("address", "").strip()
        if name:
            Customer.objects.create(business=business, name=name, phone=phone, address=address)
            messages.success(request, f"Customer '{name}' added.")
        return redirect("customer")

    search_query = request.GET.get("q", "").strip()
    if search_query:
        customers = Customer.objects.filter(
            Q(name__icontains=search_query) | Q(phone__icontains=search_query)
        )
    else:
        customers = Customer.objects.all()

    return render(
        request,
        "customer.html",
        {
            "customers": customers,
            "search_query": search_query,
        },
    )


@login_required(login_url="login")
def sales_view(request):
    business = _get_or_create_business(request.user)
    products = Product.objects.all()
    customers = Customer.objects.all()

    if request.method == "POST":
        customer_id = request.POST.get("customer")
        product_id = request.POST.get("product")
        quantity = _parse_int(request.POST.get("quantity"), 0)
        paid_amount = _parse_decimal(request.POST.get("paid_amount"), Decimal("0"))
        payment_method = request.POST.get("payment_method", "Cash").strip() or "Cash"

        product = get_object_or_404(Product, id=product_id)
        customer = Customer.objects.filter(id=customer_id).first() if customer_id else None

        if quantity <= 0:
            messages.error(request, "Quantity must be at least 1.")
        elif product.stock >= quantity:
            total = product.price * quantity
            sale = Sale.objects.create(
                business=business,
                customer=customer,
                total_amount=total,
                paid_amount=paid_amount,
            )
            SaleItem.objects.create(
                sale=sale,
                product=product,
                quantity=quantity,
                price=product.price,
            )
            product.stock -= quantity
            product.save()

            StockMovement.objects.create(
                business=business,
                product=product,
                quantity=quantity,
                movement_type="OUT",
            )

            if paid_amount > 0:
                Payment.objects.create(
                    business=business,
                    sale=sale,
                    amount=paid_amount,
                    payment_method=payment_method,
                )

            messages.success(request, f"Sale completed! Paid: {paid_amount}, Due: {sale.due_amount}")
        else:
            messages.error(request, f"Not enough stock! Available: {product.stock}")

        return redirect("sales")

    sales = Sale.objects.select_related("customer").all().order_by("-date")
    search_query = request.GET.get("q", "").strip()
    payment_status = request.GET.get("status", "")

    if search_query:
        sales = sales.filter(customer__name__icontains=search_query)

    if payment_status == "paid":
        sales = sales.filter(due_amount=0)
    elif payment_status == "due":
        sales = sales.filter(due_amount__gt=0)

    return render(
        request,
        "sales.html",
        {
            "products": products,
            "customers": customers,
            "sales": sales,
            "search_query": search_query,
            "payment_status": payment_status,
        },
    )


@login_required(login_url="login")
def pay_due_view(request, sale_id):
    if request.method == "POST":
        sale = get_object_or_404(Sale, id=sale_id)
        amount_input = request.POST.get("due_pay_amount")
        payment_method = request.POST.get("payment_method", "Cash").strip() or "Cash"

        if amount_input:
            pay_amount = _parse_decimal(amount_input, Decimal("0"))
            if 0 < pay_amount <= sale.due_amount:
                sale.paid_amount += pay_amount
                sale.save()
                Payment.objects.create(
                    business=sale.business,
                    sale=sale,
                    amount=pay_amount,
                    payment_method=payment_method,
                )
                messages.success(
                    request,
                    f"Received {pay_amount} Tk ({payment_method}) for Invoice #{sale.id}. Remaining due: {sale.due_amount} Tk.",
                )
            else:
                messages.error(
                    request,
                    "Please enter a valid amount (must be greater than 0 and not exceed the due amount).",
                )

    return redirect("sales")


@login_required(login_url="login")
def payment_list_view(request):
    search_query = request.GET.get("q", "").strip()
    method_filter = request.GET.get("method", "").strip()

    payments = Payment.objects.select_related("sale", "sale__customer", "business").all().order_by("-date")
    if search_query:
        payments = payments.filter(
            Q(sale__customer__name__icontains=search_query) | Q(sale__id__icontains=search_query)
        )
    if method_filter:
        payments = payments.filter(payment_method__iexact=method_filter)

    total_received = payments.aggregate(total=Sum("amount"))["total"] or Decimal("0")

    return render(
        request,
        "payments.html",
        {
            "payments": payments,
            "search_query": search_query,
            "method_filter": method_filter,
            "total_received": total_received,
        },
    )


@login_required(login_url="login")
def sales_report_view(request):
    sales = Sale.objects.select_related("customer").all().order_by("-date")
    start_date = request.GET.get("start_date")
    end_date = request.GET.get("end_date")

    if start_date and end_date:
        sales = sales.filter(date__date__range=[start_date, end_date])

    totals = sales.aggregate(
        total_amount=Sum("total_amount"),
        total_paid=Sum("paid_amount"),
        total_due=Sum("due_amount"),
    )

    context = {
        "sales": sales,
        "start_date": start_date,
        "end_date": end_date,
        "total_amount": totals["total_amount"] or 0,
        "total_paid": totals["total_paid"] or 0,
        "total_due": totals["total_due"] or 0,
    }
    return render(request, "sales_report.html", context)


# -------------------------
# Admin-Only Views
# -------------------------

@admin_required
def admin_dashboard_view(request):
    total_users = User.objects.count()
    admin_users = User.objects.filter(Q(is_staff=True) | Q(is_superuser=True)).count()
    staff_users = total_users - admin_users
    total_businesses = Business.objects.count()
    total_suppliers = Supplier.objects.count()
    total_purchases = Purchase.objects.aggregate(total=Sum("total_amount"))["total"] or Decimal("0")
    total_expenses = Expense.objects.aggregate(total=Sum("amount"))["total"] or Decimal("0")

    sale_items = SaleItem.objects.select_related("product").all()
    total_revenue = sum((item.price * item.quantity for item in sale_items), Decimal("0"))
    total_cogs = sum((item.product.cost_price * item.quantity for item in sale_items), Decimal("0"))
    net_profit = total_revenue - total_cogs - total_expenses

    recent_expenses = Expense.objects.select_related("business").order_by("-id")[:5]
    recent_movements = StockMovement.objects.select_related("product", "business").order_by("-date")[:5]

    return render(
        request,
        "admin_dashboard.html",
        {
            "total_users": total_users,
            "admin_users": admin_users,
            "staff_users": staff_users,
            "total_businesses": total_businesses,
            "total_suppliers": total_suppliers,
            "total_purchases": total_purchases,
            "total_expenses": total_expenses,
            "total_revenue": total_revenue,
            "net_profit": net_profit,
            "recent_expenses": recent_expenses,
            "recent_movements": recent_movements,
        },
    )


@admin_required
def admin_business_view(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        phone = request.POST.get("phone", "").strip()
        address = request.POST.get("address", "").strip()
        owner_id = request.POST.get("owner")
        owner = User.objects.filter(id=owner_id).first() if owner_id else request.user

        if not name:
            messages.error(request, "Business name is required.")
        else:
            Business.objects.create(
                owner=owner,
                name=name,
                phone=phone,
                address=address,
            )
            messages.success(request, f"Business '{name}' created.")
        return redirect("admin_businesses")

    businesses = Business.objects.select_related("owner").all().order_by("id")
    users = User.objects.all().order_by("username")
    return render(
        request,
        "admin_businesses.html",
        {
            "businesses": businesses,
            "users": users,
        },
    )


@admin_required
def admin_business_delete_view(request, business_id):
    if request.method == "POST":
        business = get_object_or_404(Business, id=business_id)
        name = business.name
        business.delete()
        messages.success(request, f"Business '{name}' deleted.")
    return redirect("admin_businesses")


@admin_required
def admin_expense_view(request):
    default_business = _get_or_create_business(request.user)

    if request.method == "POST":
        title = request.POST.get("title", "").strip()
        amount = _parse_decimal(request.POST.get("amount"), Decimal("0"))
        business_id = request.POST.get("business")
        business = Business.objects.filter(id=business_id).first() if business_id else default_business

        if not title:
            messages.error(request, "Expense title is required.")
        elif amount <= 0:
            messages.error(request, "Expense amount must be greater than 0.")
        else:
            Expense.objects.create(business=business, title=title, amount=amount)
            messages.success(request, f"Expense '{title}' (৳{amount}) recorded.")
        return redirect("admin_expenses")

    search_query = request.GET.get("q", "").strip()
    expenses = Expense.objects.select_related("business").all().order_by("-date", "-id")
    if search_query:
        expenses = expenses.filter(title__icontains=search_query)

    total_expenses = expenses.aggregate(total=Sum("amount"))["total"] or Decimal("0")
    businesses = Business.objects.all().order_by("name")

    return render(
        request,
        "admin_expenses.html",
        {
            "expenses": expenses,
            "businesses": businesses,
            "total_expenses": total_expenses,
            "search_query": search_query,
        },
    )


@admin_required
def admin_expense_delete_view(request, expense_id):
    if request.method == "POST":
        expense = get_object_or_404(Expense, id=expense_id)
        title = expense.title
        expense.delete()
        messages.success(request, f"Expense '{title}' deleted.")
    return redirect("admin_expenses")


@admin_required
def admin_stock_movement_view(request):
    business = _get_or_create_business(request.user)

    if request.method == "POST":
        product_id = request.POST.get("product")
        movement_type = request.POST.get("movement_type", "IN")
        quantity = _parse_int(request.POST.get("quantity"), 0)
        product = get_object_or_404(Product, id=product_id)

        if quantity <= 0:
            messages.error(request, "Quantity must be greater than 0.")
        elif movement_type == "OUT" and product.stock < quantity:
            messages.error(request, f"Insufficient stock for '{product.name}'. Available: {product.stock}.")
        else:
            if movement_type == "IN":
                product.stock += quantity
            else:
                movement_type = "OUT"
                product.stock -= quantity
            product.save()

            StockMovement.objects.create(
                business=business,
                product=product,
                quantity=quantity,
                movement_type=movement_type,
            )
            messages.success(request, f"Recorded {movement_type} movement of {quantity} pcs for '{product.name}'.")
        return redirect("admin_stock_movements")

    movement_filter = request.GET.get("type", "").strip()
    movements = StockMovement.objects.select_related("product", "business").all().order_by("-date")
    if movement_filter in ("IN", "OUT"):
        movements = movements.filter(movement_type=movement_filter)

    products = Product.objects.all().order_by("name")
    return render(
        request,
        "admin_stock_movements.html",
        {
            "movements": movements,
            "products": products,
            "movement_filter": movement_filter,
        },
    )


@admin_required
def admin_users_view(request):
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")
        email = request.POST.get("email", "").strip()
        role = request.POST.get("role", "non_admin")

        if not username or not password:
            messages.error(request, "Username and password are required.")
        elif User.objects.filter(username__iexact=username).exists():
            messages.error(request, f"Username '{username}' already exists.")
        else:
            is_admin_role = role == "admin"
            user = User.objects.create_user(username=username, email=email, password=password)
            if is_admin_role:
                user.is_staff = True
                user.is_superuser = True
                user.save()
            role_label = "Admin" if is_admin_role else "Non-Admin (Staff)"
            messages.success(request, f"User '{username}' created with role {role_label}.")
        return redirect("admin_users")

    users = User.objects.all().order_by("-is_staff", "username")
    return render(
        request,
        "admin_users.html",
        {
            "users": users,
        },
    )


@admin_required
def admin_user_toggle_role_view(request, user_id):
    if request.method == "POST":
        target = get_object_or_404(User, id=user_id)
        if target == request.user:
            messages.error(request, "You cannot change your own role.")
        else:
            make_admin = not (target.is_staff or target.is_superuser)
            target.is_staff = make_admin
            target.is_superuser = make_admin
            target.save()
            role_label = "Admin" if make_admin else "Non-Admin (Staff)"
            messages.success(request, f"Updated '{target.username}' to {role_label}.")
    return redirect("admin_users")


@admin_required
def admin_user_delete_view(request, user_id):
    if request.method == "POST":
        target = get_object_or_404(User, id=user_id)
        if target == request.user:
            messages.error(request, "You cannot delete your own account.")
        else:
            username = target.username
            target.delete()
            messages.success(request, f"User '{username}' deleted.")
    return redirect("admin_users")


@admin_required
def profit_loss_view(request):
    sale_items = SaleItem.objects.select_related("product", "sale").all().order_by("-sale__date")

    total_revenue = Decimal("0")
    total_cost = Decimal("0")
    has_zero_cost = False
    report_items = []

    for item in sale_items:
        item_revenue = item.price * item.quantity
        item_cost = item.product.cost_price * item.quantity
        item_profit = item_revenue - item_cost

        if item.product.cost_price == 0:
            has_zero_cost = True

        total_revenue += item_revenue
        total_cost += item_cost

        report_items.append(
            {
                "sale_id": item.sale.id,
                "date": item.sale.date,
                "product_id": item.product.id,
                "product_name": item.product.name,
                "quantity": item.quantity,
                "cost_price": item.product.cost_price,
                "item_cost": item_cost,
                "sell_price": item.price,
                "item_revenue": item_revenue,
                "profit": item_profit,
            }
        )

    gross_profit = total_revenue - total_cost
    total_expenses = Expense.objects.aggregate(total=Sum("amount"))["total"] or Decimal("0")
    net_profit = gross_profit - total_expenses

    context = {
        "report_items": report_items,
        "total_revenue": total_revenue,
        "total_cost": total_cost,
        "gross_profit": gross_profit,
        "total_expenses": total_expenses,
        "net_profit": net_profit,
        "has_zero_cost": has_zero_cost,
    }
    return render(request, "profit_loss.html", context)
