import os
import django
import sys

# Set up Django environment
sys.path.append(os.getcwd())
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'superadmin_system.settings')
django.setup()

from tenants.models import Branch, Product, StockRequest, StockRequestItem

def seed_stock_requests():
    branches = Branch.objects.all()
    products = Product.objects.all()

    if not branches or not products:
        print("Please ensure you have branches and products created first.")
        return

    # Create a few requests
    for i, branch in enumerate(branches[:2]):
        request = StockRequest.objects.create(
            branch=branch,
            status='pending' if i == 0 else 'approved',
            notes="Urgent requirement for seasonal inventory." if i == 0 else "Regular monthly restock."
        )
        
        # Add a few items to each request
        for product in products[:3]:
            StockRequestItem.objects.create(
                request=request,
                product=product,
                quantity=10 * (i + 1)
            )
        print(f"Created stock request for {branch.name}")

if __name__ == "__main__":
    seed_stock_requests()
