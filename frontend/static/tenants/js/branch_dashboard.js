const dashboardContent = document.getElementById('dashboardContent');
let currentView = 'overview';
let currentData = [];
let currentNeedList = [];
let posCart = [];
let isGst = true;
let posDropdownTimeout;
let salesTimeout;
let notifications = [];

// User Session Data Initialization
let userData = JSON.parse(document.getElementById('userContext')?.textContent || '{}');
if (!userData.username) {
    // Fallback to localStorage if template injection fails
    userData = JSON.parse(localStorage.getItem('user') || '{}');
} else {
    // Sync localStorage with injected data
    localStorage.setItem('user', JSON.stringify(userData));
}

const role = userData.role || 'GUEST';
const userName = userData.username || 'User';

// Helper for Django API calls
async function atelierFetch(url, options = {}) {
    const csrftoken = document.querySelector('[name=csrfmiddlewaretoken]')?.value;
    const headers = {
        'Content-Type': 'application/json',
        ...(csrftoken && { 'X-CSRFToken': csrftoken }),
        ...options.headers
    };
    
    const response = await fetch(url, { ...options, headers });
    if (!response.ok) {
        if (response.status === 401) {
            window.location.href = '/';
            return;
        }
        throw new Error(`HTTP error! status: ${response.status}`);
    }
    return await response.json();
}

// UI Initialization
function initUI() {
    if (document.getElementById('userName')) document.getElementById('userName').innerText = userName;
    if (document.getElementById('userRoleHeader')) document.getElementById('userRoleHeader').innerText = role.replace(/_/g, ' ');
    if (document.getElementById('sidebarRoleLabel')) document.getElementById('sidebarRoleLabel').innerText = (role === 'EMPLOYEE' ? 'Employee Portal' : role.replace(/_/g, ' '));
    
    // Sidebar State
    if (localStorage.getItem('sidebarState') === 'collapsed') {
        document.getElementById('mainSidebar')?.classList.add('collapsed');
        const icon = document.getElementById('toggleIcon');
        if (icon) icon.style.transform = 'rotate(180deg)';
    }

    const navItems = getNavItems(role);
    const initialView = navItems.length > 0 ? navItems[0].view : 'overview';
    loadView(initialView);
}

// Navigation Logic
function getNavItems(userRole) {
    const allItems = [
        { name: 'Home', icon: 'home', view: 'overview', roles: ['ADMIN', 'BRANCH_MANAGER'] },
        { name: 'POS', icon: 'point_of_sale', view: 'pos', roles: ['ADMIN', 'BRANCH_MANAGER', 'EMPLOYEE'] },
        { name: 'Inventory', icon: 'inventory_2', view: 'inventory', roles: ['ADMIN', 'BRANCH_MANAGER'] },
        { name: 'Stock Requests', icon: 'local_shipping', view: 'requests', roles: ['ADMIN', 'BRANCH_MANAGER'] },
        { name: 'Sales', icon: 'receipt_long', view: 'reports', roles: ['ADMIN', 'BRANCH_MANAGER', 'EMPLOYEE'] },
        { name: 'Employees', icon: 'badge', view: 'employees', roles: ['ADMIN', 'BRANCH_MANAGER'] }
    ];
    return allItems.filter(item => item.roles.includes(userRole));
}

function renderNav(activeView) {
    const navContainer = document.getElementById('navContainer');
    if (!navContainer) return;
    
    const items = getNavItems(role);
    navContainer.innerHTML = items.map(item => `
        <a class="nav-item ${activeView === item.view ? 'nav-item-active' : ''}" 
           onclick="${item.view === 'inventory' ? "window.location.href='/sa/inventory/'" : `loadView('${item.view}')`}">
            <span class="material-symbols-outlined">${item.icon}</span>
            <span class="text-sm font-medium">${item.name}</span>
        </a>
    `).join('');
}

function loadView(view) {
    console.log(`Atelier: Loading View -> ${view}`);
    currentView = view;
    renderNav(view);
    if (!dashboardContent) return;

    dashboardContent.innerHTML = `
        <div class="h-[calc(100vh-64px)] w-full flex items-center justify-center animate-fade-in">
            <div class="flex flex-col items-center gap-4">
                <span class="material-symbols-outlined animate-spin text-4xl text-red-600">refresh</span>
                <p class="text-[10px] font-bold text-gray-400 uppercase tracking-widest">Bridging Secure Module...</p>
            </div>
        </div>
    `;
    
    const viewMap = {
        'overview': renderOverview,
        'pos': renderPOS,
        'inventory': renderInventory,
        'requests': renderStockRequests,
        'add_request': renderAddRequestPage,
        'reports': () => renderReports('today', 'GST'),
        'employees': renderEmployees,
        'notifications': renderNotifications,
        'profile': renderProfile
    };

    if (viewMap[view]) {
        viewMap[view]();
    } else {
        dashboardContent.innerHTML = `
            <div class="p-8 h-full flex flex-col items-center justify-center space-y-4">
                <span class="material-symbols-outlined text-5xl text-gray-200">construction</span>
                <h2 class="text-xl font-bold text-gray-300 uppercase tracking-widest">${view} module coming soon</h2>
            </div>`;
    }
}

// Sidebar Utility
function toggleSidebar() {
    const sidebar = document.getElementById('mainSidebar');
    const icon = document.getElementById('toggleIcon');
    if (!sidebar || !icon) return;
    
    sidebar.classList.toggle('collapsed');
    const isCollapsed = sidebar.classList.contains('collapsed');
    icon.style.transform = isCollapsed ? 'rotate(180deg)' : 'rotate(0deg)';
    localStorage.setItem('sidebarState', isCollapsed ? 'collapsed' : 'expanded');
}

// HELPERS
function handleSearch(query) {
    if (!query) {
        if (currentView === 'inventory') renderInventory(null);
        return;
    }
    const q = query.toLowerCase();
    if (currentView === 'inventory') {
        const filtered = currentData.filter(item => 
            item.model.toLowerCase().includes(q) || 
            item.brand.toLowerCase().includes(q) || 
            item.imei_no.toLowerCase().includes(q)
        );
        renderInventory(filtered);
    }
}

