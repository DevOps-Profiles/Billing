from django.http import JsonResponse
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from .models import Branch, EmployeeAccount, BranchAdminAccount, StockItem, Product, Sale, SaleItem, Notification, StockRequest
import json
import uuid

def api_login(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            username = data.get('username')
            password = data.get('password')
            
            user = authenticate(request, username=username, password=password)
            if user:
                login(request, user)
                
                # Determine role and branch
                role = 'GUEST'
                branch_id = None
                branch_name = "Global"
                
                if hasattr(user, 'branch_admin'):
                    role = 'BRANCH_MANAGER'
                    branch_id = str(user.branch_admin.branch.id)
                    branch_name = user.branch_admin.branch.name
                elif hasattr(user, 'employee'):
                    role = 'EMPLOYEE'
                    branch_id = str(user.employee.branch.id)
                    branch_name = user.employee.branch.name
                elif user.is_superuser:
                    role = 'ADMIN'
                
                return JsonResponse({
                    'status': 'success',
                    'user': {
                        'username': user.username,
                        'role': role,
                        'branch_id': branch_id,
                        'branch_name': branch_name
                    }
                })
            else:
                return JsonResponse({'status': 'error', 'message': 'Invalid credentials'}, status=401)
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'error', 'message': 'Method not allowed'}, status=405)

def api_logout(request):
    logout(request)
    return JsonResponse({'status': 'success'})

def api_dashboard_stats(request):
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Unauthorized'}, status=401)
    
    branch = None
    if hasattr(request.user, 'branch_admin'):
        branch = request.user.branch_admin.branch
    elif hasattr(request.user, 'employee'):
        branch = request.user.employee.branch
    
    if not branch:
        return JsonResponse({'error': 'No branch associated'}, status=400)

    # Today's sales
    today = timezone.now().date()
    daily_revenue = Sale.objects.filter(branch=branch, created_at__date=today).aggregate(sum=models.Sum('total_amount'))['sum'] or 0
    active_employees = EmployeeAccount.objects.filter(branch=branch).count()
    
    return JsonResponse({
        'daily_revenue': float(daily_revenue),
        'active_employees': active_employees,
        'branch_name': branch.name
    })

def api_pos_inventory(request):
    query = request.GET.get('query', '')
    if len(query) < 2:
        return JsonResponse([], safe=False)
    
    branch = None
    if hasattr(request.user, 'branch_admin'):
        branch = request.user.branch_admin.branch
    elif hasattr(request.user, 'employee'):
        branch = request.user.employee.branch
        
    items = StockItem.objects.filter(
        models.Q(imei_no__icontains=query) | 
        models.Q(product__name__icontains=query),
        branch=branch,
        status='IN_STOCK'
    ).select_related('product', 'product__category')[:10]
    
    results = []
    for item in items:
        results.append({
            'imei_no': item.imei_no,
            'brand': item.product.category.name if item.product.category else "General",
            'model': item.product.name,
            'base_price': float(item.product.price),
            'id': str(item.id)
        })
    return JsonResponse(results, safe=False)

def api_scan_barcode(request):
    imei = request.GET.get('imei', '')
    branch = None
    if hasattr(request.user, 'branch_admin'):
        branch = request.user.branch_admin.branch
    elif hasattr(request.user, 'employee'):
        branch = request.user.employee.branch

    try:
        item = StockItem.objects.get(imei_no=imei, branch=branch, status='IN_STOCK')
        return JsonResponse({
            'status': 'success',
            'item': {
                'imei_no': item.imei_no,
                'brand': item.product.category.name if item.product.category else "General",
                'model': item.product.name,
                'base_price': float(item.product.price)
            }
        })
    except StockItem.DoesNotExist:
        return JsonResponse({'status': 'error', 'message': 'Unit not found or already sold'}, status=404)

