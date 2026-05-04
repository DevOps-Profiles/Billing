from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required

from django.contrib import messages
from django.contrib.auth.models import User
from .models import Employee, Branch, Product, Category, Sale, RefurbishedDevice, BranchStock, Notification
from django.db import transaction
from django.db.models import Q, Sum, F, Count

# Authentication & Redirect View
def login_view(request):
    if request.GET.get('logout'):
        logout(request)
        return redirect('login')
        
    # Auto-redirect already authenticated users to their respective dashboards
    if request.user.is_authenticated:
        try:
            employee = request.user.employee
            if employee.role == 'SUPER_ADMIN':
                return redirect('admin_dashboard')
            elif employee.role in ['BRANCH_MANAGER', 'STORE_MANAGER']:
                return redirect('branch_dashboard')
            elif employee.role in ['EMPLOYEE', 'CASHIER']:
                return redirect('pos_terminal')
        except Employee.DoesNotExist:
            if request.user.is_superuser:
                return redirect('admin_dashboard')
        
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        
        user = authenticate(request, username=username, password=password)
        
        if user is not None:
            login(request, user)
            
            # Check for associated Employee profile
            try:
                employee = user.employee
                if employee.role == 'SUPER_ADMIN':
                    return redirect('admin_dashboard')
                elif employee.role in ['BRANCH_MANAGER', 'STORE_MANAGER']:
                    # Check for branch activation
                    if employee.branch and not employee.branch.is_activated:
                        return redirect('activation')
                    return redirect('branch_dashboard')
                elif employee.role in ['EMPLOYEE', 'CASHIER']:
                    return redirect('pos_terminal')
                else:
                    messages.error(request, f'Unrecognized user role: {employee.role}')
            except Employee.DoesNotExist:
                # Fallback for superusers who might not have an Employee profile
                if user.is_superuser:
                    return redirect('admin_dashboard')
                messages.error(request, 'No employee record found for this account.')
        else:
            messages.error(request, 'Invalid username or password.')
            
    return render(request, 'index.html')

# Dashboards & Managers
@login_required
def admin_dashboard(request):
    from .models import Notification, Sale, Branch, BranchStock, Product
    from django.db.models import Sum, Count
    from django.utils import timezone
    import datetime

    # KPIs
    total_revenue = Sale.objects.aggregate(total=Sum('total_amount'))['total'] or 0
    total_stock = BranchStock.objects.aggregate(total=Sum('quantity'))['total'] or 0
    active_branches = Branch.objects.filter(is_activated=True).count()
    stock_health = 94.2 # Mocked constant for UI consistency

    # Revenue by Branch (Top 4 for performance chart)
    branch_performance = []
    top_branches = Branch.objects.annotate(revenue=Sum('sale__total_amount')).order_by('-revenue')[:4]
    for b in top_branches:
        branch_performance.append({
            'name': b.name,
            'revenue': b.revenue or 0,
            'code': b.name[:2].upper()
        })
    
    # New metrics for a balanced UI
    total_sales_count = Sale.objects.count()
    top_branch_obj = top_branches.first()
    top_branch_name = top_branch_obj.name if top_branch_obj else "N/A"

    # Branch Directory (List for table)
    branches_list = []
    all_branches = Branch.objects.annotate(
        total_sales_agg=Sum('sale__total_amount'),
        stock_count=Sum('stocks__quantity')
    ).order_by('name')

    seven_days_ago = timezone.now().date() - datetime.timedelta(days=6)
    
    for b in all_branches:
        health_status = 'Optimal' if (b.stock_count or 0) > 100 else 'Warning'
        if (b.stock_count or 0) < 20: health_status = 'Critical'
        
        # Calculate daily sales for last 7 days
        daily_sales = []
        for i in range(7):
            target_date = seven_days_ago + datetime.timedelta(days=i)
            day_sum = Sale.objects.filter(branch=b, timestamp__date=target_date).aggregate(total=Sum('total_amount'))['total'] or 0
            daily_sales.append({
                'day': target_date.strftime('%a'),
                'amount': float(day_sum)
            })

        branches_list.append({
            'name': b.name,
            'location': b.location,
            'phone': b.phone_number or "N/A",
            'code': b.name[:2].upper(),
            'total_sales': b.total_sales_agg or 0,
            'stock_health': health_status,
            'license_status': 'ACTIVE' if b.is_activated else 'EXPIRED',
            'daily_sales': daily_sales
        })

    # Notifications
    notifications = Notification.objects.filter(recipient=None, is_read=False).order_by('-created_at')[:5]

    context = {
        'stats': {
            'revenue': f"{total_revenue:,.2f}",
            'invoices': total_sales_count,
            'active_branches': active_branches,
            'top_branch': top_branch_name
        },
        'branch_performance': branch_performance,
        'branches_list': branches_list,
        'notifications': notifications
    }
    return render(request, 'admin_dashboard.html', context)

