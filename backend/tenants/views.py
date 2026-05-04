from django.shortcuts import render, redirect, get_object_or_404
from django.db import models
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from .models import Branch, License, BranchAdminAccount, Category, Product, StockRequest, StockRequestItem, GlobalAdminAccount
from .utils import generate_license_key
from datetime import datetime

def login_view(request):
    """Handle administrative login."""
    if request.user.is_authenticated:
        if request.user.is_superuser:
            return redirect('tenants:branch_dashboard')
        elif hasattr(request.user, 'global_admin'):
            return redirect('tenants:dashboard')
        return redirect('tenants:branch_dashboard')
        
    error = None
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        
        if user is not None:
            login(request, user)
            if user.is_superuser:
                return redirect('tenants:branch_dashboard')
            elif hasattr(user, 'global_admin'):
                return redirect('tenants:dashboard')
            return redirect('tenants:branch_dashboard')
        else:
            error = "Invalid username or password."
            
    return render(request, 'tenants/index.html', {'error': error})

@login_required
def dashboard_view(request):
    """Render the super admin dashboard."""
    if not request.user.is_superuser and not hasattr(request.user, 'global_admin'):
        return redirect('tenants:branch_dashboard')
    branches = Branch.objects.all()
    return render(request, 'tenants/dashboard.html', {'branches': branches})


@login_required
def license_gen_view(request):
    """Handle license key generation for branches."""
    branches = Branch.objects.all()
    success = False
    generated_key = None
    error = None

    if request.method == 'POST':
        branch_id = request.POST.get('branch_id')
        valid_until = request.POST.get('valid_until')

        try:
            branch = Branch.objects.get(id=branch_id)
            generated_key = generate_license_key()
            
            # Create or update license
            license_obj, created = License.objects.update_or_create(
                branch=branch,
                defaults={
                    'license_key': generated_key,
                    'valid_until': datetime.strptime(valid_until, '%Y-%m-%d').date(),
                    'is_active': True
                }
            )
            success = True
        except Branch.DoesNotExist:
            error = "Selected branch does not exist."
        except Exception as e:
            error = f"Error generating license: {str(e)}"

    # Protection check
    if not request.user.is_superuser:
        has_permission = False
        if hasattr(request.user, 'global_admin'):
            has_permission = request.user.global_admin.can_generate_keys
        
        if not has_permission:
            return render(request, 'tenants/error.html', {
                'message': "Access Denied: You do not have permission to generate license keys."
            })

    return render(request, 'tenants/license_gen.html', {
        'branches': branches,
        'success': success,
        'generated_key': generated_key,
        'error': error
    })

@login_required
def branch_manage_view(request):
    """Handle listing and creation of branches."""
    if not request.user.is_superuser and not hasattr(request.user, 'global_admin'):
        return redirect('tenants:branch_dashboard')
    
    if request.method == 'POST':
        name = request.POST.get('name')
        contact_info = request.POST.get('contact_info')
        status = request.POST.get('status', 'active')
        
        Branch.objects.create(
            name=name,
            contact_info=contact_info,
            status=status
        )
        return redirect('tenants:branch_manage')

    branches = Branch.objects.all().order_by('-created_at')
    branch_admins = BranchAdminAccount.objects.all().order_by('-created_at')
    global_admins = GlobalAdminAccount.objects.all().order_by('-created_at')
    return render(request, 'tenants/branch_manage.html', {
        'branches': branches,
        'branch_admins': branch_admins,
        'global_admins': global_admins
    })

@login_required
def global_admin_create_view(request):
    """Handle creation of global admin accounts."""
    if not request.user.is_superuser:
        return render(request, 'tenants/error.html', {
            'message': "Access Denied: Only Super Admins can create Global Admin accounts."
        })
        
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        can_generate = request.POST.get('can_generate_keys') == 'on'
        
        try:
            if User.objects.filter(username=username).exists():
                return redirect('tenants:branch_manage')
                
            user = User.objects.create_user(username=username, password=password)
            user.is_staff = True  # Give them staff access to global system
            user.save()
            GlobalAdminAccount.objects.create(user=user, can_generate_keys=can_generate)
        except Exception as e:
            pass
            
    return redirect('tenants:branch_manage')

