# Dynamic Datasource Detection for Tableau LangChain Starter Kit

## Overview

This enhancement makes the Tableau LangChain Starter Kit significantly more scalable by automatically detecting the data source based on the current Tableau workbook and view context, eliminating the need to hardcode `DATASOURCE_LUID` in your `.env` file.

## Key Features

### 🚀 **Automatic Context Detection**
- **Tableau Extensions API Integration**: Automatically detects current workbook and view when running as a Tableau extension
- **Real-time Updates**: Responds to sheet changes within the workbook
- **Fallback Support**: Gracefully handles cases where Extensions API isn't available

### 🔍 **Dynamic Datasource Resolution**
- **Workbook-based Lookup**: Finds datasources by workbook name
- **View-based Lookup**: Finds datasources by specific view/worksheet
- **LUID-based Lookup**: Direct datasource resolution using view LUID
- **Metadata API Integration**: Leverages Tableau's GraphQL Metadata API

### 🛡️ **Robust Fallback System**
- **Environment Variable Fallback**: Still supports `DATASOURCE_LUID` from `.env` if needed
- **Manual Input Mode**: Allows users to manually specify workbook/view names
- **Error Handling**: Comprehensive error handling with user-friendly messages

## How It Works

### 1. **Context Detection**
```javascript
// Automatically detects current Tableau context
const workbook = tableauExtension.workbook;
const activeSheet = workbook.activeSheet;

currentContext = {
    workbookName: workbook.name,
    viewName: activeSheet.name,
    viewLuid: activeSheet.worksheetId
};
```

### 2. **Datasource Resolution**
```python
# Backend automatically resolves datasource based on context
if request.view_luid:
    datasource_info = datasource_finder.find_datasource_by_view_luid(request.view_luid)
elif request.workbook_name:
    datasource_info = datasource_finder.find_datasource_by_workbook(
        request.workbook_name, 
        request.view_name
    )
```

### 3. **Dynamic Agent Creation**
```python
# Creates agent with the resolved datasource
agent = setup_agent(datasource_info['datasource_luid'])
```

## Installation & Setup

### 1. **Install New Dependencies**
```bash
pip install -r requirements.txt
```

### 2. **Environment Variables**
Your `.env` file should still contain:
```env
TABLEAU_DOMAIN='your Tableau Cloud or Server domain with https://'
TABLEAU_SITE='your Tableau site'
TABLEAU_JWT_CLIENT_ID='from Connected App configuration page'
TABLEAU_JWT_SECRET_ID='from Connected App configuration page'
TABLEAU_JWT_SECRET='from Connected App configuration page'
TABLEAU_API_VERSION='3.21'
TABLEAU_USER='user account for the Agent'
# DATASOURCE_LUID is now optional - used only as fallback
```

### 3. **Tableau Extensions Setup**
To use as a Tableau extension:
1. Load the extension in your Tableau workbook
2. The app will automatically detect context
3. No manual configuration needed

## Usage Modes

### **Mode 1: Tableau Extension (Recommended)**
- **Automatic**: No user input required
- **Real-time**: Updates with sheet changes
- **Seamless**: Integrated Tableau experience

### **Mode 2: Manual Input**
- **Fallback**: When Extensions API unavailable
- **Flexible**: Users specify workbook/view names
- **Standalone**: Works outside Tableau environment

### **Mode 3: Environment Variable Fallback**
- **Legacy Support**: Uses `DATASOURCE_LUID` from `.env`
- **Reliable**: Always works if configured
- **Static**: No dynamic context detection

## API Endpoints

### **POST /chat**
Enhanced chat endpoint that accepts context information:

```json
{
    "message": "Show me top customers by sales",
    "workbook_name": "Superstore",        // Optional
    "view_name": "Sales Dashboard",       // Optional
    "view_luid": "abc123-def456"         // Optional
}
```

**Priority Order:**
1. `view_luid` (highest priority)
2. `workbook_name` + `view_name`
3. `workbook_name` only
4. Environment variable fallback

## Benefits

### **Scalability**
- ✅ **No Hardcoded IDs**: Works with any workbook/datasource
- ✅ **Multi-tenant Ready**: Supports multiple users with different workbooks
- ✅ **Dynamic Deployment**: Deploy once, works everywhere

### **User Experience**
- ✅ **Zero Configuration**: Users don't need to know datasource details
- ✅ **Context Awareness**: Always uses the right data for current view
- ✅ **Seamless Integration**: Native Tableau extension experience

### **Maintenance**
- ✅ **Reduced Configuration**: No need to update `.env` for new workbooks
- ✅ **Automatic Updates**: Responds to workbook changes automatically
- ✅ **Error Reduction**: Eliminates manual datasource ID errors

## Troubleshooting

### **Common Issues**

1. **"Failed to initialize Tableau Extension"**
   - App falls back to manual input mode
   - Still fully functional, just requires manual workbook/view input

2. **"Could not find datasource for the provided context"**
   - Check workbook and view names are correct
   - Verify user has access to the specified workbook
   - Ensure datasource exists and is accessible

3. **"No datasource context provided"**
   - App requires either Tableau context or manual input
   - Check that Extensions API is properly loaded
   - Verify manual input fields are filled

### **Debug Mode**
Enable console logging to see detailed context information:
```javascript
console.log('Tableau Extension initialized:', currentContext);
```

## Migration from Static Configuration

### **Before (Static)**
```python
# Hardcoded datasource
datasource_luid=os.environ['DATASOURCE_LUID']
```

### **After (Dynamic)**
```python
# Dynamic datasource resolution
datasource_info = datasource_finder.find_datasource_by_workbook(workbook_name)
agent = setup_agent(datasource_info['datasource_luid'])
```

## Future Enhancements

- **Multi-datasource Support**: Handle workbooks with multiple datasources
- **Caching**: Cache datasource lookups for performance
- **Advanced Filtering**: Support for more complex datasource queries
- **Audit Logging**: Track datasource usage and context changes

---

This enhancement transforms your Tableau LangChain app from a single-workbook tool to a universal, scalable solution that works with any Tableau workbook and automatically adapts to user context.