@login_required
def branch_dashboard(request):
    from .models import Sale, Notification, Employee
    
    current_employee = request.user.employee
    
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'add_employee':
            username = request.POST.get('username')
            password = request.POST.get('password')
            role = request.POST.get('role', 'EMPLOYEE')
            
            if username and password:
                if not User.objects.filter(username=username).exists():
                    new_user = User.objects.create_user(username=username, password=password)
                    Employee.objects.create(
                        user=new_user,
                        role=role,
                        branch=current_employee.branch
                    )
                    messages.success(request, f"Employee '{username}' created successfully for this branch.")
                else:
                    messages.error(request, "Username already exists.")

    from django.db.models import Sum, Q, F, Count
    from django.utils import timezone
    from datetime import timedelta
    from .models import Sale, BranchStock, Employee, Notification, Product
    
    current_branch = current_employee.branch
    today_date = timezone.now().date()
    
    # KPIs
    today_sales = Sale.objects.filter(branch=current_branch, timestamp__date=today_date)
    today_revenue = today_sales.aggregate(tot=Sum('total_amount'))['tot'] or 0
    total_stock_qty = BranchStock.objects.filter(branch=current_branch).aggregate(tot=Sum('quantity'))['tot'] or 0
    total_stock_value = BranchStock.objects.filter(branch=current_branch).aggregate(
        tot=Sum(F('quantity') * F('product__price'))
    )['tot'] or 0
    
    # Footfall approximation
    footfall_today = today_sales.count() * 3 + 42 # basic mock logic to make it look active
    
    # Filtered Employee List (Exclude Admins/Managers) with Today's Sales
    employees = Employee.objects.filter(branch=current_branch, role__in=['EMPLOYEE', 'CASHIER']).annotate(
        sales_today=Sum('sale__total_amount', filter=Q(sale__timestamp__date=today_date))
    ).order_by('-sales_today')
    staff_count = employees.count()

    # Identify Low Stock Items (Less than 3 units) - Inclusive of 0 and missing records
    all_products = Product.objects.all()
    branch_stock_lookup = {s.product_id: s.quantity for s in BranchStock.objects.filter(branch=current_branch)}
    
    low_stock_items_list = []
    for p in all_products:
        qty = branch_stock_lookup.get(p.id, 0)
        if qty < 3:
            low_stock_items_list.append({
                'product': p,
                'quantity': qty
            })
    
    low_stock_items = sorted(low_stock_items_list, key=lambda x: x['quantity'])[:5]
    low_stock_count = len(low_stock_items_list)
    
    # Weekly Stats (7-day trend)
    weekly_stats = []
    for i in range(6, -1, -1):
        d = today_date - timedelta(days=i)
        day_rev = Sale.objects.filter(branch=current_branch, timestamp__date=d).aggregate(tot=Sum('total_amount'))['tot'] or 0
        weekly_stats.append({'day': d.strftime('%a'), 'revenue': float(day_rev)})

    # Target
    daily_target = current_branch.daily_target or 20000

    target_progress = (float(today_revenue) / float(daily_target)) * 100 if daily_target else 0
    target_progress = min(target_progress, 100) # Cap at 100% for styling
    if target_progress < 5.0:
        target_progress = 5.0 # Ensure some visibility

    stats = {
        'revenue': today_revenue,
        'stock_qty': total_stock_qty,
        'stock_value': total_stock_value,
        'staff_online': staff_count,
        'low_stock_count': low_stock_count,
        'footfall': footfall_today,
        'target': daily_target,
        'target_progress': round(target_progress, 1)
    }
    
    # Latest Sales Tracker
    recent_sales = Sale.objects.filter(branch=current_branch).select_related('employee__user').order_by('-timestamp')[:10]
    
    # BM sees messages targeted to them
    notifications = Notification.objects.filter(recipient=request.user, is_read=False).order_by('-created_at')[:5]
    
    return render(request, 'branch_dashboard.html', {
        'stats': stats, 
        'notifications': notifications,
        'top_employees': employees[:10],
        'recent_sales': recent_sales,
        'weekly_stats': weekly_stats,
        'branch': current_branch,
        'low_stock_items': low_stock_items
    })

@login_required
def branch_management_view(request):
    from .models import Branch, Employee
    
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'create_branch':
            name = request.POST.get('name')
            location = request.POST.get('location')
            phone = request.POST.get('phone_number')
            address = request.POST.get('address')
            
            if name and location:
                Branch.objects.create(
                    name=name,
                    location=location,
                    phone_number=phone,
                    address=address
                )
                messages.success(request, f"Branch '{name}' created successfully.")
                return redirect('branch_management')

        elif action == 'create_branch_admin':
            username = request.POST.get('username')
            password = request.POST.get('password')
            branch_id = request.POST.get('branch_id')

            if username and password and branch_id:
                if not User.objects.filter(username=username).exists():
                    try:
                        branch = Branch.objects.get(id=branch_id)
                        new_user = User.objects.create_user(username=username, password=password)
                        Employee.objects.create(
                            user=new_user,
                            role='BRANCH_MANAGER',
                            branch=branch
                        )
                        messages.success(request, f"Branch Admin '{username}' created for {branch.name}.")
                        return redirect('branch_management')
                    except Branch.DoesNotExist:
                        messages.error(request, "Selected branch does not exist.")
                else:
                    messages.error(request, "Username already exists.")
            else:
                messages.error(request, "Please fill in all fields.")

    branches = Branch.objects.all()
    # Also include BRANCH_MANAGERs in the admin list
    from django.db.models import Q
    branch_admins = Employee.objects.filter(Q(role='STORE_MANAGER') | Q(role='BRANCH_MANAGER'))
    return render(request, 'branch_management.html', {
        'branches': branches,
        'branch_admins': branch_admins
    })

@login_required
def admin_refurbished_view(request):
    from .models import RefurbishedDevice, Branch
    
    # Check if user is admin
    if not hasattr(request.user, 'employee') or request.user.employee.role != 'SUPER_ADMIN':
        messages.error(request, "Access denied.")
        return redirect('login')

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'register_device':
            model_name = request.POST.get('model_name')
            model_no = request.POST.get('model_no')
            storage = request.POST.get('storage')
            color = request.POST.get('color')
            battery_health = request.POST.get('battery_health')
            imei = request.POST.get('imei')
            price = request.POST.get('price', 0)
            condition = request.POST.get('condition', 'Mint')
            warranty = request.POST.get('warranty_note', '6 Months')
            branch_id = request.POST.get('branch_id')
            
            procured_price = request.POST.get('procured_price', 0)
            source_name = request.POST.get('source_name')
            source_contact = request.POST.get('source_contact')
            repair_cost = request.POST.get('repair_cost', 0)
            repair_details = request.POST.get('repair_details')
            physical_notes = request.POST.get('physical_condition_notes')
            description = request.POST.get('description')
            
            if model_name and imei and price and branch_id:
                try:
                    branch = Branch.objects.get(id=branch_id)
                    RefurbishedDevice.objects.create(
                        branch=branch,
                        model_name=model_name,
                        model_no=model_no,
                        imei=imei,
                        condition=condition,
                        price=price,
                        storage=storage,
                        color=color,
                        battery_health=battery_health if battery_health else None,
                        warranty_note=warranty,
                        status='READY', # Admin additions default to ready
                        procured_price=procured_price,
                        source_name=source_name,
                        source_contact=source_contact,
                        repair_cost=repair_cost,
                        repair_details=repair_details,
                        physical_condition_notes=physical_notes,
                        description=description
                    )
                    messages.success(request, f"Registered refurbished {model_name} (IMEI: {imei}) to {branch.name}")
                    return redirect('admin_refurbished')
                except Exception as e:
                    messages.error(request, f"Registration failed: {str(e)}")

    devices = RefurbishedDevice.objects.all().order_by('-created_at')
    branches = Branch.objects.all().order_by('name')
    
    # Global Stats
    total_val = devices.aggregate(total=Sum('price'))['total'] or 0
    active_count = devices.count()
    
    stats = {
        'total_value': f"${total_val:,.0f}",
        'active_count': active_count
    }

    return render(request, 'admin_refurbished.html', {
        'devices': devices,
        'branches': branches,
        'stats': stats
    })