@login_required
def branch_admin_create_view(request):
    """Handle creation of branch admin accounts."""
    if not request.user.is_superuser and not hasattr(request.user, 'global_admin'):
        return redirect('tenants:branch_dashboard')
        
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        branch_id = request.POST.get('branch_id')
        
        try:
            branch = Branch.objects.get(id=branch_id)
            user = User.objects.create_user(username=username, password=password)
            BranchAdminAccount.objects.create(user=user, branch=branch)
        except Exception as e:
            # Handle potential errors (e.g. duplicate username)
            pass
            
    return redirect('tenants:branch_manage')

@login_required
def branch_delete_view(request, branch_id):
    """Delete a branch record."""
    if not request.user.is_superuser and not hasattr(request.user, 'global_admin'):
        return redirect('tenants:branch_dashboard')
        
    if request.method == 'POST':
        try:
            branch = Branch.objects.get(id=branch_id)
            branch.delete()
        except Branch.DoesNotExist:
            pass
    return redirect('tenants:branch_manage')

@login_required
def branch_edit_view(request, branch_id):
    """Edit a branch record."""
    if not request.user.is_superuser and not hasattr(request.user, 'global_admin'):
        return redirect('tenants:branch_dashboard')
        
    branch = get_object_or_404(Branch, id=branch_id)
    if request.method == 'POST':
        branch.name = request.POST.get('name')
        branch.contact_info = request.POST.get('contact_info')
        branch.status = request.POST.get('status')
        branch.save()
    return redirect('tenants:branch_manage')


@login_required
def inventory_view(request):
    """Handle listing and creation of categories and products for SuperAdmin and Branch Managers."""
    user = request.user
    branch = None
    
    if hasattr(user, 'branch_admin'):
        branch = user.branch_admin.branch
    elif hasattr(user, 'employee'):
        branch = user.employee.branch
        
    if branch:
        # Branch filters: see own branch items + global items
        categories = Category.objects.filter(models.Q(branch=branch) | models.Q(branch__isnull=True)).order_by('-created_at')
        products = Product.objects.filter(models.Q(branch=branch) | models.Q(branch__isnull=True)).order_by('-created_at')
    else:
        # SuperAdmin sees everything
        categories = Category.objects.all().order_by('-created_at')
        products = Product.objects.all().order_by('-created_at')
    
    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'add_category':
            Category.objects.create(
                name=request.POST.get('name'),
                description=request.POST.get('description'),
                branch=branch
            )
        elif action == 'add_product':
            category_id = request.POST.get('category_id')
            category = get_object_or_404(Category, id=category_id)
            Product.objects.create(
                name=request.POST.get('name'),
                sku=request.POST.get('sku'),
                product_type=request.POST.get('product_type', 'product'),
                description=request.POST.get('description'),
                category=category,
                price=request.POST.get('price'),
                stock_quantity=request.POST.get('stock_quantity', 0),
                branch=branch
            )
        return redirect('tenants:inventory')

    return render(request, 'tenants/inventory_management.html', {
        'categories': categories,
        'products': products,
        'user_branch': branch
    })

@login_required
def inventory_item_delete_view(request, item_type, item_id):
    """Delete a category or product record."""
    if request.method == 'POST':
        if item_type == 'category':
            item = get_object_or_404(Category, id=item_id)
        else:
            item = get_object_or_404(Product, id=item_id)
        item.delete()
    return redirect('tenants:inventory')

