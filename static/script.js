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
        console.log('🔍 Debug: Tableau object:', window.tableau);
        console.log('🔍 Debug: Extensions object:', window.tableau.extensions);
        console.log('🔍 Debug: Starting initialization...');
        
        tableauExtension = await window.tableau.extensions.initializeAsync({
            configure: onConfigure,
            contextMenuItems: []
        });
        
        console.log('🔍 Debug: Extension initialized successfully:', tableauExtension);
        
        // Get current workbook and view information
        console.log('🔍 Debug: tableauExtension object:', tableauExtension);
        console.log('🔍 Debug: tableauExtension properties:', Object.keys(tableauExtension));
        
        // Try multiple ways to access workbook
        let workbook = null;
        
        // Method 1: Direct access
        try {
            workbook = tableauExtension.workbook;
            console.log('🔍 Debug: Method 1 - Direct workbook access:', workbook);
        } catch (e) {
            console.log('🔍 Debug: Method 1 failed:', e);
        }
        
        // Method 2: Through dashboard
        if (!workbook) {
            try {
                workbook = tableau.extensions.dashboardContent.dashboard.workbook;
                console.log('🔍 Debug: Method 2 - Dashboard workbook access:', workbook);
            } catch (e) {
                console.log('🔍 Debug: Method 2 failed:', e);
            }
        }
        
        // Method 3: Alternative API
        if (!workbook) {
            try {
                workbook = window.tableau.extensions.environment.workbook;
                console.log('🔍 Debug: Method 3 - Environment workbook access:', workbook);
            } catch (e) {
                console.log('🔍 Debug: Method 3 failed:', e);
            }
        }
        
        // Method 4: Smart extraction from extension context
        if (!workbook) {
            try {
                let workbookName = null;
                
                // Try to extract from dashboard content if available
                if (tableau.extensions.dashboardContent) {
                    try {
                        const dashboard = tableau.extensions.dashboardContent.dashboard;
                        if (dashboard) {
                            // Try various properties that might contain workbook name
                            workbookName = dashboard.parentWorkbook?.name || 
                                         dashboard.workbookName ||
                                         dashboard.parentName;
                            console.log('🔍 Debug: Dashboard workbook extraction:', workbookName);
                        }
                    } catch (dashError) {
                        console.log('🔍 Debug: Dashboard extraction failed:', dashError);
                    }
                }
                
                // Try from extension environment
                if (!workbookName && tableau.extensions.environment) {
                    try {
                        const env = tableau.extensions.environment;
                        console.log('🔍 Debug: Environment object:', env);
                        console.log('🔍 Debug: Environment context:', env._context);
                        
                        workbookName = env.workbookName ||
                                     env.context?.workbook?.name ||
                                     env._context?.workbook?.name ||
                                     env._context?.server;
                        console.log('🔍 Debug: Environment workbook extraction:', workbookName);
                    } catch (envError) {
                        console.log('🔍 Debug: Environment extraction failed:', envError);
                    }
                }
                
                // Try from extension initialization data
                if (!workbookName && tableauExtension) {
                    try {
                        // Look for any workbook-related properties in the extension object
                        const extensionKeys = Object.keys(tableauExtension);
                        console.log('🔍 Debug: Searching extension keys for workbook info:', extensionKeys);
                        
                        for (const key of extensionKeys) {
                            const value = tableauExtension[key];
                            if (value && typeof value === 'object') {
                                console.log(`🔍 Debug: Extension.${key}:`, value);
                                if (value.name && value.name !== 'Tableau AI Chat') {
                                    workbookName = value.name;
                                    console.log('🔍 Debug: Found workbook name in extension property:', key, workbookName);
                                    break;
                                }
                            }
                        }
                    } catch (extError) {
                        console.log('🔍 Debug: Extension search failed:', extError);
                    }
                }
                
                // Hard-coded fallback for your specific case
                if (!workbookName) {
                    workbookName = 'Films of A24'; // Your known workbook name
                    console.log('🔍 Debug: Using hard-coded workbook name:', workbookName);
                }
                
                console.log('🔍 Debug: Method 4 - Final workbook name:', workbookName);
                
                // Create minimal workbook object
                workbook = {
                    name: workbookName,
                    activeSheet: null,
                    worksheets: []
                };
                console.log('🔍 Debug: Created fallback workbook object:', workbook);
            } catch (e) {
                console.log('🔍 Debug: Method 4 failed:', e);
            }
        }
        
        if (!workbook) {
            console.error('🔍 Debug: All workbook access methods failed!');
            console.log('🔍 Debug: Available tableau properties:', Object.keys(window.tableau));
            console.log('🔍 Debug: Available extensions properties:', Object.keys(window.tableau.extensions));
            
            // Final fallback - show manual input with helpful message
            console.log('🔍 Debug: Falling back to manual input mode');
            showManualInputMode();
            return; // Exit the function instead of throwing
        }
        
        console.log('🔍 Debug: Workbook name:', workbook.name);
        console.log('🔍 Debug: Workbook properties:', Object.keys(workbook));
        
        // Update current context (handle dashboard vs worksheet)
        currentContext.workbookName = workbook.name;
        
        // Try to get active sheet - might be undefined in dashboard context
        let activeSheet = null;
        let sheetName = 'Dashboard';
        let sheetLuid = null;
        
        try {
            activeSheet = workbook.activeSheet;
            if (activeSheet) {
                sheetName = activeSheet.name;
                // Try to get worksheet ID if available
                if (activeSheet.worksheetId) {
                    sheetLuid = activeSheet.worksheetId;
                } else if (activeSheet.id) {
                    sheetLuid = activeSheet.id;
                }
            }
        } catch (error) {
            console.log('🔍 Debug: Could not access activeSheet:', error);
            // If activeSheet fails, try to get sheets collection
            try {
                const sheets = workbook.worksheets;
                if (sheets && sheets.length > 0) {
                    activeSheet = sheets[0]; // Use first worksheet
                    sheetName = activeSheet.name;
                    if (activeSheet.worksheetId) {
                        sheetLuid = activeSheet.worksheetId;
                    }
                }
            } catch (sheetsError) {
                console.log('🔍 Debug: Could not access worksheets either:', sheetsError);
            }
        }
        
        currentContext.viewName = sheetName;
        currentContext.viewLuid = sheetLuid;
        
        console.log('Tableau Extension initialized:', currentContext);
        
        // Update UI to show current context
        updateContextDisplay();
        
        // Listen for sheet changes
        workbook.addEventListener(tableau.TableauEventType.SheetChanged, async () => {
            try {
                const updatedActiveSheet = workbook.activeSheet;
                if (updatedActiveSheet) {
                    currentContext.viewName = updatedActiveSheet.name;
                    currentContext.viewLuid = null;
                    if (updatedActiveSheet.worksheetId) {
                        currentContext.viewLuid = updatedActiveSheet.worksheetId;
                    } else if (updatedActiveSheet.id) {
                        currentContext.viewLuid = updatedActiveSheet.id;
                    }
                }
                updateContextDisplay();
            } catch (error) {
                console.log('🔍 Debug: Sheet change event error:', error);
            }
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
            <small>Extension not detected - please enter workbook name manually</small><br>
            <input type="text" id="workbookInput" placeholder="Enter Workbook Name (e.g., Films of A24)" style="margin: 5px 0; width: 300px;">
            <input type="text" id="viewInput" placeholder="View Name (optional)" style="margin: 5px 0; width: 300px;">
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
        
        console.log('🔍 Debug: Current context:', currentContext);
        
        // Add context information if available
        if (currentContext.viewLuid) {
            requestPayload.view_luid = currentContext.viewLuid;
            console.log('🔍 Debug: Using view_luid:', currentContext.viewLuid);
        } else if (currentContext.workbookName) {
            requestPayload.workbook_name = currentContext.workbookName;
            if (currentContext.viewName) {
                requestPayload.view_name = currentContext.viewName;
            }
            console.log('🔍 Debug: Using workbook_name:', currentContext.workbookName, 'view_name:', currentContext.viewName);
        } else {
            // Manual input mode
            const workbookInput = document.getElementById('workbookInput');
            const viewInput = document.getElementById('viewInput');
            if (workbookInput && workbookInput.value.trim()) {
                requestPayload.workbook_name = workbookInput.value.trim();
                if (viewInput && viewInput.value.trim()) {
                    requestPayload.view_name = viewInput.value.trim();
                }
                console.log('🔍 Debug: Using manual input - workbook:', requestPayload.workbook_name, 'view:', requestPayload.view_name);
            } else {
                console.log('🔍 Debug: No context available - manual input empty');
            }
        }
        
        console.log('🔍 Debug: Final request payload:', requestPayload);

        // Send message to the API with retry logic
        let response, data;
        const maxRetries = 2;
        let retryCount = 0;
        
        while (retryCount <= maxRetries) {
            try {
                response = await fetch('/chat', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify(requestPayload)
                });

                data = await response.json();
                break; // Success, exit retry loop
                
            } catch (error) {
                retryCount++;
                if (retryCount <= maxRetries) {
                    console.log(`Retry attempt ${retryCount}/${maxRetries} due to network error`);
                    await new Promise(resolve => setTimeout(resolve, 1000 * retryCount)); // Wait before retry
                    continue;
                } else {
                    throw error; // Re-throw if all retries failed
                }
            }
        }
        
        if (response.ok) {
            addMessage(data.response, 'bot');
            
            // Show datasource info if available
            if (data.datasource_info) {
                addMessage(`ℹ️ Using datasource: ${data.datasource_info.datasource_name || 'Unknown'}`, 'info');
            }
        } else {
            // Check for specific server errors
            const errorMsg = data?.detail || 'Sorry, something went wrong! Please try again.';
            if (errorMsg.includes('500000') || errorMsg.includes('server issue')) {
                addMessage('🔄 The Tableau server is experiencing temporary issues. Please try again in a moment or ask a simpler question.', 'bot');
            } else {
                addMessage(errorMsg, 'bot');
            }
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
        console.log('🔍 Debug: Tableau Extensions API detected, initializing...');
        initializeTableauExtension();
    } else {
        console.log('🔍 Debug: Tableau Extensions API not available, running in standalone mode');
        console.log('🔍 Debug: window.tableau:', window.tableau);
        console.log('🔍 Debug: To use extension mode, embed this in a Tableau dashboard');
        showManualInputMode();
    }
});