// --------------------------------------------------------------------------
// MODULE: OVERVIEW (BRANCH MANAGER)
// --------------------------------------------------------------------------
async function renderOverview() {
    renderSkeletonOverview();
    const cachedStats = localStorage.getItem('dashboard_stats');
    if (cachedStats) {
        try { updateOverviewUI(JSON.parse(cachedStats), true); } catch (e) {}
    }

    try {
        const stats = await atelierFetch('/sa/api/v1/dashboard/stats/');
        if (stats && !stats.error) {
            localStorage.setItem('dashboard_stats', JSON.stringify(stats));
            updateOverviewUI(stats, false);
        }
    } catch (err) { console.error('Stats Error:', err); }
}

function renderSkeletonOverview() {
    dashboardContent.innerHTML = `
        <div class="p-8 space-y-8 max-w-7xl mx-auto w-full animate-pulse">
            <div class="h-10 w-48 bg-gray-100 rounded-lg mb-8"></div>
            <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
                ${[1, 2, 3, 4].map(() => `<div class="h-32 bg-gray-50 border border-gray-100 rounded-xl"></div>`).join('')}
            </div>
            <div class="grid grid-cols-1 lg:grid-cols-3 gap-8">
                <div class="lg:col-span-2 h-96 bg-gray-50 border border-gray-100 rounded-xl"></div>
                <div class="h-96 bg-gray-50 border border-gray-100 rounded-xl"></div>
            </div>
        </div>
    `;
}

function updateOverviewUI(data, isCached) {
    dashboardContent.innerHTML = `
        <div class="p-8 space-y-8 max-w-7xl mx-auto w-full animate-fade-in">
            <div class="flex flex-col gap-1">
                <h2 class="text-3xl font-bold tracking-tight text-on-surface">Store Overview</h2>
                <p class="text-on-surface-variant flex items-center gap-2">
                    <span class="material-symbols-outlined text-sm text-red-600">location_on</span>
                    ${data.branch_name || 'Downtown Branch'} • Live Analytics
                </p>
            </div>

            <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
                <div class="bg-surface-container-lowest p-6 rounded-xl shadow-sm border border-outline-variant/10 flex flex-col justify-between">
                    <div class="flex justify-between items-start mb-4">
                        <span class="text-on-surface-variant text-[11px] font-bold tracking-widest uppercase opacity-70">Daily Sales</span>
                        <div class="w-10 h-10 rounded-lg bg-red-50 flex items-center justify-center text-red-600"><span class="material-symbols-outlined text-xl">payments</span></div>
                    </div>
                    <div>
                        <p class="text-3xl font-bold text-red-600 tracking-tight">₹${(data.daily_revenue || 0).toLocaleString()}</p>
                    </div>
                </div>

                <div class="bg-surface-container-lowest p-6 rounded-xl shadow-sm border border-outline-variant/10 flex flex-col justify-between">
                    <div class="flex justify-between items-start mb-4">
                        <span class="text-on-surface-variant text-[11px] font-bold tracking-widest uppercase opacity-70">Active Employees</span>
                        <div class="w-10 h-10 rounded-lg bg-red-50 flex items-center justify-center text-red-600"><span class="material-symbols-outlined text-xl">group</span></div>
                    </div>
                    <div><p class="text-3xl font-bold text-on-surface tracking-tight">${data.active_employees || 0}</p></div>
                </div>

                <div class="lg:col-span-2 bg-red-700 text-white rounded-xl p-8 shadow-lg relative overflow-hidden">
                    <div class="relative z-10 flex flex-col h-full justify-between">
                        <div>
                            <p class="text-[10px] uppercase tracking-widest font-bold opacity-70 mb-2">Restock Alert</p>
                            <p class="text-2xl font-bold mb-4">Urgent: Inventory verification required.</p>
                        </div>
                        <button onclick="loadView('inventory')" class="w-fit bg-white/20 hover:bg-white/30 px-6 py-3 rounded-xl text-[10px] font-bold uppercase tracking-widest border border-white/20">Review Inventory</button>
                    </div>
                    <span class="material-symbols-outlined absolute -bottom-6 -right-6 text-9xl opacity-10">warning</span>
                </div>
            </div>

            <div class="grid grid-cols-1 lg:grid-cols-3 gap-8">
                <div class="lg:col-span-2 bg-surface-container-lowest rounded-xl p-8 border border-outline-variant/10 shadow-sm">
                    <h3 class="text-lg font-bold mb-4">Daily Goal Progress</h3>
                    <div class="w-full h-8 bg-gray-100 rounded-full overflow-hidden">
                        <div class="h-full bg-red-600 w-[65%]"></div>
                    </div>
                </div>
                <div class="bg-white rounded-xl border border-gray-100 p-8">
                    <h3 class="text-sm font-bold uppercase tracking-widest text-gray-400 mb-6">Quick Actions</h3>
                    <div class="space-y-3">
                        <button onclick="loadView('requests')" class="w-full p-4 bg-gray-50 rounded-xl flex justify-between font-bold text-sm">Stock Requisition <span class="material-symbols-outlined">chevron_right</span></button>
                        <button onclick="loadView('employees')" class="w-full p-4 bg-gray-50 rounded-xl flex justify-between font-bold text-sm">Staff Management <span class="material-symbols-outlined">chevron_right</span></button>
                    </div>
                </div>
            </div>
        </div>
    `;
}