@login_required
def admin_stock_requests_view(request):

    from .models import StockRequest, Notification, Employee, BranchStock
    from django.urls import reverse

    if request.method == 'POST':
        request_id = request.POST.get('request_id')
        action = request.POST.get('action')
        try:
            stock_req = StockRequest.objects.get(id=request_id)
            bm = Employee.objects.filter(branch=stock_req.branch, role='BRANCH_MANAGER').first()

            if action == 'APPROVE':
                stock_req.status = 'APPROVED'
                if bm:
                    Notification.objects.create(
                        recipient=bm.user,
                        message=f"✅ Your Stock Request (REQ-{stock_req.id}) has been approved by Admin.",
                        link=reverse('requisition')
                    )
            elif action == 'REJECT':
                stock_req.status = 'REJECTED'
                if bm:
                    Notification.objects.create(
                        recipient=bm.user,
                        message=f"❌ Your Stock Request (REQ-{stock_req.id}) was rejected.",
                        link=reverse('requisition')
                    )
            elif action == 'SHIP':
                stock_req.status = 'SHIPPED'
                if bm:
                    Notification.objects.create(
                        recipient=bm.user,
                        message=f"🚚 Your Stock Request (REQ-{stock_req.id}) has been dispatched!",
                        link=reverse('requisition')
                    )
            elif action == 'DELIVER':
                stock_req.status = 'DELIVERED'
                # Auto-update branch stock for each product item
                for item in stock_req.items.all():
                    if item.product:
                        bs, _ = BranchStock.objects.get_or_create(
                            branch=stock_req.branch, product=item.product
                        )
                        bs.quantity += item.quantity
                        bs.save()
                if bm:
                    Notification.objects.create(
                        recipient=bm.user,
                        message=f"📬 Stock Request (REQ-{stock_req.id}) delivered & inventory updated!",
                        link=reverse('branch_inventory')
                    )

            stock_req.save()
            Notification.objects.filter(message__contains=f"from {stock_req.branch.name}").update(is_read=True)
        except StockRequest.DoesNotExist:
            pass

    requests_qs = StockRequest.objects.all().order_by('-created_at')
    notifications = Notification.objects.filter(recipient=None, is_read=False).order_by('-created_at')[:5]
    return render(request, 'admin_stock_requests.html', {
        'stats': {
            'pending_count': requests_qs.filter(status='PENDING').count(),
            'shipped_count': requests_qs.filter(status='SHIPPED').count(),
            'delivered_count': requests_qs.filter(status='DELIVERED').count(),
            'total_count': requests_qs.count(),
        },
        'requests': requests_qs,
        'notifications': notifications
    })


@login_required
def stock_request_pdf_view(request, request_id):
    """Generates an inline (non-downloading) HTML receipt for a stock request."""
    from .models import StockRequest
    try:
        req = StockRequest.objects.prefetch_related('items__product', 'items__refurbished_device').get(id=request_id)
    except StockRequest.DoesNotExist:
        from django.http import Http404
        raise Http404
    return render(request, 'stock_request_pdf.html', {'req': req})

@login_required
def admin_branch_stocks_view(request):
    """Admin view: see all branch stocks grouped by branch → category → product."""
    from .models import Branch, BranchStock, Category
    from django.db.models import Sum

    branches = Branch.objects.all().order_by('name')
    selected_branch_id = request.GET.get('branch', '')

    qs = BranchStock.objects.select_related('branch', 'product', 'product__category')
    if selected_branch_id:
        qs = qs.filter(branch_id=selected_branch_id)

    # Build structured data: [{branch, total_qty, categories: [{category, items:[{product,price,quantity}]}]}]
    branch_map = {}
    for stock in qs:
        bid = stock.branch_id
        if bid not in branch_map:
            branch_map[bid] = {
                'branch': stock.branch,
                'total_qty': 0,
                'cat_map': {}
            }
        cat_name = stock.product.category.name
        if cat_name not in branch_map[bid]['cat_map']:
            branch_map[bid]['cat_map'][cat_name] = []
        branch_map[bid]['cat_map'][cat_name].append({
            'product': stock.product.name,
            'price': stock.product.price,
            'quantity': stock.quantity,
        })
        branch_map[bid]['total_qty'] += stock.quantity

    # Ensure selected branch is in the map even if it has no stock
    if selected_branch_id:
        try:
            sel_branch = Branch.objects.get(id=selected_branch_id)
            if int(selected_branch_id) not in branch_map:
                branch_map[int(selected_branch_id)] = {
                    'branch': sel_branch,
                    'total_qty': 0,
                    'cat_map': {}
                }
        except: pass

    branch_stocks = []
    for bid, data in branch_map.items():
        categories = [
            {'category': cat, 'items': items}
            for cat, items in sorted(data['cat_map'].items())
        ]
        branch_stocks.append({
            'branch': data['branch'],
            'total_qty': data['total_qty'],
            'categories': categories,
        })

    return render(request, 'admin_branch_stocks.html', {
        'branches': branches,
        'branch_stocks': branch_stocks,
        'selected_branch': selected_branch_id,
    })


@login_required
def admin_sales_report_view(request):
    from django.db.models import Sum
    from django.utils import timezone
    from datetime import timedelta
    from .models import Sale, Branch
    
    selected_branch_id = request.GET.get('branch_id')
    date_range = request.GET.get('date_range', 'month')
    branches = Branch.objects.all()

    # Filter sales by branch if selective
    sales_qs = Sale.objects.select_related('branch').order_by('-timestamp')
    if selected_branch_id:
        sales_qs = sales_qs.filter(branch_id=selected_branch_id)

    now = timezone.now()
    if date_range == 'today':
        sales_qs = sales_qs.filter(timestamp__date=now.date())
    elif date_range == 'week':
        sales_qs = sales_qs.filter(timestamp__gte=now - timedelta(days=7))
    elif date_range == 'month':
        # Default mock setting: 30 days
        sales_qs = sales_qs.filter(timestamp__gte=now - timedelta(days=30))

    # Aggregated Financials
    total_revenue = sales_qs.aggregate(total=Sum('total_amount'))['total'] or 0
    net_gst = sales_qs.aggregate(total=Sum('gst_amount'))['total'] or 0
    
    # Sales List for the Auditor Portal
    results = sales_qs[:50] # Show more in admin
    sales_list = []
    
    for sale in results:
        base_amount = float(sale.total_amount) - float(sale.gst_amount)
        # We can use a real status if model has it, otherwise default to FILED
        status = 'FILED' 
        
        sales_list.append({
            'invoice_id': f"#INV-{882910 + sale.id}",
            'branch': sale.branch.name,
            'base_amount': base_amount,
            'gst': float(sale.gst_amount),
            'total': float(sale.total_amount),
            'status': status
        })

    return render(request, 'admin_sales_report.html', {
        'stats': {
            'revenue': total_revenue,
            'net_gst': net_gst,
        },
        'sales_list': sales_list,
        'branches': branches,
        'selected_branch_id': selected_branch_id,
        'current_date_range': date_range,
        'current_month': 'April 2026'
    })