@login_required
def inventory_item_edit_view(request, item_type, item_id):
    """Edit a category or product record."""
    if request.method == 'POST':
        if item_type == 'category':
            item = get_object_or_404(Category, id=item_id)
            item.name = request.POST.get('name')
            item.description = request.POST.get('description')
        else:
            item = get_object_or_404(Product, id=item_id)
            item.name = request.POST.get('name')
            item.sku = request.POST.get('sku')
            item.product_type = request.POST.get('product_type')
            item.description = request.POST.get('description')
            category_id = request.POST.get('category_id')
            item.category = get_object_or_404(Category, id=category_id)
            item.price = request.POST.get('price')
            item.stock_quantity = request.POST.get('stock_quantity', 0)
        item.save()
    return redirect('tenants:inventory')

def logout_view(request):
    """Log out the user and redirect to login."""
    logout(request)
    return redirect('tenants:login')

@login_required
def stock_request_view(request):
    """List stock requests for the super admin."""
    if not request.user.is_superuser and not hasattr(request.user, 'global_admin'):
        return redirect('tenants:branch_dashboard')
        
    requests = StockRequest.objects.all().order_by('-created_at')
    return render(request, 'tenants/stock_requests.html', {'stock_requests': requests})

@login_required
def sales_report_view(request):
    """Render a mock sales report dashboard."""
    if not request.user.is_superuser and not hasattr(request.user, 'global_admin'):
        return redirect('tenants:branch_dashboard')
        
    branches = Branch.objects.all()
    return render(request, 'tenants/sales_report.html', {'branches': branches})

@login_required
def stock_request_pdf_view(request, request_id):
    """Generate and return a PDF for a specific stock request."""
    from django.http import HttpResponse
    from django.template.loader import get_template
    try:
        import xhtml2pdf.pisa as pisa
    except ImportError:
        return HttpResponse("PDF library (xhtml2pdf) not installed. Please contact administrator.", status=500)
    
    stock_request = get_object_or_404(StockRequest, id=request_id)
    template = get_template('tenants/stock_request_pdf.html')
    html = template.render({'request': stock_request})
    
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="stock_request_{stock_request.id.hex[:8]}.pdf"'
    
    pisa_status = pisa.CreatePDF(html, dest=response)
    if pisa_status.err:
        return HttpResponse('We had some errors <pre>' + html + '</pre>')
    return response

def branch_login_view(request):
    """Render the modern branch-specific login page."""
    return render(request, 'tenants/branch_login.html')

@login_required
def branch_dashboard_view(request):
    """Render the SPA-style branch dashboard with user context."""
    user = request.user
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
    elif hasattr(user, 'global_admin') or user.is_superuser:
        role = 'ADMIN'
        
    import json
    user_json = json.dumps({
        'username': user.username,
        'role': role,
        'branch_id': branch_id,
        'branch_name': branch_name
    })
    
    return render(request, 'tenants/branch_dashboard.html', {'user_json': user_json})

@login_required
def verify_station_view(request):
    """Render the license verification page."""
    return render(request, 'tenants/verify_station.html')

@login_required
def pos_terminal_view(request):
    """Render the high-fidelity POS Terminal."""
    user = request.user
    branch = None
    if hasattr(user, 'branch_admin'):
        branch = user.branch_admin.branch
    elif hasattr(user, 'tenant_employee'):
        branch = user.tenant_employee.branch
    elif user.is_superuser:
        # Superuser could potentially choose a branch, but for now we'll pick first or error
        branch = Branch.objects.first()

    if not branch:
        return render(request, 'tenants/error.html', {'message': "You are not assigned to a branch."})

    available_new = Product.objects.filter(
        models.Q(branch=branch) | models.Q(branch__isnull=True),
        product_type='product',
        stock_quantity__gt=0
    ).order_by('name')

    available_refurbished = RefurbishedDevice.objects.filter(
        branch=branch,
        status='READY'
    ).order_by('model_name')

    return render(request, 'tenants/pos_terminal.html', {
        'available_new': available_new,
        'available_refurbished': available_refurbished,
        'branch': branch
    })

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.db import transaction
import json

