
/**
 * Toggle Password Visibility
 */
function togglePassword() {
    const input = document.getElementById('password');
    const toggle = document.getElementById('passToggle');
    if (input.type === 'password') {
        input.type = 'text';
        toggle.innerText = 'visibility_off';
    } else {
        input.type = 'password';
        toggle.innerText = 'visibility';
    }
}


/**
 * Handle System Activation (License key)
 */
function activateSystem() {
    const key = document.getElementById('licenseKey').value;
    
    if (key.length === 19) { // Simple format check: XXXX-XXXX-XXXX-XXXX
        // Success animation or feedback could go here
        window.location.href = '/branch/';
    } else if (key.trim() === "") {
        alert("Please enter a valid license key.");
    } else {
        alert("Invalid license key format. Use XXXX-XXXX-XXXX-XXXX");
    }
}

// 🖱️ Smooth Micro-interactions
document.querySelectorAll('button, a').forEach(el => {
    el.addEventListener('mousedown', () => {
        el.style.transform = 'scale(0.95)';
    });
    el.addEventListener('mouseup', () => {
        el.style.transform = '';
    });
});