// --------------------------------------------------------------------------
// MODULE: POS (EMPLOYEE)
// --------------------------------------------------------------------------
async function renderPOS() {
    dashboardContent.innerHTML = `
        <div class="flex-1 flex overflow-hidden h-[calc(100vh-64px)] animate-fade-in bg-white">
            <section class="w-[60%] bg-white flex flex-col p-8 overflow-y-auto border-r border-gray-100">
                <div class="mb-10 relative">
                    <label class="block text-[10px] font-bold tracking-[0.05em] text-gray-400 uppercase mb-3 ml-1">Barcode Entry</label>
                    <div class="relative group">
                        <span class="material-symbols-outlined absolute left-5 top-1/2 -translate-y-1/2 text-red-600 text-3xl">barcode_scanner</span>
                        <input class="w-full h-20 pl-16 pr-8 bg-gray-50 border-none rounded-2xl text-2xl font-bold text-gray-900 focus:ring-4 focus:ring-red-500/10 transition-all" placeholder="Scan or Type IMEI/Model" type="text" id="posScanner" oninput="handlePOSSearch(this.value)" onkeyup="handlePOSScan(event)"/>
                    </div>
                    <div id="posDropdown" class="hidden absolute top-full mt-2 left-0 right-0 bg-white border border-gray-100 shadow-2xl rounded-2xl p-2 z-50"></div>
                </div>
                <div class="flex items-center justify-between mb-8">
                    <h2 class="text-xl font-bold text-gray-900">Active Cart</h2>
                    <div class="flex items-center gap-2 bg-gray-50 p-1.5 rounded-xl">
                        <button onclick="toggleGST(true)" id="btnGst" class="px-6 py-2 rounded-lg text-xs font-bold bg-white text-red-600 border border-red-100">GST</button>
                        <button onclick="toggleGST(false)" id="btnNonGst" class="px-6 py-2 rounded-lg text-xs font-bold text-gray-400">Non-GST</button>
                    </div>
                </div>
                <div class="space-y-3" id="cartList"></div>
            </section>
            <section class="w-[40%] bg-red-50/30 p-10 flex flex-col">
                <h3 class="text-[11px] font-bold tracking-[0.15em] text-gray-400 uppercase mb-8">Billing Summary</h3>
                <div class="flex-1 space-y-6">
                    <div class="flex justify-between items-center"><span class="text-gray-500">Subtotal</span><span class="font-bold" id="posSubtotal">₹0</span></div>
                    <div class="flex justify-between items-center"><span class="text-gray-500">Tax (<span id="posTaxLabel">GST 18%</span>)</span><span class="font-bold" id="posTax">₹0</span></div>
                    <div class="flex justify-between items-center"><span class="text-gray-500">Discount</span><input id="posDiscount" type="number" oninput="updatePOSView()" class="w-24 text-right bg-transparent border-b border-red-200 text-red-600 font-bold outline-none" placeholder="0"/></div>
                    <div class="pt-8 mt-4 border-t border-red-600/10">
                        <label class="text-[10px] font-bold text-gray-400 uppercase block mb-1">Payable Amount</label>
                        <span class="text-5xl font-black text-gray-900" id="posTotal">₹0</span>
                    </div>
                    <div class="mt-12 space-y-4">
                        <div class="bg-white p-4 rounded-xl border border-red-100 shadow-sm">
                            <input id="posCustomerName" class="w-full bg-transparent border-none p-0 text-sm font-semibold outline-none" placeholder="Customer Name" type="text"/>
                        </div>
                        <div class="bg-white p-4 rounded-xl border border-red-100 shadow-sm">
                            <select id="posPaymentMode" class="w-full bg-transparent border-none p-0 text-sm font-semibold outline-none">
                                <option value="CARD">Credit/Debit Card</option><option value="UPI">UPI / QR Pay</option><option value="CASH">Cash on Counter</option>
                            </select>
                        </div>
                    </div>
                </div>
                <div class="mt-auto space-y-3">
                    <button onclick="finalizeTransaction()" id="btnCheckout" class="w-full bg-red-600 text-white h-16 rounded-xl text-lg font-bold shadow-lg">Print & Finalize</button>
                    <button onclick="posCart=[]; updatePOSView();" class="w-full h-14 bg-gray-200 text-gray-700 font-bold text-xs uppercase rounded-xl">Clear</button>
                </div>
            </section>
        </div>
    `;
    setTimeout(() => { document.getElementById('posScanner')?.focus(); updatePOSView(); }, 100);
}

function toggleGST(enable) {
    isGst = enable;
    const btnGst = document.getElementById('btnGst');
    const btnNonGst = document.getElementById('btnNonGst');
    const label = document.getElementById('posTaxLabel');
    if (btnGst && btnNonGst && label) {
        btnGst.className = enable ? "px-6 py-2 rounded-lg text-xs font-bold bg-white text-red-600 border border-red-100" : "px-6 py-2 rounded-lg text-xs font-bold text-gray-400";
        btnNonGst.className = !enable ? "px-6 py-2 rounded-lg text-xs font-bold bg-white text-gray-900 border border-gray-200" : "px-6 py-2 rounded-lg text-xs font-bold text-gray-400";
        label.innerText = enable ? "GST 18%" : "VAT 0%";
    }
    updatePOSView();
}

function updatePOSView() {
    const list = document.getElementById('cartList');
    if (!list) return;

    if (posCart.length === 0) {
        list.innerHTML = `<div class="border-2 border-dashed border-gray-100 rounded-2xl h-40 flex items-center justify-center text-gray-200 italic text-sm mt-8">Waiting for scan...</div>`;
    } else {
        list.innerHTML = posCart.map((item, index) => `
            <div class="flex items-center justify-between p-5 bg-gray-50 rounded-xl border border-transparent hover:border-red-100 transition-all">
                <div class="flex items-center gap-4">
                    <span class="material-symbols-outlined text-red-400">smartphone</span>
                    <div><h4 class="font-bold">${item.brand} ${item.model}</h4><p class="text-[10px] text-gray-400">IMEI: ${item.imei_no}</p></div>
                </div>
                <div class="flex items-center gap-8">
                    <span class="font-black">₹${parseFloat(item.base_price).toLocaleString()}</span>
                    <button onclick="posCart.splice(${index}, 1); updatePOSView();" class="text-gray-300 hover:text-red-600"><span class="material-symbols-outlined">close</span></button>
                </div>
            </div>
        `).join('');
    }

    let subtotal = posCart.reduce((sum, item) => sum + parseFloat(item.base_price), 0);
    let tax = isGst ? subtotal * 0.18 : 0;
    let disc = parseFloat(document.getElementById('posDiscount')?.value || 0) || 0;
    let total = Math.max(0, subtotal + tax - disc);

    if (document.getElementById('posSubtotal')) document.getElementById('posSubtotal').innerText = "₹" + subtotal.toLocaleString();
    if (document.getElementById('posTax')) document.getElementById('posTax').innerText = "₹" + tax.toLocaleString();
    if (document.getElementById('posTotal')) document.getElementById('posTotal').innerText = "₹" + total.toLocaleString();
    if (document.getElementById('btnCheckout')) document.getElementById('btnCheckout').disabled = posCart.length === 0;
}