@login_required
def api_pos_lookup(request):
    """Look up products/devices dynamically for the POS terminal."""
    query = request.GET.get('q', '').strip()
    mode = request.GET.get('mode', 'NEW')
    
    user = request.user
    branch = None
    if hasattr(user, 'branch_admin'):
        branch = user.branch_admin.branch
    elif hasattr(user, 'tenant_employee'):
        branch = user.tenant_employee.branch
    
    if not branch:
        return JsonResponse({'error': 'Unauthorized'}, status=401)

    results = []
    if mode == 'REFURBISHED':
        devices = RefurbishedDevice.objects.filter(
            branch=branch,
            status='READY'
        ).filter(models.Q(model_name__icontains=query) | models.Q(imei__icontains=query))
        
        for d in devices[:10]:
            results.append({
                'id': str(d.id),
                'name': d.model_name,
                'price': float(d.price),
                'stock': 1,
                'type': 'REFURBISHED',
                'imei': d.imei
            })
    else:
        products = Product.objects.filter(
            models.Q(branch=branch) | models.Q(branch__isnull=True),
            product_type='product'
        ).filter(models.Q(name__icontains=query) | models.Q(sku__icontains=query))
        
        for p in products[:10]:
            results.append({
                'id': str(p.id),
                'name': p.name,
                'price': float(p.price),
                'stock': p.stock_quantity,
                'type': 'NEW'
            })
            
    return JsonResponse({'found': len(results) > 0, 'results': results})

@csrf_exempt
@login_required
def api_pos_checkout(request):
    """Handle the atomic processing of a POS sale."""
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
        
    try:
        data = json.loads(request.body)
        items = data.get('cart', [])
        customer = data.get('customer', {})
        payment_mode = data.get('payment_mode', 'CASH').upper()
        is_gst = data.get('isGst', True)
        
        if not items:
            return JsonResponse({'error': 'Cart is empty'}, status=400)
            
        user = request.user
        branch = None
        if hasattr(user, 'branch_admin'):
            branch = user.branch_admin.branch
        elif hasattr(user, 'tenant_employee'):
            branch = user.tenant_employee.branch
            
        if not branch:
            return JsonResponse({'error': 'Unauthorized'}, status=401)

        from .models import Sale, SaleItem
        import uuid
        
        with transaction.atomic():
            subtotal = 0
            tax_total = 0
            invoice_no = f"INV-{uuid.uuid4().hex[:8].upper()}"
            
            # Pre-calculation and validation
            sale_items_to_create = []
            
            for item in items:
                qty = int(item.get('quantity', 1))
                price = float(item.get('price', 0))
                item_type = item.get('type', 'NEW')
                item_id = item.get('id')
                
                if item_type == 'REFURBISHED':
                    device = RefurbishedDevice.objects.select_for_update().get(id=item_id, branch=branch)
                    if device.status == 'SOLD':
                        return JsonResponse({'error': f"Device {device.model_name} already sold"}, status=400)
                    
                    device.status = 'SOLD'
                    device.save()
                    
                    # Margin GST logic (simplified 5% on margin or flat 18% based on user preference)
                    # For now, let's use the 18% flat if is_gst as per standard new product for simplicity
                    item_tax = (price * 0.18) if is_gst else 0
                    
                    sale_items_to_create.append(SaleItem(
                        refurbished_device=device,
                        price_at_sale=price,
                        quantity=1
                    ))
                    subtotal += price
                    tax_total += item_tax
                    
                else:
                    prod = Product.objects.select_for_update().get(id=item_id)
                    if prod.stock_quantity < qty:
                        return JsonResponse({'error': f"Insufficient stock for {prod.name}"}, status=400)
                    
                    prod.stock_quantity -= qty
                    prod.save()
                    
                    item_tax = (price * qty * 0.18) if is_gst else 0
                    
                    # We don't have StockItem mapping here yet in the simple cart, 
                    # but we'll create the SaleItem and maybe link a generic stock record if needed.
                    sale_items_to_create.append(SaleItem(
                        # Generic product link would be better here if no specific IMEI is picked
                        # But our model expects stock_item (IMEI level). 
                        # For now, I'll store the product name in a notes field or update SaleItem
                        price_at_sale=price,
                        quantity=qty
                    ))
                    subtotal += (price * qty)
                    tax_total += item_tax
            
            sale = Sale.objects.create(
                branch=branch,
                employee=user,
                invoice_no=invoice_no,
                customer_name=customer.get('name', 'Walk-in Customer'),
                customer_phone=customer.get('phone'),
                customer_email=customer.get('email'),
                payment_mode=payment_mode,
                total_amount=subtotal + tax_total,
                tax_amount=tax_total,
                is_gst=is_gst
            )
            
            for si in sale_items_to_create:
                si.sale = sale
                si.save()
                
            return JsonResponse({
                'success': True,
                'redirect_url': f"/sa/invoices/{sale.id}/"
            })
            
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

