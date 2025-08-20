// Global JavaScript for WhatsApp Automation

// Format phone number input
function formatPhoneNumber(input) {
    let value = input.value.replace(/\D/g, '');
    if (value.length === 10) {
        value = '91' + value;
    }
    if (value.length > 0 && !value.startsWith('+')) {
        value = '+' + value;
    }
    input.value = value;
}

// Validate phone number
function validatePhoneNumber(phone) {
    const cleaned = phone.replace(/\D/g, '');
    return cleaned.length >= 10 && cleaned.length <= 15;
}

// Auto-format phone inputs
document.addEventListener('DOMContentLoaded', function() {
    const phoneInputs = document.querySelectorAll('input[type="tel"]');
    phoneInputs.forEach(input => {
        input.addEventListener('blur', function() {
            formatPhoneNumber(this);
        });
        
        input.addEventListener('input', function() {
            // Remove invalid characters as user types
            this.value = this.value.replace(/[^+\d]/g, '');
        });
    });
});

// Auto-dismiss alerts after 5 seconds
document.addEventListener('DOMContentLoaded', function() {
    const alerts = document.querySelectorAll('.alert-dismissible');
    alerts.forEach(alert => {
        setTimeout(() => {
            if (alert) {
                const closeButton = alert.querySelector('.btn-close');
                if (closeButton) {
                    closeButton.click();
                }
            }
        }, 5000);
    });
});

// Confirm destructive actions
document.addEventListener('click', function(e) {
    if (e.target.classList.contains('btn-danger') || 
        e.target.closest('.btn-danger')) {
        const action = e.target.textContent.trim().toLowerCase();
        if (action.includes('delete') || action.includes('cancel') || action.includes('remove')) {
            if (!confirm('Are you sure you want to perform this action?')) {
                e.preventDefault();
                return false;
            }
        }
    }
});

// Utility functions
const Utils = {
    // Format date for display
    formatDate: function(dateString) {
        const date = new Date(dateString);
        return date.toLocaleString();
    },
    
    // Show loading state
    showLoading: function(element, text = 'Loading...') {
        element.disabled = true;
        element.innerHTML = `<div class="spinner-border spinner-border-sm me-2"></div>${text}`;
    },
    
    // Hide loading state
    hideLoading: function(element, originalText) {
        element.disabled = false;
        element.innerHTML = originalText;
    },
    
    // Show toast notification
    showToast: function(message, type = 'info') {
        // Create toast element if it doesn't exist
        let toastContainer = document.getElementById('toast-container');
        if (!toastContainer) {
            toastContainer = document.createElement('div');
            toastContainer.id = 'toast-container';
            toastContainer.className = 'position-fixed top-0 end-0 p-3';
            toastContainer.style.zIndex = '11';
            document.body.appendChild(toastContainer);
        }
        
        const toast = document.createElement('div');
        toast.className = `toast show`;
        toast.innerHTML = `
            <div class="toast-header">
                <strong class="me-auto">Notification</strong>
                <button type="button" class="btn-close" data-bs-dismiss="toast"></button>
            </div>
            <div class="toast-body">
                ${message}
            </div>
        `;
        
        toastContainer.appendChild(toast);
        
        // Auto-remove after 5 seconds
        setTimeout(() => {
            toast.remove();
        }, 5000);
    }
};

// Export utils to global scope
window.Utils = Utils;
