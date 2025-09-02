import os
from dotenv import load_dotenv

# Import LangSmith tracing (debugging in LangSmith.com)
from langsmith import Client

# Langgraph packages
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent
from langchain_tableau.tools.simple_datasource_qa import initialize_simple_datasource_qa

from utilities.chat import print_stream
from utilities.prompt import AGENT_SYSTEM_PROMPT
from utilities.datasource_finder import TableauDatasourceFinder

# Load environment
load_dotenv()

# Add LangSmith tracing
langsmith_client = Client()

config = {
    "run_name": "Tableau Langchain Main.py"
}

# Initialize datasource finder
datasource_finder = TableauDatasourceFinder()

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
        model = llm, 
        tools = tools,
        prompt=AGENT_SYSTEM_PROMPT
    )

# Example usage with dynamic datasource finding
def main():
    # Example: Find datasource by workbook name
    workbook_name = "Superstore"  # You can change this or make it interactive
    
    try:
        print(f"🔍 Looking for datasource in workbook: {workbook_name}")
        
        # Find datasource information
        datasource_info = datasource_finder.find_datasource_by_workbook(workbook_name)
        
        if datasource_info:
            print(f"✅ Found datasource: {datasource_info['datasource_name']}")
            print(f"📊 LUID: {datasource_info['datasource_luid']}")
            print(f"📈 View: {datasource_info['view_name']}")
            
            # Create agent with the found datasource
            agent = setup_agent(datasource_info['datasource_luid'])
            
            # Example prompt
            your_prompt = 'Show Me the Top Customers by Sales'
            print(f"\n🤖 Running agent with prompt: {your_prompt}")
            
            # Run the agent
            messages = {"messages": [("user", your_prompt)]}
            print_stream(agent.stream(messages, config=config, stream_mode="values"))
            
        else:
            print(f"❌ No datasource found for workbook: {workbook_name}")
            
    except Exception as e:
        print(f"❌ Error: {str(e)}")
        print("\n💡 Make sure your .env file has all required Tableau credentials")

if __name__ == "__main__":
    main()