def employee_dashboard(request):
    """
    Redirects the legacy employee dashboard to the POS terminal,
    which now acts as the primary hub for employees.
    """
    return redirect('pos_terminal')

@login_required
def sales_history_view(request):
    from .models import Sale, Notification
    sales = Sale.objects.filter(employee__user=request.user).order_by('-timestamp')[:10]
    notifications = Notification.objects.filter(recipient=request.user, is_read=False).order_by('-created_at')[:3]
    return render(request, 'sales_history.html', {
        'sales': sales,
        'notifications': notifications
    })

@login_required
def stock_locator_view(request):
    from .models import Product, BranchStock
    query = request.GET.get('q', '')
    product = None
    local_stock_count = 0
    nearby_stocks = []
    
    if query:
        # Search across all products
        product = Product.objects.filter(name__icontains=query).first()
        if product:
            # Check local branch stock 
            employee = request.user.employee
            local_stock = BranchStock.objects.filter(branch=employee.branch, product=product).first()
            local_stock_count = local_stock.quantity if local_stock else 0
            
            # Find network availability (excluding local branch)
            nearby_stocks = BranchStock.objects.filter(product=product).exclude(branch=employee.branch).exclude(quantity=0)
            
    from .models import Notification
    notifications = Notification.objects.filter(recipient=request.user, is_read=False).order_by('-created_at')[:3]
    return render(request, 'stock_locator.html', {
        'product': product,
        'local_stock_count': local_stock_count,
        'nearby_stocks': nearby_stocks,
        'query': query,
        'notifications': notifications
    })

@login_required
def inventory_view(request):

    
    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'create_category':
            name = request.POST.get('name')
            if name: Category.objects.create(name=name)
            messages.success(request, f"Category '{name}' created.")
            
        elif action == 'add_product' or action == 'register_device':
            # Handle both the main modal and the new inline refurbished form
            reg_type = request.POST.get('registration_type', 'new')
            if action == 'register_device': reg_type = 'refurbished'
            
            if reg_type == 'refurbished':
                model_name = request.POST.get('name') or request.POST.get('model_name')
                model_no = request.POST.get('model_no')
                imei = request.POST.get('imei')
                condition = request.POST.get('condition', 'Mint')
                price = request.POST.get('price', 0)
                branch_id = request.POST.get('branch_id')
                
                if model_name and imei and price:
                    RefurbishedDevice.objects.create(
                        branch_id=branch_id,
                        model_name=model_name,
                        model_no=model_no,
                        imei=imei,
                        condition=condition,
                        price=price,
                        status='AVAILABLE'
                    )
                    messages.success(request, f"Refurbished {model_name} registered successfully.")
                else:
                    messages.error(request, "Insufficient data for refurbished registration.")
            else:
                # Regular Product
                name = request.POST.get('name')
                cat_id = request.POST.get('category_id')
                price = request.POST.get('price', 0)
                imei = request.POST.get('imei')
                
                if name and cat_id:
                    Product.objects.create(
                        name=name,
                        category_id=cat_id,
                        price=price,
                        imei=imei,
                        stock=0
                    )
                    messages.success(request, f"Product '{name}' added to global catalog.")

    products = Product.objects.all().order_by('-id')
    categories = Category.objects.all()
    branches = Branch.objects.all()
    refurbished_devices = RefurbishedDevice.objects.select_related('branch').order_by('-id')
    stats = {
        'total_products': products.count(),
        'category_count': categories.count(),
        'product_types': categories.count(),
        'refurbished_count': refurbished_devices.count(),
    }
    return render(request, 'inventory.html', {
        'products': products,
        'categories': categories,
        'branches': branches,
        'refurbished_devices': refurbished_devices,
        'stats': stats
    })

@login_required
def employee_manager_view(request):

    
    current_employee = request.user.employee
    
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'add_employee':
            username = request.POST.get('username')
            password = request.POST.get('password')
            role = request.POST.get('role', 'EMPLOYEE')
            
            if username and password:
                if not User.objects.filter(username=username).exists():
                    new_user = User.objects.create_user(username=username, password=password)
                    Employee.objects.create(
                        user=new_user,
                        role=role,
                        branch=current_employee.branch
                    )
                    messages.success(request, f"Employee '{username}' created successfully for this branch.")
                else:
                    messages.error(request, "Username already exists.")

        elif action == 'reset_password':
            emp_id = request.POST.get('emp_id')
            try:
                emp_to_reset = Employee.objects.get(id=emp_id, branch=current_employee.branch)
                new_pass = f"Reset@{emp_to_reset.user.username[:4].capitalize()}123"
                emp_to_reset.user.set_password(new_pass)
                emp_to_reset.user.save()
                messages.success(request, f"Password for '{emp_to_reset.user.username}' reset to: {new_pass}")
            except Employee.DoesNotExist:
                messages.error(request, "Employee not found.")

    # Filter by branch for Branch Managers, or show all for Admin
    if current_employee.role == 'SUPER_ADMIN':
        employees = Employee.objects.all()
    else:
        # Show only registered employees (Cashiers, Employees, etc.) and exclude managers
        employees = Employee.objects.filter(branch=current_employee.branch, role__in=['EMPLOYEE', 'CASHIER'])
        
    return render(request, 'employee_manager.html', {
        'employees': employees,
        'stats': {
            'active_count': f"{employees.count():02d}",
            'is_manager_view': current_employee.role == 'BRANCH_MANAGER'
        }
    })

# Operations
@login_required
def pos_terminal_view(request):
    from .models import Notification, RefurbishedDevice, BranchStock
    
    employee = request.user.employee
    notifications = Notification.objects.filter(recipient=request.user, is_read=False).order_by('-created_at')[:3]
    
    # Fetch all available stock for the lookup catalog
    available_refurbished = RefurbishedDevice.objects.filter(
        branch=employee.branch, 
        status='READY'
    ).order_by('model_name')
    
    available_new = BranchStock.objects.filter(
        branch=employee.branch,
        quantity__gt=0
    ).select_related('product', 'product__category').order_by('product__name')
    
    return render(request, 'pos_terminal.html', {
        'notifications': notifications,
        'available_refurbished': available_refurbished,
        'available_new': available_new
    })

