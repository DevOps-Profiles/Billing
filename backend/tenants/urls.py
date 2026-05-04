from django.urls import path
from . import views, api_views

app_name = 'tenants'

urlpatterns = [
    path('', views.login_view, name='login'),
    path('dashboard/', views.dashboard_view, name='dashboard'),
    path('branches/', views.branch_manage_view, name='branch_manage'),
    path('branches/delete/<uuid:branch_id>/', views.branch_delete_view, name='branch_delete'),
    path('branches/edit/<uuid:branch_id>/', views.branch_edit_view, name='branch_edit'),
    path('branch-admin/create/', views.branch_admin_create_view, name='branch_admin_create'),
    path('global-admin/create/', views.global_admin_create_view, name='global_admin_create'),
    path('license/generate/', views.license_gen_view, name='license_generate'),
    path('inventory/', views.inventory_view, name='inventory'),
    path('inventory/delete/<str:item_type>/<uuid:item_id>/', views.inventory_item_delete_view, name='inventory_item_delete'),
    path('inventory/edit/<str:item_type>/<uuid:item_id>/', views.inventory_item_edit_view, name='inventory_item_edit'),
    path('stock-requests/', views.stock_request_view, name='stock_requests'),
    path('stock-requests/<uuid:request_id>/pdf/', views.stock_request_pdf_view, name='stock_request_pdf'),
    path('sales-report/', views.sales_report_view, name='sales_report'),
    path('logout/', views.logout_view, name='logout'),
    
    # API Endpoints
    path('api/v1/login/', api_views.api_login, name='api_login'),
    path('api/v1/logout/', api_views.api_logout, name='api_logout'),
    path('api/v1/dashboard/stats/', api_views.api_dashboard_stats, name='api_dashboard_stats'),
    path('api/v1/pos/inventory/', api_views.api_pos_inventory, name='api_pos_inventory'),
    path('api/v1/pos/scan/', api_views.api_scan_barcode, name='api_scan_barcode'),
    path('api/v1/pos/checkout/', api_views.api_process_checkout, name='api_process_checkout'),
    path('api/v1/inventory/', api_views.api_get_inventory, name='api_get_inventory'),
    path('api/v1/inventory/category/create/', api_views.api_create_category, name='api_create_category'),
    path('api/v1/inventory/product/create/', api_views.api_create_product, name='api_create_product'),
    path('api/v1/inventory/stock/add/', api_views.api_add_stock_unit, name='api_add_stock_unit'),
    path('api/v1/users/', api_views.api_get_users, name='api_get_users'),
    path('api/v1/users/create/', api_views.api_create_user, name='api_create_user'),
    path('api/v1/notifications/', api_views.api_get_notifications, name='api_get_notifications'),
    path('api/v1/verify-license/', api_views.api_verify_license, name='api_verify_license'),
    path('api/v1/stock-requests/', api_views.api_get_stock_requests, name='api_get_stock_requests'),
    path('api/v1/stock-requests/submit/', api_views.api_submit_stock_request, name='api_submit_stock_request'),
    path('api/v1/reports/sales/', api_views.api_sales_report, name='api_sales_report'),

    # Branch Views
    path('branch-login/', views.branch_login_view, name='branch_login'),
    path('branch-dashboard/', views.branch_dashboard_view, name='branch_dashboard'),
    path('verify-station/', views.verify_station_view, name='verify_station'),
    
    # Migrated Terminal & Asset Views
    path('pos/', views.pos_terminal_view, name='pos_terminal'),
    path('api/pos/lookup/', views.api_pos_lookup, name='api_pos_lookup'),
    path('api/pos/checkout/', views.api_pos_checkout, name='api_pos_checkout'),
    path('invoices/<uuid:sale_id>/', views.invoice_detail_view, name='invoice_detail'),
    path('inventory/refurbished/', views.refurbished_management_view, name='refurbished_manage'),
    path('staff/', views.staff_management_view, name='staff_manage'),
]
