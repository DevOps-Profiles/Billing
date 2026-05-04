import uuid
from django.db import models
from django.contrib.auth.models import User

class Branch(models.Model):
    """
    Represents a client's shop in a multi-tenant setup.
    Using UUID for security to prevent sequential ID guessing.
    """
    STATUS_CHOICES = (
        ('active', 'Active'),
        ('inactive', 'Inactive'),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    contact_info = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='active')
    
    # Advanced tracking
    daily_target = models.DecimalField(max_digits=12, decimal_places=2, default=50000.00)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    is_activated = models.BooleanField(default=False)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name_plural = "Branches"

class License(models.Model):
    """
    Subscription and identification details for a specific branch.
    Linked 1-to-1 to ensure each branch has exactly one license record.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    branch = models.OneToOneField(Branch, on_delete=models.CASCADE, related_name='license')
    license_key = models.CharField(max_length=255, unique=True, db_index=True)
    mac_address = models.CharField(max_length=100, blank=True, null=True, help_text="Populated upon client activation")
    valid_until = models.DateField()
    is_active = models.BooleanField(default=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"License for {self.branch.name} ({self.license_key[:8]}...)"

class Category(models.Model):
    """
    Groups products and services for better organization.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, null=True)
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name='categories', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        prefix = f"[{self.branch.name}] " if self.branch else "[Global] "
        return f"{prefix}{self.name}"

    class Meta:
        verbose_name_plural = "Categories"

class Product(models.Model):
    """
    Represents an item in the inventory, can be either a physical product or a service.
    """
    TYPE_CHOICES = (
        ('product', 'Physical Product'),
        ('service', 'Service'),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    sku = models.CharField(max_length=100, unique=True, db_index=True)
    product_type = models.CharField(max_length=10, choices=TYPE_CHOICES, default='product')
    description = models.TextField(blank=True, null=True)
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='products')
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name='products', null=True, blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    stock_quantity = models.IntegerField(default=0, help_text="Set to 0 for services")
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        prefix = f"[{self.branch.name}] " if self.branch else "[Global] "
        return f"{prefix}{self.name} ({self.get_product_type_display()})"

class BranchAdminAccount(models.Model):
    """
    Links a standard Django User to a specific Branch.
    This user will have administrative privileges for that branch.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='branch_admin')
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name='admins')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username} - {self.branch.name}"

    class Meta:
        verbose_name = "Branch Admin Account"
        verbose_name_plural = "Branch Admin Accounts"

class RefurbishedDevice(models.Model):
    """
    Individual lifecycle tracking for pre-owned devices.
    """
    STATUS_CHOICES = [
        ('READY', 'Ready for sale'),
        ('TESTING', 'In testing'),
        ('FAILED', 'QC Failed'),
        ('SOLD', 'Sold'),
    ]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name='refurbished_devices')
    model_name = models.CharField(max_length=255)
    model_no = models.CharField(max_length=100, blank=True, null=True)
    imei = models.CharField(max_length=100, unique=True)
    condition = models.CharField(max_length=100, blank=True, null=True, default='Mint')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='TESTING')
    
    # Financials
    procured_price = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    price = models.DecimalField(max_digits=12, decimal_places=2, help_text="Selling price")
    repair_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    
    # Specs
    storage = models.CharField(max_length=50, null=True, blank=True)
    color = models.CharField(max_length=50, null=True, blank=True)
    battery_health = models.IntegerField(null=True, blank=True)
    warranty_note = models.TextField(null=True, blank=True)
    
    # Sources
    source_name = models.CharField(max_length=255, null=True, blank=True)
    source_contact = models.CharField(max_length=100, null=True, blank=True)
    
    description = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.model_name} ({self.imei})"

class StockRequest(models.Model):
    """
    Represents a formal request for stock from a branch to the main warehouse.
    """
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('delivered', 'Delivered'),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name='stock_requests')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Request {self.id.hex[:8]} from {self.branch.name}"

class StockRequestItem(models.Model):
    """
    Individual product line within a stock request.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    request = models.ForeignKey(StockRequest, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, null=True, blank=True)
    refurbished_device = models.ForeignKey(RefurbishedDevice, on_delete=models.SET_NULL, null=True, blank=True)
    quantity = models.PositiveIntegerField(default=1)

    def __str__(self):
        name = self.product.name if self.product else self.refurbished_device.model_name
        return f"{self.quantity} x {name}"

class StockItem(models.Model):
    """
    Tracks individual physical units of a product, specifically for serial-number / IMEI tracking.
    """
    STATUS_CHOICES = (
        ('IN_STOCK', 'In Stock'),
        ('SOLD', 'Sold'),
        ('RETURNED', 'Returned'),
        ('REPAIR', 'In Repair'),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='items')
    imei_no = models.CharField(max_length=100, unique=True, db_index=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='IN_STOCK')
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name='stock_items', null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.product.name} - {self.imei_no}"

class EmployeeAccount(models.Model):
    """
    Links a standard Django User to a specific Branch as an employee.
    """
    ROLE_CHOICES = (
        ('manager', 'Branch Manager'),
        ('sales', 'Sales Associate'),
        ('technician', 'Technician'),
    )
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='tenant_employee')
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name='employees')
    job_title = models.CharField(max_length=20, choices=ROLE_CHOICES, default='sales')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username} ({self.get_job_title_display()}) - {self.branch.name}"

class Sale(models.Model):
    """
    Records a completed transaction at a branch.
    """
    PAYMENT_CHOICES = (
        ('CASH', 'Cash'),
        ('CARD', 'Card'),
        ('UPI', 'UPI'),
    )
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name='sales')
    employee = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='sales_processed')
    invoice_no = models.CharField(max_length=50, unique=True)
    customer_name = models.CharField(max_length=255, default='Walk-in Customer')
    customer_phone = models.CharField(max_length=20, null=True, blank=True)
    customer_email = models.EmailField(blank=True, null=True)
    payment_mode = models.CharField(max_length=20, choices=PAYMENT_CHOICES, default='CASH')
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    is_gst = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Sale {self.invoice_no} ({self.branch.name})"

class SaleItem(models.Model):
    """
    Link individual units to a sale. Supports both New and Refurbished hardware.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sale = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name='items')
    stock_item = models.OneToOneField(StockItem, on_delete=models.PROTECT, null=True, blank=True)
    refurbished_device = models.OneToOneField(RefurbishedDevice, on_delete=models.PROTECT, null=True, blank=True)
    price_at_sale = models.DecimalField(max_digits=12, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)

    def __str__(self):
        name = self.stock_item.imei_no if self.stock_item else self.refurbished_device.imei
        return f"{name} in Sale {self.sale.invoice_no}"

class Notification(models.Model):
    """
    System notifications for branch managers and admins.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name='notifications', null=True, blank=True)
    title = models.CharField(max_length=255)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} - {self.branch.name if self.branch else 'Global'}"

class GlobalAdminAccount(models.Model):
    """
    Links a standard Django User as a global administrator.
    Can be differentiated from superusers by custom flags.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='global_admin')
    can_generate_keys = models.BooleanField(default=False)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username} (Global Admin)"

    class Meta:
        verbose_name = "Global Admin Account"
        verbose_name_plural = "Global Admin Accounts"