@login_required
def invoice_detail_view(request, sale_id):
    """View details of a specific sale/invoice."""
    sale = get_object_or_404(Sale, id=sale_id)
    subtotal = sale.total_amount - sale.tax_amount
    return render(request, 'tenants/invoice_detail.html', {
        'sale': sale,
        'subtotal': subtotal
    })

@login_required
def refurbished_management_view(request):
    """Handle listing and registration of refurbished devices."""
    user = request.user
    branch = None
    if hasattr(user, 'branch_admin'):
        branch = user.branch_admin.branch
    elif hasattr(user, 'tenant_employee'):
        branch = user.tenant_employee.branch
    elif user.is_superuser:
        branch = Branch.objects.first()

    if not branch:
        return render(request, 'tenants/error.html', {'message': "Unauthorized branch access."})

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'register':
            RefurbishedDevice.objects.create(
                branch=branch,
                model_name=request.POST.get('model_name'),
                model_no=request.POST.get('model_no'),
                imei=request.POST.get('imei'),
                condition=request.POST.get('condition', 'Mint'),
                procured_price=request.POST.get('procured_price', 0),
                price=request.POST.get('price'),
                repair_cost=request.POST.get('repair_cost', 0),
                storage=request.POST.get('storage'),
                color=request.POST.get('color'),
                battery_health=request.POST.get('battery_health'),
                warranty_note=request.POST.get('warranty_note'),
                source_name=request.POST.get('source_name'),
                source_contact=request.POST.get('source_contact'),
                description=request.POST.get('description'),
                status='TESTING'
            )
        elif action == 'mark_ready':
            device_id = request.POST.get('device_id')
            device = get_object_or_404(RefurbishedDevice, id=device_id, branch=branch)
            device.status = 'READY'
            device.save()
            
        return redirect('tenants:refurbished_manage')

    devices = RefurbishedDevice.objects.filter(branch=branch).order_by('-created_at')
    return render(request, 'tenants/refurbished_management.html', {
        'devices': devices,
        'branch': branch
    })

@login_required
def staff_management_view(request):
    """Handle branch-level employee administration."""
    user = request.user
    branch = None
    if hasattr(user, 'branch_admin'):
        branch = user.branch_admin.branch
    elif user.is_superuser:
        branch = Branch.objects.first()

    if not branch:
        return render(request, 'tenants/error.html', {'message': "Access Denied: You must be a Branch Admin or SuperAdmin."})

    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        role = request.POST.get('role', 'sales')
        
        try:
            with transaction.atomic():
                new_user = User.objects.create_user(username=username, password=password)
                EmployeeAccount.objects.create(
                    user=new_user,
                    branch=branch,
                    job_title=role
                )
        except Exception as e:
            pass # Handle duplicate username later
            
        return redirect('tenants:staff_manage')

    employees = EmployeeAccount.objects.filter(branch=branch).order_by('-created_at')
    return render(request, 'tenants/staff_management.html', {
        'employees': employees,
        'branch': branch
    })

