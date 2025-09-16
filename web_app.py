from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
import os
from dotenv import load_dotenv

# Import your existing components
from langsmith import Client
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent
from langchain_tableau.tools.simple_datasource_qa import initialize_simple_datasource_qa
from utilities.prompt import AGENT_SYSTEM_PROMPT
from utilities.datasource_finder import TableauDatasourceFinder

# Load environment variables
load_dotenv()

# Add LangSmith tracing
langsmith_client = Client()

config = {
    "run_name": "Tableau Langchain Web_App.py"
}

# Create FastAPI app
app = FastAPI(title="Tableau AI Chat", description="Simple AI chat interface for Tableau data")

# Serve static files (HTML, CSS, JS)
app.mount("/static", StaticFiles(directory="static"), name="static")

# Request/Response models
class ChatRequest(BaseModel):
    message: str
    workbook_name: str = None
    view_name: str = None
    view_luid: str = None

class ChatResponse(BaseModel):
    response: str
    datasource_info: dict = None

# Initialize your agent (same as your original code)
def setup_agent(datasource_luid: str):
    """Initialize the Tableau LangChain agent with a specific datasource"""
    
    # Initialize the Tableau data source tool
    analyze_datasource = initialize_simple_datasource_qa(
        domain=os.environ['TABLEAU_DOMAIN'],
        site=os.environ['TABLEAU_SITE'],
        jwt_client_id=os.environ['TABLEAU_JWT_CLIENT_ID'],
        jwt_secret_id=os.environ['TABLEAU_JWT_SECRET_ID'],
        jwt_secret=os.environ['TABLEAU_JWT_SECRET'],
        tableau_api_version=os.environ['TABLEAU_API_VERSION'],
        tableau_user=os.environ['TABLEAU_USER'],
        datasource_luid=datasource_luid,
        tooling_llm_model="gpt-4o-mini",  # Use a more stable model
        model_provider="openai"
    )

    # Create the agent
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
    tools = [analyze_datasource]

    return create_react_agent(
        model=llm, 
        tools=tools,
        prompt=AGENT_SYSTEM_PROMPT
    )

# Initialize datasource finder
datasource_finder = TableauDatasourceFinder()

# Simple in-memory caches (per-process)
# - Remember the last successfully resolved datasource
# - Track whether we've already performed a schema warm-up for a datasource
_last_datasource_info = None  # type: dict | None
_schema_warm_cache = {}       # key: datasource_luid -> bool

@app.get("/")
def home():
    """Serve the main HTML page"""
    return FileResponse('static/index.html')

@app.get("/index.html")
def static_index():
    return FileResponse('static/index.html')