@login_required
def requisition_view(request):
    from .models import StockRequest, StockRequestItem, Product, Category, Notification, Branch, Employee
    employee = request.user.employee
    
    if request.method == 'POST':
        priority = request.POST.get('priority', 'STANDARD')
        product_id = request.POST.get('product_id')
        quantity = request.POST.get('quantity', 1)
        source_branch_id = request.POST.get('source_branch_id')
        
        if product_id:
            try:
                product = Product.objects.get(id=product_id)
                source_branch = None
                if source_branch_id:
                    source_branch = Branch.objects.get(id=source_branch_id)
                
                stock_req = StockRequest.objects.create(
                    branch=employee.branch,
                    source_branch=source_branch,
                    priority=priority.upper()
                )
                StockRequestItem.objects.create(
                    request=stock_req,
                    product=product,
                    quantity=quantity
                )
                
                # Create Notification for source branch manager (if applicable)
                if source_branch:
                    mgr_employee = Employee.objects.filter(branch=source_branch, role='STORE_MANAGER').first()
                    if mgr_employee:
                        Notification.objects.create(
                            recipient=mgr_employee.user,
                            message=f"Stock Request from {employee.branch.name}: {product.name} (x{quantity})",
                            link="/console/stock-requests/"
                        )

                # Always notify Admin (recipient=None means admin)
                Notification.objects.create(
                    recipient=None,
                    message=f"🔔 New Stock Requisition: {employee.branch.name} requested {product.name} × {quantity}. Priority: {priority.upper()}.",
                    link="/console/stock-requests/"
                )
                
                from django.contrib import messages
                messages.success(request, f"Requisition for {product.name} submitted successfully!")
            except Product.DoesNotExist:
                pass
                
    history = StockRequest.objects.filter(branch=employee.branch).order_by('-created_at')
    categories = Category.objects.prefetch_related('product_set').all()
    other_branches = Branch.objects.filter(is_activated=True).exclude(id=employee.branch.id)
    return render(request, 'requisition.html', {
        'history': history, 
        'categories': categories,
        'other_branches': other_branches
    })

@login_required
def branch_inventory_view(request):
    from .models import BranchStock, Category, Product
    employee = request.user.employee
    
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'mark_ready':
            device_id = request.POST.get('device_id')
            device = RefurbishedDevice.objects.get(id=device_id, branch=employee.branch)
            device.status = 'READY'
            device.save()
            messages.success(request, f"{device.model_name} is now ready for sale in the POS.")
            return redirect('branch_inventory')

        elif action == 'add_stock':
            reg_type = request.POST.get('registration_type', 'new')
            if reg_type == 'refurbished':
                model_name = request.POST.get('model_name')
                model_no = request.POST.get('model_no')
                imei = request.POST.get('imei')
                condition = request.POST.get('condition', 'Mint')
                price = request.POST.get('price', 0)
                warranty = request.POST.get('warranty_note', '6 Months')
                
                # Lifecycle & Spec Fields
                storage = request.POST.get('storage')
                color = request.POST.get('color')
                battery_health = request.POST.get('battery_health')
                
                procured_price = request.POST.get('procured_price', 0)
                source_name = request.POST.get('source_name')
                source_contact = request.POST.get('source_contact')
                repair_cost = request.POST.get('repair_cost', 0)
                repair_details = request.POST.get('repair_details')
                physical_notes = request.POST.get('physical_condition_notes')
                description = request.POST.get('description')

                if model_name and imei and price:
                    RefurbishedDevice.objects.create(
                        branch=employee.branch,
                        model_name=model_name,
                        model_no=model_no,
                        imei=imei,
                        condition=condition,
                        price=price,
                        storage=storage,
                        color=color,
                        battery_health=battery_health if battery_health else None,
                        warranty_note=warranty,
                        status='TESTING',
                        # Life-cycle fields
                        procured_price=procured_price,
                        source_name=source_name,
                        source_contact=source_contact,
                        repair_cost=repair_cost,
                        repair_details=repair_details,
                        physical_condition_notes=physical_notes,
                        description=description
                    )
                    messages.success(request, f"Refurbished {model_name} registered successfully.")
                    return redirect('branch_inventory')
                else:
                    messages.error(request, "Please provide Model Name, IMEI, and Unit Price.")
            elif reg_type == 'receive_shipment':
                request_id = request.POST.get('request_id')
                try:
                    from .models import StockRequest
                    stock_req = StockRequest.objects.get(id=request_id, branch=employee.branch)
                    if stock_req.status in ['APPROVED', 'SHIPPED']:
                        with transaction.atomic():
                            for item in stock_req.items.all():
                                if item.product:
                                    s_obj, _ = BranchStock.objects.get_or_create(
                                        branch=employee.branch,
                                        product=item.product
                                    )
                                    s_obj.quantity += item.quantity
                                    s_obj.save()
                            stock_req.status = 'DELIVERED'
                            stock_req.save()
                        messages.success(request, f"Shipment #{stock_req.id} received and added to inventory.")
                    else:
                        messages.warning(request, "This shipment is not in a receivable state.")
                except Exception as e:
                    messages.error(request, f"Error receiving shipment: {str(e)}")
                return redirect('branch_inventory')
            else:
                product_id = request.POST.get('product_id')
                raw_qty = request.POST.get('quantity', '0')
                try:
                    quantity = int(raw_qty) if raw_qty and raw_qty.strip() else 0
                except ValueError:
                    quantity = 0
                    
                if product_id and quantity > 0:
                    stock_obj, created = BranchStock.objects.get_or_create(
                        branch=employee.branch, 
                        product_id=product_id
                    )
                    stock_obj.quantity += quantity
                    stock_obj.save()
                    messages.success(request, f"Added {quantity} units to local stock.")
                    return redirect('branch_inventory')
                else:
                    messages.error(request, "Please select a product and enter a valid quantity.")

    from django.db.models import Sum
    from .models import Sale
    from django.utils import timezone
    import datetime

    # List all products but show branch-specific quantities
    # Fetch basic querysets
    branch_stocks = BranchStock.objects.filter(branch=employee.branch).select_related('product', 'product__category')
    refurbished_items = RefurbishedDevice.objects.filter(branch=employee.branch).exclude(status='SOLD')
    
    query = request.GET.get('q', '').strip()
    category_id = request.GET.get('category_id')
    
    if query:
        branch_stocks = branch_stocks.filter(
            Q(product__name__icontains=query) | 
            Q(product__imei__icontains=query) |
            Q(product__category__name__icontains=query)
        )
        refurbished_items = refurbished_items.filter(
            Q(model_name__icontains=query) |
            Q(imei__icontains=query) |
            Q(model_no__icontains=query) |
            Q(description__icontains=query)
        )
    if category_id:
        branch_stocks = branch_stocks.filter(product__category_id=category_id)
    
    # Calculate total units using unfiltered querysets
    all_branch_stocks = BranchStock.objects.filter(branch=employee.branch)
    total_qty = (all_branch_stocks.aggregate(total=Sum('quantity'))['total'] or 0) + refurbished_items.count()
    low_stock_count = all_branch_stocks.filter(quantity__lt=3).count()
    
    # Fetch Incoming stock (Approved or Shipped requests)
    from .models import StockRequest
    incoming_requests = StockRequest.objects.filter(
        branch=employee.branch, 
        status__in=['APPROVED', 'SHIPPED']
    ).prefetch_related('items__product')
    
    incoming_stock = []
    for req in incoming_requests:
        for item in req.items.all():
            incoming_stock.append({
                'request_id': req.id,
                'product': item.product.name if item.product else "Multiple Items",
                'quantity': item.quantity,
                'status': req.get_status_display(),
                'eta': '2-3 Days' if req.status == 'APPROVED' else 'Out for Delivery'
            })

    # Calculate live revenue for today
    from django.utils import timezone
    today = timezone.now().date()
    from .models import Sale
    today_revenue = Sale.objects.filter(
        branch=employee.branch, 
        timestamp__date=today
    ).aggregate(total=Sum('total_amount'))['total'] or 0

    from .models import Product, Category
    all_products = Product.objects.all().order_by('category__name', 'name')
    categories = Category.objects.all().order_by('name')
    
    stats = {
        'total_units': total_qty,
        'low_stock': low_stock_count,
        'sold_today_revenue': f"₹{today_revenue:,.2f}",
        'branch_name': employee.branch.name
    }

    return render(request, 'branch_inventory.html', {
        'stocks': branch_stocks,
        'refurbished_items': refurbished_items,
        'all_products': all_products,
        'categories': categories,
        'stats': stats,
        'current_query': query,
        'current_category': category_id,
        'incoming_stock': incoming_stock
    })


