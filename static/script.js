// Tableau Extensions API integration and chat functionality

let tableauExtension = null;
let currentContext = {
    workbookName: null,
    viewName: null,
    viewLuid: null
};

// Configure handler required because manifest declares <configure-context-menu-item/>
async function onConfigure() {
    try {
        if (!window.tableau || !tableau.extensions || !tableau.extensions.ui) return;
        await tableau.extensions.ui.displayDialogAsync('about:blank', '', { height: 200, width: 300 });
    } catch (e) {
        console.warn('Configure dialog failed to open:', e);
    }
}

// Initialize Tableau Extension
async function initializeTableauExtension() {
    try {
        tableauExtension = await window.tableau.extensions.initializeAsync({
            configure: onConfigure,
            contextMenuItems: []
        });
        
        // Get current workbook and view information
        const workbook = tableauExtension.workbook;
        const activeSheet = workbook.activeSheet;
        
        // Update current context (handle dashboard vs worksheet)
        currentContext.workbookName = workbook.name;
        currentContext.viewName = activeSheet.name;
        currentContext.viewLuid = null;
        try {
            if (activeSheet && activeSheet.worksheetId) {
                currentContext.viewLuid = activeSheet.worksheetId;
            }
        } catch (_) {
            // Some sheet types don't expose worksheetId; ignore
        }
        
        console.log('Tableau Extension initialized:', currentContext);
        
        // Update UI to show current context
        updateContextDisplay();
        
        // Listen for sheet changes
        workbook.addEventListener(tableau.TableauEventType.SheetChanged, async () => {
            const updatedActiveSheet = workbook.activeSheet;
            currentContext.viewName = updatedActiveSheet.name;
            currentContext.viewLuid = null;
            try {
                if (updatedActiveSheet && updatedActiveSheet.worksheetId) {
                    currentContext.viewLuid = updatedActiveSheet.worksheetId;
                }
            } catch (_) {}
            updateContextDisplay();
        });
        
    } catch (error) {
        console.error('Failed to initialize Tableau Extension:', error);
        // Fallback to manual input mode
        showManualInputMode();
    }
}

function updateContextDisplay() {
    const contextDiv = document.getElementById('contextInfo');
    if (contextDiv) {
        contextDiv.innerHTML = `
            <strong>Current Context:</strong><br>
            📊 Workbook: ${currentContext.workbookName || 'Unknown'}<br>
            📈 View: ${currentContext.viewName || 'Unknown'}
        `;
    }
}

function showManualInputMode() {
    const contextDiv = document.getElementById('contextInfo');
    if (contextDiv) {
        contextDiv.innerHTML = `
            <strong>Manual Mode:</strong><br>
            <input type="text" id="workbookInput" placeholder="Workbook Name" style="margin: 5px 0;">
            <input type="text" id="viewInput" placeholder="View Name (optional)" style="margin: 5px 0;">
        `;
    }
}

// Simple chat functionality
async function sendMessage() {
    const input = document.getElementById('messageInput');
    const message = input.value.trim();
    
    // Don't send empty messages
    if (!message) return;

    // Add user message to chat
    addMessage(message, 'user');
    input.value = '';
    
    // Disable button while processing
    const btn = document.getElementById('sendBtn');
    btn.disabled = true;
    btn.textContent = 'Thinking...';

    try {
        // Prepare request payload with context
        const requestPayload = {
            message: message
        };
        
        // Add context information if available
        if (currentContext.viewLuid) {
            requestPayload.view_luid = currentContext.viewLuid;
        } else if (currentContext.workbookName) {
            requestPayload.workbook_name = currentContext.workbookName;
            if (currentContext.viewName) {
                requestPayload.view_name = currentContext.viewName;
            }
        } else {
            // Manual input mode
            const workbookInput = document.getElementById('workbookInput');
            const viewInput = document.getElementById('viewInput');
            if (workbookInput && workbookInput.value.trim()) {
                requestPayload.workbook_name = workbookInput.value.trim();
                if (viewInput && viewInput.value.trim()) {
                    requestPayload.view_name = viewInput.value.trim();
                }
            }
        }

        // Send message to the API
        const response = await fetch('/chat', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify(requestPayload)
        });

        const data = await response.json();
        
        if (response.ok) {
            addMessage(data.response, 'bot');
            
            // Show datasource info if available
            if (data.datasource_info) {
                addMessage(`ℹ️ Using datasource: ${data.datasource_info.datasource_name || 'Unknown'}`, 'info');
            }
        } else {
            addMessage(data?.detail || 'Sorry, something went wrong! Please try again.', 'bot');
        }
        
    } catch (error) {
        console.error('Error:', error);
        addMessage('Sorry, I couldn\'t connect to the server. Please try again.', 'bot');
    }
    
    // Re-enable the send button
    btn.disabled = false;
    btn.textContent = 'Send';
}

function addMessage(text, type) {
    const chatBox = document.getElementById('chatBox');
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${type}`;
    messageDiv.innerHTML = text.replace(/\n/g, '<br>');
    chatBox.appendChild(messageDiv);
    
    // Scroll to bottom
    chatBox.scrollTop = chatBox.scrollHeight;
}

function handleEnter(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
        event.preventDefault();
        sendMessage();
    }
}

// Focus on input when page loads
document.addEventListener('DOMContentLoaded', function() {
    document.getElementById('messageInput').focus();
    
    // Initialize Tableau Extension
    if (window.tableau && window.tableau.extensions) {
        initializeTableauExtension();
    } else {
        console.log('Tableau Extensions API not available, running in standalone mode');
        showManualInputMode();
    }
});