from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from .models import Branch, License, BranchAdminAccount, Category, Product, StockRequest, StockRequestItem
from .utils import generate_license_key
from datetime import datetime

def login_view(request):
    """Handle administrative login."""
    if request.user.is_authenticated:
        return redirect('dashboard')
        
    error = None
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        
        if user is not None:
            login(request, user)
            return redirect('dashboard')
        else:
            error = "Invalid username or password."
            
    return render(request, 'index.html', {'error': error})

@login_required
def dashboard_view(request):
    """Render the super admin dashboard."""
    return render(request, 'dashboard.html')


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

    return render(request, 'license_gen.html', {
        'branches': branches,
        'success': success,
        'generated_key': generated_key,
        'error': error
    })

@login_required
def branch_manage_view(request):
    """Handle listing and creation of branches."""
    if request.method == 'POST':
        name = request.POST.get('name')
        contact_info = request.POST.get('contact_info')
        status = request.POST.get('status', 'active')
        
        Branch.objects.create(
            name=name,
            contact_info=contact_info,
            status=status
        )
        return redirect('branch_manage')

    branches = Branch.objects.all().order_by('-created_at')
    branch_admins = BranchAdminAccount.objects.all().order_by('-created_at')
    return render(request, 'branch_manage.html', {
        'branches': branches,
        'branch_admins': branch_admins
    })

@login_required
def branch_admin_create_view(request):
    """Handle creation of branch admin accounts."""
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
            
    return redirect('branch_manage')

@login_required
def branch_delete_view(request, branch_id):
    """Delete a branch record."""
    if request.method == 'POST':
        try:
            branch = Branch.objects.get(id=branch_id)
            branch.delete()
        except Branch.DoesNotExist:
            pass
    return redirect('branch_manage')

@login_required
def branch_edit_view(request, branch_id):
    """Edit a branch record."""
    branch = get_object_or_404(Branch, id=branch_id)
    if request.method == 'POST':
        branch.name = request.POST.get('name')
        branch.contact_info = request.POST.get('contact_info')
        branch.status = request.POST.get('status')
        branch.save()
    return redirect('branch_manage')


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
        return redirect('inventory')

    return render(request, 'inventory_management.html', {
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
    return redirect('inventory')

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
    return redirect('inventory')

def logout_view(request):
    """Log out the user and redirect to login."""
    logout(request)
    return redirect('login')

@login_required
def stock_request_view(request):
    """List stock requests for the super admin."""
    requests = StockRequest.objects.all().order_by('-created_at')
    return render(request, 'stock_requests.html', {'stock_requests': requests})

@login_required
def sales_report_view(request):
    """Render a mock sales report dashboard."""
    branches = Branch.objects.all()
    return render(request, 'sales_report.html', {'branches': branches})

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
    template = get_template('stock_request_pdf.html')
    html = template.render({'request': stock_request})
    
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="stock_request_{stock_request.id.hex[:8]}.pdf"'
    
    pisa_status = pisa.CreatePDF(html, dest=response)
    if pisa_status.err:
        return HttpResponse('We had some errors <pre>' + html + '</pre>')
    return response

def branch_login_view(request):
    """Render the modern branch-specific login page."""
    return render(request, 'branch_login.html')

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
    elif user.is_superuser:
        role = 'ADMIN'
        
    import json
    user_json = json.dumps({
        'username': user.username,
        'role': role,
        'branch_id': branch_id,
        'branch_name': branch_name
    })
    
    return render(request, 'branch_dashboard.html', {'user_json': user_json})

@login_required
def verify_station_view(request):
    """Render the license verification page."""
    return render(request, 'verify_station.html')