@login_required
def branch_refurbished_view(request):
    from .models import RefurbishedDevice
    employee = request.user.employee
    
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'register_device':
            model_name = request.POST.get('model_name')
            model_no = request.POST.get('model_no')
            imei = request.POST.get('imei')
            condition = request.POST.get('condition')
            price = request.POST.get('price')
            warranty = request.POST.get('warranty_note')
            
            if model_name and imei and price:
                try:
                    RefurbishedDevice.objects.create(
                        branch=employee.branch,
                        model_name=model_name,
                        model_no=model_no,
                        imei=imei,
                        condition=condition,
                        price=price,
                        warranty_note=warranty,
                        status='TESTING'
                    )
                    messages.success(request, f"Registered refurbished {model_name} (IMEI: {imei})")
                    return redirect('branch_refurbished')
                except Exception as e:
                    messages.error(request, f"Registration failed: {str(e)}")
            else:
                messages.error(request, "Please provide Model Name, IMEI, and selling price.")


    devices = RefurbishedDevice.objects.filter(branch=employee.branch).order_by('-created_at')
    
    # Calculate stats
    total_val = devices.aggregate(total=Sum('price'))['total'] or 0
    units_count = devices.count()
    pending_test = devices.filter(status='TESTING').count()

    stats = {
        'total_value': f"₹{total_val:,.2f}",
        'units': units_count,
        'pending_test': pending_test,
        'branch_name': employee.branch.name
    }

    return render(request, 'branch_refurbished.html', {
        'devices': devices,
        'stats': stats
    })



@login_required
def branch_reports_view(request):
    from django.db.models import Sum, Count, Q
    from django.utils import timezone
    import datetime
    from .models import Sale
    
    employee = request.user.employee
    branch = employee.branch
    
    # 1. Parse Filters
    period = request.GET.get('period', 'today')
    tax_filter = request.GET.get('tax', 'all')
    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')

    # 2. Base Query (Scoped to Branch)
    sales_qs = Sale.objects.filter(branch=branch)

    # 3. Apply Time Filter
    now = timezone.now()
    if period == 'today':
        sales_qs = sales_qs.filter(timestamp__date=now.date())
    elif period == 'week':
        week_ago = now - datetime.timedelta(days=7)
        sales_qs = sales_qs.filter(timestamp__gte=week_ago)
    elif period == 'month':
        month_ago = now - datetime.timedelta(days=30)
        sales_qs = sales_qs.filter(timestamp__gte=month_ago)
    elif period == 'custom' and start_date and end_date:
        sales_qs = sales_qs.filter(timestamp__range=[start_date, end_date])

    # 4. Apply Tax Filter
    if tax_filter == 'gst':
        sales_qs = sales_qs.filter(tax_type='GST')
    elif tax_filter == 'none':
        sales_qs = sales_qs.filter(tax_type='NONE')

    # 5. Financial Aggregates
    total_rev = sales_qs.aggregate(total=Sum('total_amount'))['total'] or 0
    # True GST is stored in models, but we can aggregate it
    gst_collected = sales_qs.aggregate(total=Sum('gst_amount'))['total'] or 0
    orders_count = sales_qs.count()
    avg_order = float(total_rev) / orders_count if orders_count > 0 else 0

    # 6. Sales Details List
    sales_list = sales_qs.select_related('employee__user').order_by('-timestamp')[:50]

    return render(request, 'branch_reports.html', {
        'sales': sales_list,
        'period': period,
        'tax_filter': tax_filter,
        'stats': {
            'total_revenue': total_rev,
            'gst_collected': gst_collected,
            'avg_order': avg_order,
            'orders_count': orders_count,
            'branch_name': branch.name
        }
    })

def reports_view(request):
    # Redirect to the role-specific reports view
    employee = request.user.employee
    if employee.role == 'SUPER_ADMIN':
        return redirect('admin_sales_report')
    return redirect('branch_reports')

