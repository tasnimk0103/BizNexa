from django.urls import path
from . import views

urlpatterns = [
    path("", views.home_view, name="home"),
    path("login/", views.login_view, name="login"),
    path("register/", views.register_view, name="register"),
    path("logout/", views.logout_view, name="logout"),

    # Store Operations (Non-Admin & Admin)
    path("dashboard/", views.dashboard_view, name="dashboard"),
    path("product/", views.product_list_view, name="product_list"),
    path("product/add/", views.product_add_view, name="product_add"),
    path("product/edit/<int:product_id>/", views.product_edit_view, name="product_edit"),
    path("product/delete/<int:product_id>/", views.product_delete_view, name="product_delete"),
    path("category/", views.category_view, name="category"),
    path("category/delete/<int:category_id>/", views.category_delete_view, name="category_delete"),
    path("supplier/", views.supplier_view, name="supplier"),
    path("supplier/delete/<int:supplier_id>/", views.supplier_delete_view, name="supplier_delete"),
    path("purchase/", views.purchase_view, name="purchase"),
    path("customer/", views.customer_view, name="customer"),
    path("sales/", views.sales_view, name="sales"),
    path("pay-due/<int:sale_id>/", views.pay_due_view, name="pay_due"),
    path("payments/", views.payment_list_view, name="payments"),
    path("sales-report/", views.sales_report_view, name="sales_report"),

    # Admin-Only Routes (Custom Admin Panel)
    path("admin/", views.admin_dashboard_view, name="admin_dashboard"),
    path("admin/businesses/", views.admin_business_view, name="admin_businesses"),
    path("admin/businesses/delete/<int:business_id>/", views.admin_business_delete_view, name="admin_business_delete"),
    path("admin/expenses/", views.admin_expense_view, name="admin_expenses"),
    path("admin/expenses/delete/<int:expense_id>/", views.admin_expense_delete_view, name="admin_expense_delete"),
    path("admin/stock-movements/", views.admin_stock_movement_view, name="admin_stock_movements"),
    path("admin/users/", views.admin_users_view, name="admin_users"),
    path("admin/users/toggle/<int:user_id>/", views.admin_user_toggle_role_view, name="admin_user_toggle"),
    path("admin/users/delete/<int:user_id>/", views.admin_user_delete_view, name="admin_user_delete"),
    path("profit-loss/", views.profit_loss_view, name="profit_loss"),
]
