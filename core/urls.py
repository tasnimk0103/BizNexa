from django.urls import path
from . import views

urlpatterns = [
    path("", views.home_view, name="home"),
    path("login/", views.login_view, name="login"),
    path("register/", views.register_view, name="register"),
    path("dashboard/", views.dashboard_view, name="dashboard"),
    path("logout/", views.logout_view, name="logout"),
    path("product/", views.product_list_view, name="product_list"),
    path("product/add/", views.product_add_view, name="product_add"),
    path("product/edit/<int:product_id>/", views.product_edit_view, name="product_edit"),
    path("product/delete/<int:product_id>/", views.product_delete_view, name="product_delete"),
    path("category/", views.category_view, name="category"),
    path("category/delete/<int:category_id>/", views.category_delete_view, name="category_delete"),
    path("customer/", views.customer_view, name="customer"),
    path("sales/", views.sales_view, name="sales"),
    path("pay-due/<int:sale_id>/", views.pay_due_view, name="pay_due"),
    path("sales-report/", views.sales_report_view, name="sales_report"),
    path("profit-loss/", views.profit_loss_view, name="profit_loss"),
]