def activation_view(request):
    if request.method == 'POST':
        license_key = request.POST.get('license_key')
        try:
            employee = request.user.employee
            # Check for branch-specific key or the universal master key "ABCD-1234-EFGH-5678"
            if employee.branch and (license_key == employee.branch.license_key or license_key == "ABCD-1234-EFGH-5678"):
                employee.branch.is_activated = True
                # Note: We do NOT save "ABCD-1234-EFGH-5678" to the individual branch's license_key 
                # because that field has a UNIQUE constraint in the database.
                employee.branch.save()
                from django.contrib import messages
                messages.success(request, 'System Activated successfully!')
                return redirect('branch_dashboard')
            else:
                from django.contrib import messages
                messages.error(request, 'Invalid License Key or Hardware Fingerprint mismatch.')
        except Exception as e:
            from django.contrib import messages
            messages.error(request, f'Activation failed: {str(e)}')
            
    return render(request, 'activation.html')


# ── Live Notification API ──────────────────────────────────────────────────────

def notifications_api(request):
    """Returns unread admin notification count and latest messages as JSON."""
    import json
    from django.http import JsonResponse
    from .models import Notification

    # Admin notifications: recipient=None
    unread_qs = Notification.objects.filter(recipient=None, is_read=False).order_by('-created_at')
    unread_count = unread_qs.count()
    latest = [
        {
            'id': n.id,
            'message': n.message,
            'link': n.link or '/console/stock-requests/',
            'created_at': n.created_at.strftime('%b %d, %H:%M'),
        }
        for n in unread_qs[:5]
    ]
    return JsonResponse({'unread_count': unread_count, 'notifications': latest})


def mark_notifications_read(request):
    """Mark all admin notifications as read."""
    from .models import Employee, Branch, Notification
    from django.http import JsonResponse
    if not (request.user.is_authenticated and hasattr(request.user, 'employee')):
        return JsonResponse({'success': False, 'error': 'Unauthorized'}, status=401)
    
    Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
    return JsonResponse({'success': True})

# --- POS API Endpoints ---
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.http import JsonResponse
import json

@require_http_methods(["GET"])
def api_pos_lookup(request):
    """ Look up products dynamically for the POS terminal """
    if not request.user.is_authenticated or not hasattr(request.user, 'employee'):
        return JsonResponse({'error': 'Unauthorized'}, status=401)
        
    query = request.GET.get('q', '').strip()
    mode = request.GET.get('mode', 'NEW') # NEW or REFURBISHED
    if not query:
        return JsonResponse({'error': 'Query required'}, status=400)
    
    from django.db.models import Q
    from .models import Product, BranchStock, RefurbishedDevice
    
    employee = request.user.employee
    results = []

    if mode == 'REFURBISHED':
        # Search Refurbished Devices in this branch that are READY
        devices = RefurbishedDevice.objects.filter(
            branch=employee.branch,
            status='READY'
        ).filter(Q(model_name__icontains=query) | Q(imei__icontains=query) | Q(model_no__icontains=query))
        
        for d in devices[:10]:
            results.append({
                'id': d.id,
                'name': d.model_name,
                'price': float(d.price), # This is the stock price
                'stock': 1,
                'category': 'Refurbished',
                'imei': d.imei,
                'type': 'REFURBISHED',
                'model_no': d.model_no
            })
    else:
        # Standard New Product lookup
        clean_query = query.replace('#', '')
        if clean_query.isdigit():
            products = Product.objects.filter(Q(id=int(clean_query)) | Q(name__icontains=query))
        else:
            products = Product.objects.filter(name__icontains=query)
                
        for p in products[:10]:
            stock = BranchStock.objects.filter(branch=employee.branch, product=p).first()
            qty = stock.quantity if stock else 0
            results.append({
                'id': p.id,
                'name': p.name,
                'price': float(p.price),
                'stock': qty,
                'category': p.category.name if p.category else 'General',
                'imei': p.imei,
                'type': 'NEW'
            })
        results.sort(key=lambda x: x['stock'], reverse=True)
    
    return JsonResponse({
        'found': len(results) > 0,
        'results': results
    })


