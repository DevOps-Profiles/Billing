/**
 * Atelier Admin - Notification Engine
 * Handles real-time system alerts and inter-branch stock requests.
 */

const AtelierNotifications = {
    init() {
        // Create notification container if not exists
        if (!document.getElementById('atelier-notification-container')) {
            const container = document.createElement('div');
            container.id = 'atelier-notification-container';
            container.className = 'fixed bottom-8 right-8 z-[100] flex flex-col gap-4 pointer-events-none';
            document.body.appendChild(container);
        }
    },

    show(options) {
        this.init();
        const { title, message, type = 'info', duration = 5000 } = options;
        
        const toast = document.createElement('div');
        toast.className = `
            w-80 p-5 rounded-3xl shadow-2xl border border-white/20 backdrop-blur-xl 
            transform transition-all duration-500 translate-x-full opacity-0 pointer-events-auto
            ${type === 'urgent' ? 'bg-red-600 text-white' : 'bg-white text-black'}
        `;

        toast.innerHTML = `
            <div class="flex items-start gap-4">
                <div class="w-10 h-10 rounded-2xl flex items-center justify-center ${type === 'urgent' ? 'bg-white/20' : 'bg-red-50 text-red-600'}">
                    <span class="material-symbols-outlined text-xl">${type === 'urgent' ? 'warning' : 'notifications'}</span>
                </div>
                <div class="flex-1">
                    <p class="text-xs font-black uppercase tracking-widest ${type === 'urgent' ? 'text-white/80' : 'text-gray-400'} mb-1">${title}</p>
                    <p class="text-sm font-bold leading-tight">${message}</p>
                </div>
            </div>
        `;

        document.getElementById('atelier-notification-container').appendChild(toast);

        // Animate in
        setTimeout(() => {
            toast.classList.remove('translate-x-full', 'opacity-0');
        }, 100);

        // Update bell icon dot
        const bell = document.querySelector('.material-symbols-outlined[data-icon="notifications"]');
        if (bell) {
            const dot = bell.querySelector('span') || document.createElement('span');
            dot.className = 'absolute -top-1 -right-1 w-2 h-2 bg-primary rounded-full border-2 border-white';
            bell.appendChild(dot);
        }

        // Auto remove
        setTimeout(() => {
            toast.classList.add('translate-x-full', 'opacity-0');
            setTimeout(() => toast.remove(), 500);
        }, duration);
    },

    sendRequest(branchName) {
        this.show({
            title: 'System Alert',
            message: `Urgent stock request forwarded to ${branchName}.`,
            type: 'info'
        });

        // Simulate a response after 3 seconds
        setTimeout(() => {
            this.show({
                title: 'Urgent Request',
                message: `Branch Manager at ${branchName} has acknowledged your request.`,
                type: 'urgent'
            });
        }, 3000);
    }
};

// Initialize on load
window.addEventListener('DOMContentLoaded', () => AtelierNotifications.init());
