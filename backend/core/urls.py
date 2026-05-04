from django.urls import path
from . import views

urlpatterns = [
    path('', views.login_view, name='login'),
    path('console/dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('branch/', views.branch_dashboard, name='branch_dashboard'),
    path('employee/', views.employee_dashboard, name='employee_dashboard'),
    path('inventory/', views.inventory_view, name='inventory'),
    path('employees/', views.employee_manager_view, name='employee_manager'),
    path('pos/', views.pos_terminal_view, name='pos_terminal'),
    path('requisition/', views.requisition_view, name='requisition'),
    path('reports/', views.reports_view, name='reports'),
    path('activation/', views.activation_view, name='activation'),
    path('console/branches/', views.branch_management_view, name='branch_management'),
    path('console/stock-requests/', views.admin_stock_requests_view, name='admin_stock_requests'),
    path('console/branch-stocks/', views.admin_branch_stocks_view, name='admin_branch_stocks'),
    path('console/sales-report/', views.admin_sales_report_view, name='admin_sales_report'),
    path('branch/inventory/', views.branch_inventory_view, name='branch_inventory'),
    path('branch/reports/', views.branch_reports_view, name='branch_reports'),
    path('console/refurbished/', views.admin_refurbished_view, name='admin_refurbished'),
    path('branch/refurbished/', views.branch_refurbished_view, name='branch_refurbished'),

    path('employee/sales-history/', views.sales_history_view, name='sales_history'),
    path('employee/inventory-lookup/', views.stock_locator_view, name='stock_locator'),
    path('api/notifications/', views.notifications_api, name='notifications_api'),
    path('api/notifications/mark-read/', views.mark_notifications_read, name='mark_notifications_read'),
    path('api/pos/lookup/', views.api_pos_lookup, name='api_pos_lookup'),
    path('api/pos/checkout/', views.api_pos_checkout, name='api_pos_checkout'),
    path('api/pos/quick-request/', views.api_quick_request, name='api_quick_request'),
    path('pos/success/<int:sale_id>/', views.checkout_success_view, name='checkout_success'),
    path('invoice/<int:sale_id>/', views.invoice_detail_view, name='invoice_detail'),
    path('console/stock-requests/<int:request_id>/pdf/', views.stock_request_pdf_view, name='stock_request_pdf'),
]