async function handlePOSSearch(query) {
    clearTimeout(posDropdownTimeout);
    const dropdown = document.getElementById('posDropdown');
    
    if (!query || query.length < 2) {
        dropdown?.classList.add('hidden');
        return;
    }

    posDropdownTimeout = setTimeout(async () => {
        try {
            const results = await atelierFetch(`/sa/api/v1/pos/inventory/?query=${query}`);
            if (results && results.length > 0) {
                dropdown.innerHTML = results.map(r => `
                    <div class="p-4 hover:bg-red-50 flex items-center justify-between border-b border-gray-50 last:border-0 rounded-xl cursor-pointer group" onclick="addItemToCart('${r.imei_no}')">
                        <div class="flex items-center gap-3">
                            <span class="material-symbols-outlined text-gray-400 group-hover:text-red-600">smartphone</span>
                            <div>
                                <p class="text-sm font-bold text-gray-900">${r.brand} ${r.model}</p>
                                <p class="text-[10px] font-bold text-gray-400 uppercase tracking-widest italic">IMEI: ${r.imei_no}</p>
                            </div>
                        </div>
                        <div class="text-right">
                            <p class="font-black text-gray-700">₹${parseFloat(r.base_price).toLocaleString()}</p>
                            <p class="text-[9px] font-bold text-red-600 uppercase tracking-widest pb-1 opacity-0 group-hover:opacity-100 transition-opacity">Click to Add</p>
                        </div>
                    </div>
                `).join('');
                dropdown.classList.remove('hidden');
            } else {
                dropdown.innerHTML = `<div class="p-4 text-center text-xs font-bold text-gray-400 uppercase tracking-widest">No matching units in stock</div>`;
                dropdown.classList.remove('hidden');
            }
        } catch(e) { console.error("Search Error:", e); }
    }, 300);
}

async function addItemToCart(imei) {
    const res = await atelierFetch(`/sa/api/v1/pos/scan/?imei=${imei}`);
    if (res.status === 'success') {
        if (!posCart.find(i => i.imei_no === res.item.imei_no)) {
            posCart.push(res.item);
            updatePOSView();
            const scanner = document.getElementById('posScanner');
            if (scanner) scanner.value = '';
            document.getElementById('posDropdown')?.classList.add('hidden');
            scanner.focus();
        } else { alert("Item already in cart."); }
    } else { alert(res.message); }
}

async function handlePOSScan(event) {
    if (event.key === 'Enter') {
        const scanner = document.getElementById('posScanner');
        const query = scanner.value.trim();
        if (!query) return;

        scanner.value = 'Scanning...';
        scanner.disabled = true;
        try {
            // Check if item exists in branch stock first
            const res = await atelierFetch(`/sa/api/v1/pos/scan/?imei=${query}`);
            if (res.status === 'success') {
                if (!posCart.find(i => i.imei_no === res.item.imei_no)) {
                    posCart.push(res.item);
                    updatePOSView();
                } else { alert("Item already in cart."); }
            } else { 
                alert(res.message || "Unit not found in your local stock."); 
            }
        } catch(e) { console.error(e); } finally {
            scanner.disabled = false;
            scanner.value = '';
            scanner.focus();
        }
    }
}

async function finalizeTransaction() {
    const btn = document.getElementById('btnCheckout');
    if (!btn || posCart.length === 0) return;
    
    const data = {
        cart: posCart,
        customer_name: document.getElementById('posCustomerName')?.value || 'Walk-in Customer',
        payment_mode: document.getElementById('posPaymentMode')?.value || 'CASH',
        invoice_type: isGst ? 'GST' : 'NON-GST',
        discount: parseFloat(document.getElementById('posDiscount')?.value || 0) || 0
    };

    btn.disabled = true;
    btn.innerHTML = `<span class="animate-spin material-symbols-outlined">sync</span> Processing...`;

    try {
        const res = await atelierFetch('/sa/api/v1/pos/checkout/', { method: 'POST', body: JSON.stringify(data) });
        if (res.status === 'success') {
            alert(`Transaction Successful! Invoice: ${res.invoice_no}`);
            posCart = [];
            loadView('overview');
        } else { alert(res.message); }
    } finally {
        if (btn) {
            btn.disabled = false;
            btn.innerHTML = `Print & Finalize`;
        }
    }
}

// --------------------------------------------------------------------------
// MODULE: REPORTS / SALES (MIXED ROLES)
// --------------------------------------------------------------------------
async function renderReports(period = 'today', type = 'GST') {
    dashboardContent.innerHTML = `<div class="p-8 space-y-8 animate-fade-in">
        <h2 class="text-3xl font-bold">Sales History</h2>
        <div class="bg-white rounded-2xl border overflow-hidden">
            <table class="w-full text-left">
                <thead><tr class="bg-gray-50 text-[10px] uppercase font-bold text-gray-400"><th class="p-4 px-8">Invoice</th><th class="p-4">Customer</th><th class="p-4">Amount</th><th class="p-4">Mode</th><th class="p-4 px-8 text-right">Date</th></tr></thead>
                <tbody id="salesReportBody">
                    <tr><td colspan="5" class="p-10 text-center text-gray-300">Loading Ledger...</td></tr>
                </tbody>
            </table>
        </div>
    </div>`;

    try {
        const sales = await atelierFetch('/sa/api/v1/reports/sales/');
        const body = document.getElementById('salesReportBody');
        if (sales.length === 0) {
            body.innerHTML = `<tr><td colspan="5" class="p-10 text-center text-gray-400 font-bold uppercase tracking-widest">No transactions recorded yet</td></tr>`;
        } else {
            body.innerHTML = sales.map(s => `
                <tr class="border-t hover:bg-gray-50 transition-colors">
                    <td class="p-4 px-8 font-mono text-xs font-bold text-red-600">${s.invoice_no}</td>
                    <td class="p-4 font-bold text-sm text-gray-900">${s.customer}</td>
                    <td class="p-4 font-black">₹${s.amount.toLocaleString()}</td>
                    <td class="p-4"><span class="text-[10px] font-bold uppercase px-2 py-1 bg-gray-100 rounded">${s.mode}</span></td>
                    <td class="p-4 px-8 text-right text-xs text-gray-400 font-medium">${s.date}</td>
                </tr>
            `).join('');
        }
    } catch (e) { console.error(e); }
}