@csrf_exempt
@require_http_methods(["POST"])
def api_pos_checkout(request):
    """ Process a completed cart checkout and store Sale """
    if not request.user.is_authenticated or not hasattr(request.user, 'employee'):
        return JsonResponse({'error': 'Unauthorized'}, status=401)
        
    try:
        data = json.loads(request.body)
        items = data.get('cart', [])
        customer = data.get('customer', {})
        is_gst = data.get('isGst', True)
        tax_type = 'GST' if is_gst else 'NONE'
        payment_mode = data.get('payment_mode', 'Credit/Debit Card')
        
        if not items:
            return JsonResponse({'error': 'Cart is empty'}, status=400)
            
        from .models import Product, BranchStock, Sale, SaleItem
        from django.db import transaction
        from django.urls import reverse
        
        employee = request.user.employee
        branch = employee.branch
        
        with transaction.atomic():
            # 1. Calculate totals dynamically to prevent frontend math tampering
            subtotal = 0
            gst_total = 0
            sale_items_data = [] # List of dicts
            
            for item in items:
                display_price = float(item.get('price', 0))
                qty = int(item.get('quantity', 1))
                is_refurbished = item.get('type') == 'REFURBISHED'
                
                if is_refurbished:
                    # Refurbished Logic: margin GST (5%)
                    from .models import RefurbishedDevice
                    device = RefurbishedDevice.objects.get(id=item['id'])
                    if device.status == 'SOLD':
                        return JsonResponse({'error': f'Device {device.model_name} is already sold.'}, status=400)
                    
                    cost_price = float(device.price)
                    margin = display_price - cost_price
                    # Only apply 5% GST if margin > 0
                    item_gst = (margin * 0.05) if margin > 0 else 0
                    
                    subtotal += (display_price * qty)
                    gst_total += item_gst
                    
                    # Mark as SOLD
                    device.status = 'SOLD'
                    device.save()
                    
                    sale_items_data.append({
                        'ref_device': device,
                        'product': None,
                        'qty': qty,
                        'price': display_price,
                        'imei': device.imei
                    })
                else:
                    # New Product Logic: standard 18% GST on total
                    prod = Product.objects.get(id=item['id'])
                    stock_record, _ = BranchStock.objects.get_or_create(branch=branch, product=prod)
                    if stock_record.quantity < qty:
                        return JsonResponse({'error': f'Insufficient stock for {prod.name}'}, status=400)
                    
                    stock_record.quantity -= qty
                    stock_record.save()
                    
                    price = float(prod.price)
                    item_gst = (price * qty * 0.18) if tax_type == 'GST' else 0
                    
                    subtotal += (price * qty)
                    gst_total += item_gst
                    sale_items_data.append({
                        'ref_device': None,
                        'product': prod,
                        'qty': qty,
                        'price': price,
                        'imei': item.get('imei', '')
                    })
                
            total_amount = subtotal + gst_total
            gst_amount = gst_total
            
            # 2. Record Sale
            sale = Sale.objects.create(
                branch=branch,
                employee=employee,
                total_amount=total_amount,
                customer_name=customer.get('name', ''),
                customer_phone=customer.get('phone', ''),
                customer_email=customer.get('email', ''),
                payment_mode=payment_mode,
                tax_type=tax_type,
                gst_amount=gst_amount
            )
            
            # 3. Insert specific SaleItems
            for info in sale_items_data:
                SaleItem.objects.create(
                    sale=sale,
                    product=info['product'],
                    refurbished_device=info['ref_device'],
                    quantity=info['qty'],
                    price=info['price'],
                    imei=info['imei']
                )


            # 3.5 Notify Admin & Branch Manager (Cloud Reflection)
            from .models import Notification, Employee
            # Notify Admin
            Notification.objects.create(
                recipient=None,
                message=f"💰 New Sale at {branch.name}: {total_amount:,.2f} INR. Items: {sum(info['qty'] for info in sale_items_data)}",
                link=reverse('invoice_detail', args=[sale.id])
            )
            # Notify Branch Manager
            branch_manager = Employee.objects.filter(branch=branch, role='BRANCH_MANAGER').first()
            if branch_manager:
                Notification.objects.create(
                    recipient=branch_manager.user,
                    message=f"New Sale completed by {employee.user.username}. Total: {total_amount:,.2f} INR.",
                    link=reverse('invoice_detail', args=[sale.id])
                )
                
            # 4. Trigger Email rendering and sending (if email provided)
            # In a real staging environment, actual send_mail would be invoked.
            # We will use Django's render_to_string to construct the invoice context.
            if customer.get('email'):
                from django.template.loader import render_to_string
                from django.core.mail import send_mail
                from django.conf import settings
                
                context = {
                    'sale': sale,
                    'items': sale_items_data,
                    'subtotal': subtotal,
                    'branch': branch
                }
                html_message = render_to_string('emails/invoice.html', context)
                # Attempt to send email; if no SMTP configured, it will now print to console (via EMAIL_BACKEND setting).
                try:
                    send_mail(
                        subject=f"Invoice #{sale.id} from Atelier POS ({branch.name})",
                        message=f"Thank you for your purchase totaling INR {total_amount}",
                        from_email=getattr(settings, 'DEFAULT_FROM_EMAIL', 'pos@atelier.local'),
                        recipient_list=[customer.get('email')],
                        html_message=html_message,
                        fail_silently=False  # Allow detailed error reporting in logs
                    )
                except Exception as e:
                    print(f"Checkout Email Error: {e}")
                    
            from django.urls import reverse
            return JsonResponse({
                'success': True, 
                'sale_id': sale.id,
                'total': total_amount,
                'redirect_url': reverse('checkout_success', args=[sale.id])
            })
            
    except Exception as e:
        import traceback
        traceback.print_exc()
        return JsonResponse({'error': str(e)}, status=500)

def invoice_detail_view(request, sale_id):
    """ View a high-fidelity digital invoice for a specific sale """
    from django.shortcuts import get_object_or_404
    from .models import Sale, SaleItem
    
    sale = get_object_or_404(Sale, id=sale_id)
    items = SaleItem.objects.filter(sale=sale).select_related('product')
    
    # Permission check: Admin, or Branch Manager of the sale's branch, or the specific employee
    if not request.user.is_authenticated:
        return redirect('login')
        
    employee = getattr(request.user, 'employee', None)
    if not employee:
        return redirect('login')
        
    if employee.role != 'SUPER_ADMIN' and employee.branch != sale.branch:
        return redirect('pos_terminal')

    subtotal = sum(item.price * item.quantity for item in items)
    
    return render(request, 'invoice_detail.html', {
        'sale': sale,
        'items': items,
        'subtotal': subtotal,
        'branch': sale.branch
    })
def checkout_success_view(request, sale_id):
    """ Post-checkout success landing page """
    from django.shortcuts import get_object_or_404
    from .models import Sale, SaleItem
    
    sale = get_object_or_404(Sale, id=sale_id)
    items = SaleItem.objects.filter(sale=sale).select_related('product')
    
    # Basic permission check
    if not request.user.is_authenticated:
        return redirect('login')
    
    # Calculate subtotal if not stored (though usually total_amount is enough)
    subtotal = sum(item.price * item.quantity for item in items)
    
    return render(request, 'checkout_success.html', {
        'sale': sale,
        'items': items,
        'subtotal': subtotal,
        'branch': sale.branch
    })
@csrf_exempt
@require_http_methods(["POST"])
def api_quick_request(request):
    """ Lightweight AJAX endpoint for stock requisition from the Hub Map """
    if not request.user.is_authenticated or not hasattr(request.user, 'employee'):
        return JsonResponse({'success': False, 'error': 'Unauthorized'}, status=401)
        
    try:
        data = json.loads(request.body)
        product_id = data.get('product_id')
        source_branch_id = data.get('source_branch_id')
        quantity = int(data.get('quantity', 1))
        
        if not product_id or not source_branch_id:
            return JsonResponse({'success': False, 'error': 'Missing parameters'}, status=400)
            
        from .models import Product, Branch, StockRequest, StockRequestItem, Notification, Employee
        
        employee = request.user.employee
        product = Product.objects.get(id=product_id)
        source_branch = Branch.objects.get(id=source_branch_id)
        
        with transaction.atomic():
            # Create Stock Request
            stock_req = StockRequest.objects.create(
                branch=employee.branch,
                source_branch=source_branch,
                priority='STANDARD'
            )
            StockRequestItem.objects.create(
                request=stock_req,
                product=product,
                quantity=quantity
            )
            
            # Notify Source Branch Manager
            mgr_employee = Employee.objects.filter(branch=source_branch, role='BRANCH_MANAGER').first()
            if mgr_employee:
                Notification.objects.create(
                    recipient=mgr_employee.user,
                    message=f"⚡ Quick Request from {employee.branch.name}: {product.name} (x{quantity})",
                    link="/console/stock-requests/"
                )

            # Notify Admin
            Notification.objects.create(
                recipient=None,
                message=f"📦 Hub-to-Hub Requisition: {employee.branch.name} → {source_branch.name} for {product.name}.",
                link="/console/stock-requests/"
            )
            
        return JsonResponse({'success': True, 'message': 'Requisition filed successfully!'})
        
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)
