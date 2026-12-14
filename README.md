# BizNexa - Business & Inventory Management System

**Course:** Project on Python Development  
**Course Code:** `SWE-182`

### Developers

| Name | Student ID |
| :--- | :--- |
| Fahmida Akther Liza | `261-134-002` |
| Tasnim Khanom | `261-134-023` |
| Thaieba Mokki | `261-134-040` |

---

## Overview

**BizNexa** is a Django-based shop, inventory, billing, and financial tracking web application designed around a clean **2-role architecture**:

- **Admin (`is_staff` / `is_superuser`)**: Full access to a custom-styled **Admin Control Panel** (`/admin/`) for business configuration, operating expenses, stock movement audits, Profit & Loss analysis, and user role management—plus full access to all store operations.
- **Non-Admin (Staff / Manager)**: Access to **Store Operations** (`/dashboard/`, products, categories, suppliers, purchases, customers, sales & billing, customer payments, and printable sales reports).

Every purchase, sale, and manual stock adjustment automatically updates `Product.stock` and records an audit trail in `StockMovement` (`IN` / `OUT`), while checkout and due payments log `Payment` records independently from operating `Expense` records.

---

## System Architecture & Workflow

```mermaid
flowchart TD
    Root["Root /"] --> AuthCheck{"Authenticated?"}
    AuthCheck -->|No| Login["Login or Register"]
    AuthCheck -->|Yes| RoleCheck{"User Role"}
    Login --> RoleCheck

    RoleCheck -->|Admin| AdminDash["Admin Control Panel"]
    RoleCheck -->|Non-Admin| UserDash["Store Dashboard"]

    subgraph AdminPanel[Admin-Only Modules]
        AdminDash --> Businesses["Businesses"]
        AdminDash --> Expenses["Expenses"]
        AdminDash --> StockAudit["Stock Movements"]
        AdminDash --> Users["Users and Roles"]
        AdminDash --> ProfitLoss["Profit and Loss"]
    end

    subgraph StoreOps[Store Operations]
        UserDash --> Products["Products"]
        Products --> Categories["Categories"]
        UserDash --> Suppliers["Suppliers"]
        Suppliers --> Purchases["Purchases"]
        UserDash --> Customers["Customers"]
        UserDash --> Sales["Sales and Billing"]
        Sales --> Payments["Customer Payments"]
        Sales --> SalesReport["Sales Report"]
    end

    Purchases -->|Stock IN| StockAudit
    Sales -->|Stock OUT| StockAudit
    Sales -->|Revenue and COGS| ProfitLoss
    Expenses -->|Operating Costs| ProfitLoss
```

---

## Key Features