// --------------------------------------------------------------------------
// MODULE: INVENTORY (BRANCH MANAGER)
// --------------------------------------------------------------------------
async function renderInventory(activeTab = 'stock', filteredData = null) {
    try {
        if (!filteredData) currentData = await atelierFetch('/sa/api/v1/inventory/');
        const data = filteredData || currentData;
        
        dashboardContent.innerHTML = `
            <div class="p-8 space-y-8 animate-fade-in max-w-7xl mx-auto w-full">
                <div class="flex justify-between items-end">
                    <div>
                        <h2 class="text-4xl font-extrabold tracking-tight">Inventory Hub</h2>
                        <p class="text-gray-400 mt-2 font-medium">Manage your local stock and products.</p>
                    </div>
                    <div class="flex gap-3">
                        <button onclick="showAddCategoryModal()" class="px-6 h-12 border-2 border-gray-100 rounded-xl text-[10px] font-bold uppercase tracking-widest hover:bg-gray-50 transition-colors">New Category</button>
                        <button onclick="showAddProductModal()" class="px-6 h-12 bg-red-600 text-white rounded-xl text-[10px] font-bold uppercase tracking-widest shadow-lg shadow-red-600/20">Add Product</button>
                    </div>
                </div>

                <div class="flex gap-2 p-1 bg-gray-50 rounded-2xl w-fit border border-gray-100">
                    <button onclick="renderInventory('stock')" class="px-8 py-3 rounded-xl text-xs font-bold transition-all ${activeTab === 'stock' ? 'bg-white shadow-sm text-red-600' : 'text-gray-400 hover:text-gray-600'}">Local Stock</button>
                    <button onclick="renderInventory('catalog')" class="px-8 py-3 rounded-xl text-xs font-bold transition-all ${activeTab === 'catalog' ? 'bg-white shadow-sm text-red-600' : 'text-gray-400 hover:text-gray-600'}">Product Catalog</button>
                    <button onclick="renderInventory('categories')" class="px-8 py-3 rounded-xl text-xs font-bold transition-all ${activeTab === 'categories' ? 'bg-white shadow-sm text-red-600' : 'text-gray-400 hover:text-gray-600'}">Categories</button>
                </div>

                <div class="bg-white border border-gray-100 rounded-3xl overflow-hidden shadow-sm">
                    ${activeTab === 'stock' ? renderStockTable(data.stock) : (activeTab === 'catalog' ? renderCatalogTable(data.catalog) : renderCategoriesTable(data.categories))}
                </div>
            </div>
        `;
    } catch (e) { console.error(e); }
}

function renderStockTable(stock) {
    return `
        <div class="p-6 border-b flex justify-between items-center">
            <h3 class="font-bold">Physical Units (IMEI/Serial)</h3>
            <button onclick="showAddStockModal()" class="px-4 py-2 bg-black text-white rounded-lg text-[10px] font-bold uppercase tracking-widest">Register Unit</button>
        </div>
        <table class="w-full text-left">
            <thead><tr class="bg-gray-50 text-[10px] font-black uppercase text-gray-400"><th class="p-4 px-8">Product</th><th class="p-4">Serial / IMEI</th><th class="p-4">Status</th><th class="p-4 text-right px-8">Action</th></tr></thead>
            <tbody class="divide-y">
                ${stock.length === 0 ? '<tr><td colspan="4" class="p-10 text-center text-gray-300 italic">No units in stock.</td></tr>' : stock.map(item => `
                    <tr class="hover:bg-gray-50 transition-colors">
                        <td class="p-4 px-8"><p class="font-bold text-sm">${item.brand} ${item.model}</p></td>
                        <td class="p-4 font-mono text-xs text-gray-500">${item.imei_no}</td>
                        <td class="p-4"><span class="text-xs font-bold uppercase px-2 py-1 rounded ${item.status==='IN_STOCK' ? 'bg-emerald-50 text-emerald-600' : 'bg-gray-50 text-gray-400'}">${item.status}</span></td>
                        <td class="p-4 px-8 text-right">-</td>
                    </tr>
                `).join('')}
            </tbody>
        </table>
    `;
}

function renderCatalogTable(catalog) {
    return `
        <div class="p-6 border-b flex justify-between items-center">
            <h3 class="font-bold">Master Product Catalog</h3>
            <p class="text-[10px] font-bold text-gray-400 uppercase tracking-widest">Global + Local</p>
        </div>
        <table class="w-full text-left">
            <thead><tr class="bg-gray-50 text-[10px] font-black uppercase text-gray-400"><th class="p-4 px-8">Name</th><th class="p-4">Category</th><th class="p-4">Price</th><th class="p-4">Origin</th><th class="p-4 text-right px-8">Action</th></tr></thead>
            <tbody class="divide-y">
                ${catalog.map(prod => `
                    <tr class="hover:bg-gray-50 transition-colors">
                        <td class="p-4 px-8">
                            <p class="font-bold text-sm">${prod.name}</p>
                            <p class="text-[9px] text-gray-400 font-mono italic">SKU: ${prod.sku}</p>
                        </td>
                        <td class="p-4 font-bold text-xs text-gray-500">${prod.category_name}</td>
                        <td class="p-4 font-black">₹${prod.price.toLocaleString()}</td>
                        <td class="p-4"><span class="px-2 py-0.5 rounded text-[9px] font-bold uppercase ${prod.is_local ? 'bg-red-50 text-red-600 border border-red-100' : 'bg-gray-100 text-gray-500'}">${prod.is_local ? 'Local Store' : 'Central Warehouse'}</span></td>
                        <td class="p-4 px-8 text-right">
                             ${prod.is_local ? '<span class="text-[10px] font-bold text-gray-300">Editable</span>' : '<span class="material-symbols-outlined text-gray-200">lock</span>'}
                        </td>
                    </tr>
                `).join('')}
            </tbody>
        </table>
    `;
}

