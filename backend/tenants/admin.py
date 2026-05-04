from django.contrib import admin
from .models import Branch, License, Category, Product, BranchAdminAccount, StockItem, EmployeeAccount, Sale, Notification
from .utils import generate_license_key

class LicenseInline(admin.StackedInline):
    model = License
    extra = 0
    can_delete = False
    fields = ('license_key', 'mac_address', 'valid_until', 'is_active')
    readonly_fields = ('mac_address',) # Security: MAC address should typically be read-only in admin

    def get_formset(self, request, obj=None, **kwargs):
        """
        Auto-generate a license key if one doesn't exist yet for new licenses.
        """
        formset = super().get_formset(request, obj, **kwargs)
        return formset

@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ('name', 'id', 'status', 'get_license_key', 'get_mac_address', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('name', 'id', 'license__license_key', 'license__mac_address')
    inlines = [LicenseInline]
    
    # Using UUIDs for security: ensure IDs are visible but read-only
    readonly_fields = ('id', 'created_at', 'updated_at')

    def get_license_key(self, obj):
        return obj.license.license_key if hasattr(obj, 'license') else "No License"
    get_license_key.short_description = "License Key"

    def get_mac_address(self, obj):
        return obj.license.mac_address if hasattr(obj, 'license') else "N/A"
    get_mac_address.short_description = "MAC Address"

@admin.register(License)
class LicenseAdmin(admin.ModelAdmin):
    list_display = ('license_key', 'branch', 'mac_address', 'valid_until', 'is_active')
    list_filter = ('is_active', 'valid_until')
    search_fields = ('license_key', 'mac_address', 'branch__name')
    readonly_fields = ('id', 'mac_address', 'created_at', 'updated_at')

    def save_model(self, request, obj, form, change):
        """
        Security best practice: Generate a key if it's missing during creation.
        """                          
        if not obj.license_key:
            obj.license_key = generate_license_key()
        super().save_model(request, obj, form, change)
@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'id')

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'sku', 'price', 'category')
    list_filter = ('category', 'product_type')

@admin.register(BranchAdminAccount)
class BranchAdminAccountAdmin(admin.ModelAdmin):
    list_display = ('user', 'branch')

@admin.register(EmployeeAccount)
class EmployeeAccountAdmin(admin.ModelAdmin):
    list_display = ('user', 'branch', 'job_title')

@admin.register(StockItem)
class StockItemAdmin(admin.ModelAdmin):
    list_display = ('product', 'imei_no', 'status', 'branch')
    list_filter = ('status', 'branch')
    search_fields = ('imei_no',)

@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = ('invoice_no', 'branch', 'customer_name', 'total_amount', 'created_at')

@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('title', 'branch', 'is_read', 'created_at')
