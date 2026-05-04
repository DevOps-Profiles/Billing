import os
import django
import uuid
from datetime import date, timedelta

# Setup Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.contrib.auth.models import User
from tenants.models import Branch, License, Product, Category, StockItem, BranchAdminAccount, EmployeeAccount

def seed():
    print("Seeding Branch Data...")
    
    # 1. Create Category
    category, _ = Category.objects.get_or_create(name="Smartphones", defaults={"description": "Mobile devices"})
    
    # 2. Create Product
    product, _ = Product.objects.get_or_create(
        name="iPhone 15 Pro",
        sku="IP15P-128-BLK",
        defaults={
            "product_type": "product",
            "category": category,
            "price": 119900.00,
            "stock_quantity": 10
        }
    )
    
    # 3. Create Branch
    branch, _ = Branch.objects.get_or_create(
        name="Downtown Tech Hub",
        defaults={"contact_info": "123 Main St, Tech City", "status": "active"}
    )
    
    # 4. Create License
    license_key = "PLATINUM-7777-8888-9999"
    License.objects.get_or_create(
        branch=branch,
        defaults={
            "license_key": license_key,
            "valid_until": date.today() + timedelta(days=365),
            "is_active": True
        }
    )
    
    # 5. Create Branch Manager
    manager_user, created = User.objects.get_or_create(username="manager1")
    if created:
        manager_user.set_password("pass123")
        manager_user.save()
    BranchAdminAccount.objects.get_or_create(user=manager_user, branch=branch)
    
    # 6. Create Employee
    employee_user, created = User.objects.get_or_create(username="employee1")
    if created:
        employee_user.set_password("pass123")
        employee_user.save()
    EmployeeAccount.objects.get_or_create(user=employee_user, branch=branch, job_title="Senior Sales")
    
    # 7. Create StockItems
    for i in range(5):
        imei = f"IMEI-00000000000000{i}"
        StockItem.objects.get_or_create(
            product=product,
            imei_no=imei,
            defaults={"branch": branch, "status": "IN_STOCK"}
        )

    print(f"Seed complete!")
    print(f"Branch: {branch.name}")
    print(f"License Key: {license_key}")
    print(f"Manager: manager1 / pass123")
    print(f"Employee: employee1 / pass123")

if __name__ == "__main__":
    seed()
