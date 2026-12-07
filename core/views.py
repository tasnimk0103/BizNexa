from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import IntegrityError
from django.db.models import Count, F, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .models import Business, Category, Customer, Product, Sale, SaleItem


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


def home_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return redirect("login")


def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")

        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect("dashboard")
        messages.error(request, "Invalid username or password")

    return render(request, "login.html")


def register_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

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
                Product.objects.create(
                    category=category,
                    name=name,
                    sku=sku,
                    cost_price=cost_price,
                    price=price,
                    stock=stock,
                    description=description,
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

        if amount_input:
            pay_amount = _parse_decimal(amount_input, Decimal("0"))
            if 0 < pay_amount <= sale.due_amount:
                sale.paid_amount += pay_amount
                sale.save()
                messages.success(
                    request,
                    f"Received {pay_amount} Tk for Invoice #{sale.id}. Remaining due: {sale.due_amount} Tk.",
                )
            else:
                messages.error(
                    request,
                    "Please enter a valid amount (must be greater than 0 and not exceed the due amount).",
                )

    return redirect("sales")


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


@login_required(login_url="login")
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

    net_profit = total_revenue - total_cost

    context = {
        "report_items": report_items,
        "total_revenue": total_revenue,
        "total_cost": total_cost,
        "net_profit": net_profit,
        "has_zero_cost": has_zero_cost,
    }
    return render(request, "profit_loss.html", context)