@app.post("/chat")
def chat(request: ChatRequest) -> ChatResponse:
    global _last_datasource_info, _schema_warm_cache
    """Handle chat messages - this is where the AI magic happens"""
    try:
        print(f"🔍 Debug: Received chat request: {request}")
        print(f"🔍 Debug: Request workbook_name: {request.workbook_name}")
        print(f"🔍 Debug: Request view_name: {request.view_name}")
        print(f"🔍 Debug: Request view_luid: {request.view_luid}")
        print(f"🔍 Debug: Request message: {request.message}")
        
        # Find datasource based on context (prefer cached if user didn't specify a new context)
        datasource_info = None
        
        if request.view_luid:
            # If view LUID is provided, use it to find datasource
            print(f"🔍 Debug: Using view_luid: {request.view_luid}")
            datasource_info = datasource_finder.find_datasource_by_view_luid(request.view_luid)
        elif request.workbook_name:
            # If workbook name is provided, use it to find datasource
            print(f"🔍 Debug: Using workbook_name: {request.workbook_name}")
            datasource_info = datasource_finder.find_datasource_by_workbook(
                request.workbook_name
            )
            print(f"🔍 Debug: Datasource lookup result: {datasource_info}")
        elif _last_datasource_info and 'datasource_luid' in _last_datasource_info:
            # No explicit context provided: reuse last successful datasource
            datasource_info = _last_datasource_info
        else:
            # Fallback to environment variable if no context provided
            fallback_luid = os.environ.get('DATASOURCE_LUID')
            if fallback_luid:
                datasource_info = {'datasource_luid': fallback_luid}
            else:
                raise HTTPException(
                    status_code=400, 
                    detail="No datasource context provided and no fallback DATASOURCE_LUID found"
                )
        
        print(f"🔍 Debug: Final datasource_info: {datasource_info}")
        
        if not datasource_info or 'datasource_luid' not in datasource_info:
            print(f"🔍 Debug: Datasource lookup failed - datasource_info: {datasource_info}")
            raise HTTPException(
                status_code=404, 
                detail="Could not find datasource for the provided context"
            )
        
        # Cache the resolved datasource for future turns
        try:
            # Only cache if it contains a valid luid
            if datasource_info and 'datasource_luid' in datasource_info:
                _last_datasource_info = datasource_info
        except Exception:
            pass

        # Create agent with the found datasource
        agent = setup_agent(datasource_info['datasource_luid'])
        
        # Optional hidden schema discovery (first turn per datasource) - DISABLED due to VizQL errors
        # try:
        #     ds_luid = datasource_info['datasource_luid']
        #     if not _schema_warm_cache.get(ds_luid):
        #         warmup_messages = {
        #             "messages": [
        #                 ("user", "List all fields and their data types in the current datasource. Provide a compact list; no prose.")
        #             ]
        #         }
        #         for _ in agent.stream(warmup_messages, config=config, stream_mode="values"):
        #             # Discard warm-up output; intent is to prime tool with field discovery
        #             pass
        #         _schema_warm_cache[ds_luid] = True
        # except Exception:
        #     # Warm-up is best-effort; continue even if it fails
        #     pass

        # Now run the user's question with a light control hint to avoid wrong dimension aggregation
        control_hint = (
            "When writing the VizQL JSON for 'top/highest' requests: "
            "- Do not aggregate categorical fields (Country/Region); omit function or use NONE. "
            "- Sort only by the numeric measure DESC; do not add secondary sorts. "
            "- Limit to 1 and return the dimension from the same row as the top measure."
        )
        messages = {"messages": [("user", f"{control_hint}\n\n{request.message}")]} 
        
        # Get response from agent with retry logic for server errors
        response_text = ""
        max_retries = 3
        retry_delay = 2  # seconds
        
        for attempt in range(max_retries):
            try:
                for chunk in agent.stream(messages, config=config, stream_mode="values"):
                    if 'messages' in chunk and chunk['messages']:
                        latest_message = chunk['messages'][-1]
                        if hasattr(latest_message, 'content'):
                            response_text = latest_message.content
                break  # Success, exit retry loop
                
            except Exception as e:
                error_msg = str(e)
                if "500000" in error_msg or "Scope 'request' is not active" in error_msg:
                    if attempt < max_retries - 1:
                        print(f"🔍 Debug: Server error (attempt {attempt + 1}/{max_retries}), retrying in {retry_delay}s...")
                        import time
                        time.sleep(retry_delay)
                        retry_delay *= 2  # Exponential backoff
                        continue
                    else:
                        response_text = (
                            "I encountered a temporary server issue while processing your request. "
                            "This is likely a transient problem with the Tableau server. "
                            "Please try asking your question again in a moment, or try a simpler query first."
                        )
                        break
                else:
                    # Re-raise non-server errors
                    raise e
        
        print(f"🔍 Debug: Final response_text: {response_text[:200]}...")
        print(f"🔍 Debug: Final datasource_info for response: {datasource_info}")
        
        return ChatResponse(
            response=response_text,
            datasource_info=datasource_info
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error: {str(e)}")

# Run the app
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)