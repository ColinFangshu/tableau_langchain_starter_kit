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
        tooling_llm_model="gpt-4.1-nano",
        model_provider="openai"
    )

    # Create the agent
    llm = ChatOpenAI(model="gpt-4.1", temperature=0)
    tools = [analyze_datasource]

    return create_react_agent(
        model=llm, 
        tools=tools,
        prompt=AGENT_SYSTEM_PROMPT
    )

# Initialize datasource finder
datasource_finder = TableauDatasourceFinder()

@app.get("/")
def home():
    """Serve the main HTML page"""
    return FileResponse('static/index.html')

@app.get("/index.html")
def static_index():
    return FileResponse('static/index.html')

@app.post("/chat")
def chat(request: ChatRequest) -> ChatResponse:
    """Handle chat messages - this is where the AI magic happens"""
    try:
        # Find datasource based on context
        datasource_info = None
        
        if request.view_luid:
            # If view LUID is provided, use it to find datasource
            datasource_info = datasource_finder.find_datasource_by_view_luid(request.view_luid)
        elif request.workbook_name:
            # If workbook name is provided, use it to find datasource
            datasource_info = datasource_finder.find_datasource_by_workbook(
                request.workbook_name, 
                request.view_name
            )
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
        
        if not datasource_info or 'datasource_luid' not in datasource_info:
            raise HTTPException(
                status_code=404, 
                detail="Could not find datasource for the provided context"
            )
        
        # Create agent with the found datasource
        agent = setup_agent(datasource_info['datasource_luid'])
        
        # Use your existing agent logic
        messages = {"messages": [("user", request.message)]}
        
        # Get response from agent
        response_text = ""
        for chunk in agent.stream(messages, config=config, stream_mode="values"):
            if 'messages' in chunk and chunk['messages']:
                latest_message = chunk['messages'][-1]
                if hasattr(latest_message, 'content'):
                    response_text = latest_message.content
        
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