function renderCategoriesTable(categories) {
    return `
         <div class="p-6 border-b"><h3 class="font-bold">Categories</h3></div>
         <table class="w-full text-left">
            <thead><tr class="bg-gray-50 text-[10px] font-black uppercase text-gray-400"><th class="p-4 px-8">Category Name</th><th class="p-4">Origin</th><th class="p-4 text-right px-8">Action</th></tr></thead>
            <tbody class="divide-y">
                ${categories.map(cat => `
                    <tr class="hover:bg-gray-50 transition-colors">
                        <td class="p-4 px-8 font-bold text-sm">${cat.name}</td>
                        <td class="p-4"><span class="px-2 py-0.5 rounded text-[9px] font-bold uppercase ${cat.is_local ? 'bg-red-50 text-red-600 border border-red-100' : 'bg-gray-100 text-gray-500'}">${cat.is_local ? 'Local Store' : 'Central Warehouse'}</span></td>
                        <td class="p-4 px-8 text-right">-</td>
                    </tr>
                `).join('')}
            </tbody>
        </table>
    `;
}

function showAddCategoryModal() {
    const modal = createModal('categoryModal', 'Add Local Category', `
        <form id="createCategoryForm" class="space-y-4">
            <div class="space-y-2">
                <label class="text-[10px] font-black uppercase text-gray-400 tracking-widest pl-1">Name</label>
                <input id="catName" class="w-full h-12 bg-gray-50 rounded-xl px-4 font-bold border-none" placeholder="e.g. Chargers" required/>
            </div>
            <div class="space-y-2">
                <label class="text-[10px] font-black uppercase text-gray-400 tracking-widest pl-1">Description</label>
                <textarea id="catDesc" class="w-full bg-gray-50 rounded-xl px-4 py-3 font-medium border-none" rows="3" placeholder="Category details..."></textarea>
            </div>
            <div class="flex gap-4 pt-4">
                <button type="button" onclick="closeModal('categoryModal')" class="flex-1 bg-gray-100 rounded-xl h-14 font-bold">Cancel</button>
                <button type="submit" class="flex-1 bg-red-600 text-white rounded-xl h-14 font-bold shadow-lg shadow-red-600/20">Create Category</button>
            </div>
        </form>
    `);
    document.getElementById('createCategoryForm').onsubmit = createLocalCategory;
}

function showAddProductModal() {
    const categories = currentData.categories || [];
    const modal = createModal('productModal', 'Add Local Product', `
        <form id="createProductForm" class="space-y-4">
            <div class="grid grid-cols-2 gap-4">
                <div class="col-span-2 space-y-2">
                    <label class="text-[10px] font-black uppercase text-gray-400 tracking-widest pl-1">Product Name</label>
                    <input id="prodName" class="w-full h-12 bg-gray-50 rounded-xl px-4 font-bold border-none" placeholder="e.g. Samsung S24 Case" required/>
                </div>
                <div class="space-y-2">
                    <label class="text-[10px] font-black uppercase text-gray-400 tracking-widest pl-1">Category</label>
                    <select id="prodCat" class="w-full h-12 bg-gray-50 rounded-xl px-4 font-bold border-none" required>
                        <option value="">Select Category</option>
                        ${categories.map(c => `<option value="${c.id}">${c.name}</option>`).join('')}
                    </select>
                </div>
                <div class="space-y-2">
                    <label class="text-[10px] font-black uppercase text-gray-400 tracking-widest pl-1">Price (₹)</label>
                    <input id="prodPrice" type="number" class="w-full h-12 bg-gray-50 rounded-xl px-4 font-bold border-none" placeholder="0.00" required/>
                </div>
                <div class="space-y-2">
                    <label class="text-[10px] font-black uppercase text-gray-400 tracking-widest pl-1">SKU</label>
                    <input id="prodSku" class="w-full h-12 bg-gray-50 rounded-xl px-4 font-bold border-none" placeholder="Optional"/>
                </div>
                <div class="space-y-2">
                    <label class="text-[10px] font-black uppercase text-gray-400 tracking-widest pl-1">Product Type</label>
                    <select id="prodType" class="w-full h-12 bg-gray-50 rounded-xl px-4 font-bold border-none">
                        <option value="product">Physical Product</option>
                        <option value="service">Service</option>
                    </select>
                </div>
            </div>
            <div class="flex gap-4 pt-4">
                <button type="button" onclick="closeModal('productModal')" class="flex-1 bg-gray-100 rounded-xl h-14 font-bold">Cancel</button>
                <button type="submit" class="flex-1 bg-red-600 text-white rounded-xl h-14 font-bold shadow-lg shadow-red-600/20">Publish Product</button>
            </div>
        </form>
    `);
    document.getElementById('createProductForm').onsubmit = createLocalProduct;
}

function showAddStockModal() {
    const catalog = currentData.catalog || [];
    const modal = createModal('stockModal', 'Register Physical Unit', `
        <form id="addStockForm" class="space-y-4">
            <div class="space-y-2">
                <label class="text-[10px] font-black uppercase text-gray-400 tracking-widest pl-1">Select Product</label>
                <select id="stockProdId" class="w-full h-12 bg-gray-50 rounded-xl px-4 font-bold border-none" required>
                    <option value="">Select a product...</option>
                    ${catalog.map(p => `<option value="${p.id}">${p.name} (₹${p.price})</option>`).join('')}
                </select>
            </div>
            <div class="space-y-2">
                <label class="text-[10px] font-black uppercase text-gray-400 tracking-widest pl-1">IMEI / Serial Number</label>
                <input id="stockImei" class="w-full h-12 bg-gray-50 rounded-xl px-4 font-bold border-none" placeholder="Scan or type IMEI..." required/>
            </div>
            <div class="flex gap-4 pt-4">
                <button type="button" onclick="closeModal('stockModal')" class="flex-1 bg-gray-100 rounded-xl h-14 font-bold">Cancel</button>
                <button type="submit" class="flex-1 bg-black text-white rounded-xl h-14 font-bold shadow-lg shadow-black/20">Add to Stock</button>
            </div>
        </form>
    `);
    document.getElementById('addStockForm').onsubmit = registerStockUnit;
}