@csrf_exempt
def api_process_checkout(request):
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Method not allowed'}, status=405)
    
    try:
        data = json.loads(request.body)
        cart = data.get('cart', [])
        customer_name = data.get('customer_name', 'Walk-in Customer')
        payment_mode = data.get('payment_mode', 'CASH')
        is_gst = data.get('invoice_type') == 'GST'
        discount = float(data.get('discount', 0))
        
        branch = None
        if hasattr(request.user, 'branch_admin'):
            branch = request.user.branch_admin.branch
        elif hasattr(request.user, 'employee'):
            branch = request.user.employee.branch
            
        if not branch or not cart:
            return JsonResponse({'status': 'error', 'message': 'Invalid request'}, status=400)

        # Create Sale
        subtotal = sum(float(item['base_price']) for item in cart)
        tax = subtotal * 0.18 if is_gst else 0
        total = subtotal + tax - discount
        
        invoice_no = f"INV-{uuid.uuid4().hex[:8].upper()}"
        
        sale = Sale.objects.create(
            branch=branch,
            employee=request.user,
            invoice_no=invoice_no,
            customer_name=customer_name,
            payment_mode=payment_mode,
            total_amount=total,
            tax_amount=tax,
            discount_amount=discount,
            is_gst=is_gst
        )
        
        for item_data in cart:
            stock_item = StockItem.objects.get(imei_no=item_data['imei_no'], branch=branch)
            SaleItem.objects.create(
                sale=sale,
                stock_item=stock_item,
                price_at_sale=item_data['base_price']
            )
            stock_item.status = 'SOLD'
            stock_item.save()
            
        return JsonResponse({
            'status': 'success',
            'invoice_no': invoice_no
        })
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=500)

def api_get_inventory(request):
    branch = None
    if hasattr(request.user, 'branch_admin'):
        branch = request.user.branch_admin.branch
    elif hasattr(request.user, 'employee'):
        branch = request.user.employee.branch
        
    # Local physical stock (IMEI units)
    stock_items = StockItem.objects.filter(branch=branch).select_related('product', 'product__category').order_by('-created_at')
    
    # Global + Local Catalog (Products)
    products = Product.objects.filter(models.Q(branch=branch) | models.Q(branch__isnull=True)).select_related('category').order_by('-created_at')
    
    # Global + Local Categories
    categories = Category.objects.filter(models.Q(branch=branch) | models.Q(branch__isnull=True)).order_by('name')

    results = {
        'stock': [],
        'catalog': [],
        'categories': []
    }

    for item in stock_items:
        results['stock'].append({
            'imei_no': item.imei_no,
            'brand': item.product.category.name if item.product.category else "General",
            'model': item.product.name,
            'status': item.status
        })

    for prod in products:
        results['catalog'].append({
            'id': str(prod.id),
            'name': prod.name,
            'sku': prod.sku,
            'price': float(prod.price),
            'category_name': prod.category.name if prod.category else "General",
            'product_type': prod.product_type,
            'is_local': prod.branch is not None
        })
    
    for cat in categories:
        results['categories'].append({
            'id': str(cat.id),
            'name': cat.name,
            'is_local': cat.branch is not None
        })

    return JsonResponse(results, safe=False)

@csrf_exempt
def api_create_category(request):
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Method not allowed'}, status=405)
    
    branch = None
    if hasattr(request.user, 'branch_admin'):
        branch = request.user.branch_admin.branch
    
    if not branch:
        return JsonResponse({'status': 'error', 'message': 'Unauthorized'}, status=401)
        
    try:
        data = json.loads(request.body)
        Category.objects.create(
            name=data.get('name'),
            description=data.get('description'),
            branch=branch
        )
        return JsonResponse({'status': 'success'})
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)

@csrf_exempt
def api_create_product(request):
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Method not allowed'}, status=405)
    
    branch = None
    if hasattr(request.user, 'branch_admin'):
        branch = request.user.branch_admin.branch
    
    if not branch:
        return JsonResponse({'status': 'error', 'message': 'Unauthorized'}, status=401)
        
    try:
        data = json.loads(request.body)
        category = Category.objects.get(id=data.get('category_id'))
        
        Product.objects.create(
            name=data.get('name'),
            sku=data.get('sku'),
            product_type=data.get('product_type', 'product'),
            description=data.get('description'),
            category=category,
            branch=branch,
            price=data.get('price'),
            stock_quantity=data.get('stock_quantity', 0)
        )
        return JsonResponse({'status': 'success'})
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)

@csrf_exempt
def api_add_stock_unit(request):
    """Add a specific IMEI unit for a product."""
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Method not allowed'}, status=405)
    
    branch = None
    if hasattr(request.user, 'branch_admin'):
        branch = request.user.branch_admin.branch
    
    if not branch:
        return JsonResponse({'status': 'error', 'message': 'Unauthorized'}, status=401)
        
    try:
        data = json.loads(request.body)
        product = Product.objects.get(id=data.get('product_id'))
        
        StockItem.objects.create(
            product=product,
            imei_no=data.get('imei_no'),
            branch=branch,
            status='IN_STOCK'
        )
        return JsonResponse({'status': 'success'})
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)