### Store Operations (`/dashboard/`, `/product/`, `/sales/`, etc.)
- **Dashboard (`/dashboard/`)**: Real-time summary cards (total paid revenue, total due, total sales, today's sales, product & customer counts), recent sales table, and automatic **Low Stock Alert (`stock <= 5`)**.
- **Products & Categories (`/product/`, `/product/add/`, `/product/edit/<id>/`, `/category/`)**: Full product inventory management with SKU, category assignment (including inline quick-add category), buy/cost price (`cost_price`), selling price (`price`), unit profit margin, stock levels, and search/category filtering.
- **Suppliers & Purchases (`/supplier/`, `/purchase/`)**: Manage suppliers and record purchase orders (`Purchase` & `PurchaseItem`) that automatically increase product stock, update `cost_price`, and log `StockMovement(IN)`.
- **Customers & Sales Billing (`/customer/`, `/sales/`, `/pay-due/<sale_id>/`)**: Create sales invoices with automatic stock deduction, partial/full payments, due tracking, due collection, and `StockMovement(OUT)` logging.
- **Customer Payments (`/payments/`)**: Dedicated audit log of customer payments linked to invoices and payment methods (`Cash`, `Card`, `Mobile Banking`, `Bank Transfer`).
- **Sales Report (`/sales-report/`)**: Date-range filtering with summary totals and print-friendly layout.

### Custom Admin Control Panel (`/admin/`)
- **Admin Overview (`/admin/`)**: Business-wide KPIs covering sales revenue, operating expenses, net profit, total purchases, user counts (Admin vs. Staff), businesses/suppliers, recent expenses, and recent stock movements.
- **Business Management (`/admin/businesses/`)**: Create and manage shop/business profiles and owners.
- **Expense Management (`/admin/expenses/`)**: Record and search operating overheads (rent, utilities, salaries) factored into Net Profit.
- **Stock Movement Audit (`/admin/stock-movements/`)**: Filterable `IN`/`OUT` inventory history plus manual stock adjustments.
- **Profit & Loss (`/profit-loss/`)**: Calculates Sales Revenue, Cost of Goods Sold (`cost_price * quantity`), Gross Profit, Operating Expenses, and Net Profit (`Gross Profit - Expenses`), with a quick **Set Cost** link for zero-cost items.
- **User & Role Management (`/admin/users/`)**: Create accounts and toggle users between **Admin** and **Non-Admin (Staff)** roles.

---

## Screenshots

<table>
  <tr>
    <td width="33%" valign="top">
      <strong>1. Login Page</strong><br><br>
      <img src="screenshots/Screenshot%20(176).png" alt="Login Page" width="100%"><br><br>
      <sub>Role-aware sign-in page that routes Admin accounts to <code>/admin/</code> and Non-Admin (Staff) accounts to <code>/dashboard/</code>.</sub>
    </td>
    <td width="33%" valign="top">
      <strong>2. Admin Control Panel</strong><br><br>
      <img src="screenshots/Screenshot%20(175).png" alt="Admin Control Panel" width="100%"><br><br>
      <sub>Admin-only overview summarizing sales revenue, operating expenses, net profit, purchases, user counts, and recent stock movements.</sub>
    </td>
    <td width="33%" valign="top">
      <strong>3. Store Dashboard (Staff View)</strong><br><br>
      <img src="screenshots/Screenshot%20(177).png" alt="Store Dashboard" width="100%"><br><br>
      <sub>Real-time operational summary displaying total paid revenue, dues, recent invoices, and automatic low-stock alerts (<code>stock &lt;= 5</code>).</sub>
    </td>
  </tr>
  <tr>
    <td width="33%" valign="top">
      <strong>4. Products Inventory</strong><br><br>
      <img src="screenshots/Screenshot%20(178).png" alt="Products Inventory" width="100%"><br><br>
      <sub>Searchable and category-filterable inventory table showing SKU, category badge, buy/sell prices, unit profit margin, and stock status.</sub>
    </td>
    <td width="33%" valign="top">
      <strong>5. Add New Product &amp; Quick Add Category</strong><br><br>
      <img src="screenshots/Screenshot%20(181).png" alt="Add New Product" width="100%"><br><br>
      <sub>Product registration form with cost and selling prices paired with an inline Quick Add Category panel.</sub>
    </td>
    <td width="33%" valign="top">
      <strong>6. Printable Sales Report</strong><br><br>
      <img src="screenshots/Screenshot%20(180).png" alt="Printable Sales Report" width="100%"><br><br>
      <sub>Print-optimized sales statement with summary totals and clean PDF/print output hiding sidebar navigation.</sub>
    </td>
  </tr>
</table>

---

## Core Data Models (`core/models.py`)

| Model | Purpose |
| :--- | :--- |
| `Business` | Shop profile linked to an `owner` (`User`) |
| `Category` | Product classification scoped to a `Business` |
| `Supplier` | Vendor/supplier records for stock purchases |
| `Product` | Store items with `sku`, `category`, `cost_price`, `price`, `stock` |
| `Customer` | Customer contact records |
| `Sale` / `SaleItem` | Customer invoices with automatic `due_amount` calculation |
| `Purchase` / `PurchaseItem` | Supplier restock orders |
| `Payment` | Customer cash-in payments per `Sale` and `payment_method` |
| `Expense` | Operating cash-out expenses (`title`, `amount`, `date`) |
| `StockMovement` | `IN` / `OUT` inventory movement audit log |

---

## Tech Stack

- **Backend:** Python 3.13, Django 6.1
- **Database:** SQLite (`db.sqlite3`)
- **Frontend:** Django Templates, CSS3, inline SVG icons

---

## Getting Started

1. **Create and activate a virtual environment** (Windows PowerShell):
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. **Install Django:**
   ```powershell
   pip install django
   ```

3. **Apply database migrations:**
   ```powershell
   python manage.py migrate
   ```

4. **Create an Admin user (optional):**
   ```powershell
   python manage.py createsuperuser
   ```

5. **Run the development server:**
   ```powershell
   python manage.py runserver
   ```
   Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/) in your browser.

6. **Run the test suite:**
   ```powershell
   python manage.py test
   ```