// Utility: Create a central modal
function createModal(id, title, content) {
    const exitModal = document.getElementById(id);
    if (exitModal) exitModal.remove();

    const m = document.createElement('div');
    m.id = id;
    m.className = 'fixed inset-0 z-[100] flex items-center justify-center p-6 bg-black/40 backdrop-blur-sm animate-fade-in';
    m.innerHTML = `
        <div class="bg-white w-full max-w-xl rounded-[2.5rem] p-10 shadow-2xl relative animate-scale-in">
            <div class="mb-8">
                <h3 class="text-2xl font-black">${title}</h3>
                <p class="text-xs text-gray-400 font-bold uppercase tracking-widest mt-1">Local Inventory Management</p>
            </div>
            ${content}
            <button onclick="closeModal('${id}')" class="absolute top-8 right-8 text-gray-300 hover:text-black">
                <span class="material-symbols-outlined">close</span>
            </button>
        </div>
    `;
    document.body.appendChild(m);
    return m;
}

function closeModal(id) {
    const m = document.getElementById(id);
    if (m) m.remove();
}

async function createLocalCategory(e) {
    e.preventDefault();
    const data = {
        name: document.getElementById('catName').value,
        description: document.getElementById('catDesc').value
    };
    try {
        const res = await atelierFetch('/sa/api/v1/inventory/category/create/', { method: 'POST', body: JSON.stringify(data) });
        if (res.status === 'success') {
            closeModal('categoryModal');
            renderInventory('categories');
        } else { alert(res.message); }
    } catch(err) { alert("Error creating category."); }
}

async function createLocalProduct(e) {
    e.preventDefault();
    const data = {
        name: document.getElementById('prodName').value,
        category_id: document.getElementById('prodCat').value,
        price: document.getElementById('prodPrice').value,
        sku: document.getElementById('prodSku').value,
        product_type: document.getElementById('prodType').value
    };
    try {
        const res = await atelierFetch('/sa/api/v1/inventory/product/create/', { method: 'POST', body: JSON.stringify(data) });
        if (res.status === 'success') {
            closeModal('productModal');
            renderInventory('catalog');
        } else { alert(res.message); }
    } catch(err) { alert("Error creating product."); }
}

async function registerStockUnit(e) {
    e.preventDefault();
    const data = {
        product_id: document.getElementById('stockProdId').value,
        imei_no: document.getElementById('stockImei').value
    };
    try {
        const res = await atelierFetch('/sa/api/v1/inventory/stock/add/', { method: 'POST', body: JSON.stringify(data) });
        if (res.status === 'success') {
            closeModal('stockModal');
            renderInventory('stock');
        } else { alert(res.message); }
    } catch(err) { alert("Error adding unit."); }
}

// --------------------------------------------------------------------------
// MODULE: EMPLOYEES (BRANCH MANAGER)
// --------------------------------------------------------------------------
async function renderEmployees() {
    try {
        const users = await atelierFetch('/sa/api/v1/users/');
        dashboardContent.innerHTML = `
            <div class="p-10 max-w-7xl mx-auto w-full animate-fade-in">
                <div class="flex justify-between items-end mb-10">
                    <h2 class="text-3xl font-bold">Staff Directory</h2>
                    <button onclick="showAddEmployeeModal()" class="h-12 px-6 bg-red-600 text-white rounded-xl font-bold shadow-lg">New Terminal Login</button>
                </div>
                <div class="bg-white rounded-2xl overflow-hidden border">
                    <table class="w-full text-left">
                        <thead><tr class="bg-gray-50 text-xs font-bold uppercase"><th class="p-4 px-8">Staff Member</th><th class="p-4">Role</th><th class="p-4">Status</th><th class="p-4 text-right px-8">Action</th></tr></thead>
                        <tbody>
                            ${users.map(u => `
                                <tr class="border-t">
                                    <td class="p-4 px-8 font-bold">${u.username}</td>
                                    <td class="p-4 text-sm text-gray-500">${u.role} - ${u.job_title}</td>
                                    <td class="p-4"><span class="px-2.5 py-1 bg-green-50 text-green-700 rounded-full text-xs font-bold">Active</span></td>
                                    <td class="p-4 px-8 text-right"><span class="material-symbols-outlined text-gray-300">history</span></td>
                                </tr>
                            `).join('')}
                        </tbody>
                    </table>
                </div>
            </div>
        `;
    } catch (e) {}
}

function showAddEmployeeModal() {
    const modal = document.createElement('div');
    modal.id = 'employeeModal';
    modal.className = 'fixed inset-0 z-50 flex items-center justify-center p-6 bg-black/10 backdrop-blur-sm';
    modal.innerHTML = `
        <div class="bg-white w-full max-w-lg rounded-2xl p-8 shadow-2xl">
            <h3 class="text-xl font-bold mb-6">Create Employee Login</h3>
            <form id="createEmployeeForm" class="space-y-4">
                <input id="empName" placeholder="Full Name" class="w-full h-12 bg-gray-50 rounded-xl px-4" required/>
                <input id="empId" placeholder="Login ID" class="w-full h-12 bg-gray-50 rounded-xl px-4" required/>
                <input id="empPassword" placeholder="Terminal Password" type="password" class="w-full h-12 bg-gray-50 rounded-xl px-4" required/>
                <div class="flex gap-4 pt-4">
                    <button type="button" onclick="document.getElementById('employeeModal').remove()" class="flex-1 bg-gray-100 rounded-xl h-12 font-bold">Cancel</button>
                    <button type="submit" class="flex-1 bg-red-600 text-white rounded-xl h-12 font-bold">Initialize Access</button>
                </div>
            </form>
        </div>
    `;
    document.body.appendChild(modal);
    document.getElementById('createEmployeeForm').onsubmit = createUser;
}