def api_get_users(request):
    branch = None
    if hasattr(request.user, 'branch_admin'):
        branch = request.user.branch_admin.branch
        
    if not branch:
        return JsonResponse([], safe=False)
        
    employees = EmployeeAccount.objects.filter(branch=branch)
    results = []
    for emp in employees:
        results.append({
            'username': emp.user.username,
            'role': 'EMPLOYEE',
            'job_title': emp.job_title
        })
    return JsonResponse(results, safe=False)

@csrf_exempt
def api_create_user(request):
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Method not allowed'}, status=405)
        
    data = json.loads(request.body)
    username = data.get('username')
    password = data.get('password')
    name = data.get('name')
    job_title = data.get('job_title', 'Sales Agent')
    
    branch = None
    if hasattr(request.user, 'branch_admin'):
        branch = request.user.branch_admin.branch
        
    if not branch:
        return JsonResponse({'status': 'error', 'message': 'Unauthorized'}, status=401)
        
    try:
        user = User.objects.create_user(username=username, password=password, first_name=name)
        EmployeeAccount.objects.create(user=user, branch=branch, job_title=job_title)
        return JsonResponse({'status': 'success'})
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)

def api_get_notifications(request):
    branch = None
    if hasattr(request.user, 'branch_admin'):
        branch = request.user.branch_admin.branch
    elif hasattr(request.user, 'employee'):
        branch = request.user.employee.branch
        
    notes = Notification.objects.filter(branch=branch, is_read=False).order_by('-created_at')
    results = []
    for n in notes:
        results.append({
            'id': n.id,
            'title': n.title,
            'message': n.message
        })
    return JsonResponse(results, safe=False)

@csrf_exempt
def api_verify_license(request):
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Method not allowed'}, status=405)
    
    try:
        data = json.loads(request.body)
        license_key = data.get('license_key')
        
        branch = None
        if hasattr(request.user, 'branch_admin'):
            branch = request.user.branch_admin.branch
        elif hasattr(request.user, 'employee'):
            branch = request.user.employee.branch
            
        if not branch:
            return JsonResponse({'status': 'error', 'message': 'No branch associated with user'}, status=400)
            
        # Verify if the license key matches the branch's active license
        from .models import License
        try:
            license_obj = License.objects.get(branch=branch, license_key=license_key, is_active=True)
            return JsonResponse({'status': 'success'})
        except License.DoesNotExist:
            return JsonResponse({'status': 'error', 'message': 'Invalid or inactive protocol key for this branch'}, status=403)
            
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)

def api_get_stock_requests(request):
    branch = None
    if hasattr(request.user, 'branch_admin'):
        branch = request.user.branch_admin.branch
    elif hasattr(request.user, 'employee'):
        branch = request.user.employee.branch
        
    requests = StockRequest.objects.filter(branch=branch).order_by('-created_at')
    results = []
    for req in requests:
        results.append({
            'id': str(req.id),
            'status': req.status,
            'created_at': req.created_at.strftime("%Y-%m-%d %H:%M"),
            'total_items': req.items.count()
        })
    return JsonResponse(results, safe=False)

@csrf_exempt
def api_submit_stock_request(request):
    if request.method != 'POST':
        return JsonResponse({'status': 'error', 'message': 'Method not allowed'}, status=405)
        
    data = json.loads(request.body)
    items = data.get('items', [])
    
    branch = None
    if hasattr(request.user, 'branch_admin'):
        branch = request.user.branch_admin.branch
        
    if not branch or not items:
        return JsonResponse({'status': 'error', 'message': 'Unauthorized or empty request'}, status=400)
        
    try:
        from .models import StockRequestItem
        stock_req = StockRequest.objects.create(branch=branch, status='PENDING')
        for item in items:
            product = Product.objects.get(id=item['product_id'])
            StockRequestItem.objects.create(request=stock_req, product=product, quantity=item['quantity'])
        return JsonResponse({'status': 'success'})
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)

def api_sales_report(request):
    branch = None
    if hasattr(request.user, 'branch_admin'):
        branch = request.user.branch_admin.branch
    elif hasattr(request.user, 'employee'):
        branch = request.user.employee.branch
        
    sales = Sale.objects.filter(branch=branch).order_by('-created_at')[:50]
    results = []
    for s in sales:
        results.append({
            'invoice_no': s.invoice_no,
            'customer': s.customer_name,
            'amount': float(s.total_amount),
            'mode': s.payment_mode,
            'date': s.created_at.strftime("%Y-%m-%d %H:%M")
        })
    return JsonResponse(results, safe=False)

# Add django.db.models to file
from django.db import models