async function createUser(e) {
    e.preventDefault();
    const data = {
        name: document.getElementById('empName').value,
        username: document.getElementById('empId').value.trim(),
        password: document.getElementById('empPassword').value
    };
    try {
        const res = await atelierFetch('/api/v1/users/create/', { method: 'POST', body: JSON.stringify(data) });
        if (res.status === 'success') { 
            alert("Access Synchronized."); 
            document.getElementById('employeeModal').remove(); 
            loadView('employees'); 
        } else { alert(res.message); }
    } catch(err) { alert("Error creating user."); }
}

// --------------------------------------------------------------------------
// MODULE: STOCK REQUESTS
// --------------------------------------------------------------------------
async function renderStockRequests() {
    dashboardContent.innerHTML = `
        <div class="p-10 max-w-7xl mx-auto w-full animate-fade-in">
            <div class="flex justify-between items-end mb-10">
                <div><h2 class="text-3xl font-bold">Stock Requisitions</h2><p class="text-gray-400 mt-2 font-medium">Manage and track inventory requests to central warehouse.</p></div>
                <button onclick="loadView('add_request')" class="h-12 px-6 bg-red-600 text-white rounded-xl font-bold shadow-lg">New Requisition</button>
            </div>
            <div class="bg-white rounded-2xl border overflow-hidden">
                <table class="w-full text-left">
                    <thead><tr class="bg-gray-50 text-[10px] font-bold uppercase"><th class="p-4 px-8">Request ID</th><th class="p-4">Status</th><th class="p-4">Items</th><th class="p-4 text-right px-8">Date</th></tr></thead>
                    <tbody id="stockRequestsBody">
                        <tr><td colspan="4" class="p-10 text-center text-gray-300 italic">Reading server records...</td></tr>
                    </tbody>
                </table>
            </div>
        </div>
    `;

    try {
        const requests = await atelierFetch('/api/v1/stock-requests/');
        const body = document.getElementById('stockRequestsBody');
        if (requests.length === 0) {
            body.innerHTML = `<tr><td colspan="4" class="p-10 text-center text-gray-400 font-bold uppercase tracking-widest">No active requisitions found</td></tr>`;
        } else {
            body.innerHTML = requests.map(r => `
                <tr class="border-t hover:bg-gray-50 transition-colors">
                    <td class="p-4 px-8 font-mono text-xs font-bold text-gray-400">#REQ-${r.id.substring(0,8).toUpperCase()}</td>
                    <td class="p-4"><span class="px-2.5 py-1 bg-yellow-50 text-yellow-700 rounded-full text-xs font-bold">${r.status}</span></td>
                    <td class="p-4 text-sm font-bold text-gray-900">${r.total_items} Items</td>
                    <td class="p-4 px-8 text-right text-xs text-gray-400 font-medium">${r.created_at}</td>
                </tr>
            `).join('');
        }
    } catch (e) { console.error(e); }
}

async function renderAddRequestPage() {
    dashboardContent.innerHTML = `<div class="p-10 max-w-4xl mx-auto"><h2 class="text-2xl font-bold mb-8">Create Requisition</h2><div class="bg-white border rounded-2xl p-10 text-center space-y-4 shadow-sm"><span class="material-symbols-outlined text-5xl text-gray-200">inventory</span><p class="text-gray-400 font-medium">To create a request, please use the standard central procurement form. For immediate stock updates, contact the warehouse admin directly.</p><button onclick="loadView('requests')" class="px-6 h-10 bg-gray-100 rounded-lg text-xs font-bold uppercase tracking-widest">Back to List</button></div></div>`;
}

// --------------------------------------------------------------------------
// MODULE: SYSTEM UTILS
// --------------------------------------------------------------------------
async function checkNotifications() {
    try {
        const res = await atelierFetch('/api/v1/notifications/');
        if (res && res.length !== notifications.length) {
            notifications = res;
            updateNotificationBadge();
        }
    } catch(e) {}
}

function updateNotificationBadge() {
    const b = document.getElementById('notificationBadge');
    if (b) b.classList.toggle('hidden', notifications.length === 0);
}

function renderNotifications() {
    dashboardContent.innerHTML = `<div class="p-10 max-w-3xl mx-auto"><h2 class="text-3xl font-bold mb-8">Alerts</h2><div class="space-y-4">${notifications.map(n => `<div class="p-6 bg-white border rounded-2xl flex justify-between"><div><h4 class="font-bold">${n.title}</h4><p class="text-sm text-gray-500">${n.message}</p></div><button class="text-red-600 text-xs font-bold uppercase">Mark Read</button></div>`).join('')}</div></div>`;
}

function renderProfile() {
    dashboardContent.innerHTML = `<div class="p-10 max-w-xl mx-auto w-full"><h1 class="text-3xl font-black mb-8">Account & Security</h1><button onclick="logout()" class="w-full mt-8 p-6 bg-gray-50 border rounded-2xl flex justify-between text-red-600 font-bold">Sign Out <span class="material-symbols-outlined">logout</span></button></div>`;
}

async function logout() {
    if(confirm("Logout?")) {
        await atelierFetch('/api/v1/logout/');
        localStorage.clear();
        window.location.href = '/';
    }
}

// Global functions for HTML onclick
window.showChangePassword = () => loadView('profile');
window.addItemToCart = addItemToCart;
window.logout = logout;
window.toggleSidebar = toggleSidebar;
window.loadView = loadView;
window.handleSearch = handleSearch;
window.toggleGST = toggleGST;
window.finalizeTransaction = finalizeTransaction;
window.showAddStockModal = () => alert("Stock audit not implemented yet.");

// Initial Load
document.addEventListener('DOMContentLoaded', () => {
    initUI();
    setInterval(checkNotifications, 30000);
});
