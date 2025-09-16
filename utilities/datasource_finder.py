import os
import requests
import json
from typing import Optional, Dict, Any
from dotenv import load_dotenv

# Debug: Check if .env file exists and load it
env_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env')
print(f"🔍 Debug: Looking for .env file at: {env_path}")
print(f"🔍 Debug: .env file exists: {os.path.exists(env_path)}")

load_dotenv()

# Debug: Check if environment variables are loaded
print(f"🔍 Debug: TABLEAU_DOMAIN loaded: {'Yes' if os.environ.get('TABLEAU_DOMAIN') else 'No'}")
print(f"🔍 Debug: TABLEAU_SITE loaded: {'Yes' if os.environ.get('TABLEAU_SITE') else 'No'}")
print(f"🔍 Debug: TABLEAU_USER loaded: {'Yes' if os.environ.get('TABLEAU_USER') else 'No'}")

class TableauDatasourceFinder:
    """Utility class to find Tableau datasources based on workbook and view context"""
    
    def __init__(self):
        self.domain = (os.environ.get('TABLEAU_DOMAIN') or '').rstrip('/')
        self.site = os.environ.get('TABLEAU_SITE')
        self.jwt_client_id = os.environ.get('TABLEAU_JWT_CLIENT_ID')
        self.jwt_secret_id = os.environ.get('TABLEAU_JWT_SECRET_ID')
        self.jwt_secret = os.environ.get('TABLEAU_JWT_SECRET')
        self.api_version = os.environ.get('TABLEAU_API_VERSION', '3.25')
        self.user = os.environ.get('TABLEAU_USER')
        
        # Debug: Check which variables are missing
        missing_vars = []
        if not self.domain: missing_vars.append('TABLEAU_DOMAIN')
        if not self.site: missing_vars.append('TABLEAU_SITE')
        if not self.jwt_client_id: missing_vars.append('TABLEAU_JWT_CLIENT_ID')
        if not self.jwt_secret_id: missing_vars.append('TABLEAU_JWT_SECRET_ID')
        if not self.jwt_secret: missing_vars.append('TABLEAU_JWT_SECRET')
        if not self.user: missing_vars.append('TABLEAU_USER')
        
        if missing_vars:
            raise ValueError(f"Missing required Tableau environment variables: {', '.join(missing_vars)}")
    
    def get_access_token(self) -> str:
        """Get JWT access token for Tableau API"""
        try:
            # Debug: Print environment variables (masked for security)
            print(f"🔍 Debug: Domain: {self.domain}")
            print(f"🔍 Debug: Site: {self.site}")
            print(f"🔍 Debug: User: {self.user}")
            print(f"🔍 Debug: API Version: {self.api_version}")
            print(f"🔍 Debug: Client ID: {self.jwt_client_id[:10]}..." if self.jwt_client_id else "🔍 Debug: Client ID: None")
            print(f"🔍 Debug: Secret ID: {self.jwt_secret_id[:10]}..." if self.jwt_secret_id else "🔍 Debug: Secret ID: None")
            print(f"🔍 Debug: Secret: {'***' if self.jwt_secret else 'None'}")
            
            # Create JWT token
            import jwt
            from datetime import datetime, timedelta
            
            # Generate unique JTI (JWT ID) like Postman
            import uuid
            jti = str(uuid.uuid4())
            
            payload = {
                'iss': self.jwt_client_id,
                'sub': self.user,
                'aud': 'tableau',
                'exp': int(datetime.utcnow().timestamp()) + 600,  # 10 minutes like Postman
                'jti': jti,
                'scp': [
                    "tableau:datasources:*",
                    "tableau:metrics:*",
                    "tableau:workbooks:*",
                    "tableau:groups:*",
                    "tableau:projects:*",
                    "tableau:users:*",
                    "tableau:tasks:*",
                    "tableau:views:embed",
                    "tableau:views:embed_authoring",
                    "tableau:ask_data:embed",
                    "tableau:insight_definitions_metrics:read", 
                    "tableau:insight_metrics:read",
                    "tableau:metric_subscriptions:read",
                    "tableau:insights:embed"
                ]
            }
            
            # Generate JWT using official langchain-tableau approach
            import jwt
            from datetime import datetime, timedelta, timezone
            from uuid import uuid4
            
            # Create JWT payload exactly like official auth.py
            jwt_payload = {
                "iss": self.jwt_client_id,
                "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
                "jti": str(uuid4()),
                "aud": "tableau",
                "sub": self.user,
                "scp": payload['scp']  # Use the scopes from our payload
            }
            
            # Generate JWT token using official method
            token = jwt.encode(
                jwt_payload,
                self.jwt_secret,
                algorithm="HS256",
                headers={
                    'kid': self.jwt_secret_id,
                    'iss': self.jwt_client_id
                }
            )
            
            # Debug: Show JWT components
            print(f"🔍 Debug: JWT Payload: {jwt_payload}")
            print(f"🔍 Debug: Generated Token: {token[:100]}...")
            
            # Exchange JWT for access token
            token_url = f"{self.domain}/api/{self.api_version}/auth/signin"
            print(f"🔍 Debug: Token URL: {token_url}")
            
            # Use headers exactly like official auth.py
            req_headers = { 
                'Content-Type': 'application/json',
                'Accept': 'application/json'
            }
            data = {
                'credentials': {
                    'jwt': token,
                    'site': { 'contentUrl': self.site }
                }
            }
            print(f"🔍 Debug: Request data: {data}")
            
            response = requests.post(token_url, headers=req_headers, json=data)
            print(f"🔍 Debug: Response status: {response.status_code}")
            print(f"🔍 Debug: Response headers: {dict(response.headers)}")
            print(f"🔍 Debug: Response content type: {response.headers.get('content-type', 'Unknown')}")
            
            if not response.ok:
                raise Exception(f"Signin failed ({response.status_code}): {response.text}")
            
            # Check if response has content before parsing JSON
            if not response.text.strip():
                raise Exception(f"Empty response from server. Status: {response.status_code}, URL: {token_url}")
            
            # Check if response is XML (authentication error)
            if response.text.strip().startswith('<?xml'):
                # Parse XML error response
                try:
                    import xml.etree.ElementTree as ET
                    root = ET.fromstring(response.text)
                    error_msg = "Unknown XML error"
                    error_code = "Unknown"
                    
                    # Look for error elements
                    for elem in root.iter():
                        if elem.tag.endswith('error'):
                            error_code = elem.get('code', 'Unknown')
                            error_msg = elem.get('message', elem.text or 'Unknown error')
                            break
                        elif elem.tag.endswith('message'):
                            error_msg = elem.text or 'Unknown error'
                        elif elem.tag.endswith('code'):
                            error_code = elem.text or 'Unknown'
                    
                    print(f"🔍 Debug: XML Error Code: {error_code}")
                    print(f"🔍 Debug: XML Error Message: {error_msg}")
                    print(f"🔍 Debug: Full XML Response: {response.text}")
                    
                    raise Exception(f"Authentication failed - {error_code}: {error_msg}")
                except ET.ParseError:
                    print(f"🔍 Debug: Full XML Response: {response.text}")
                    raise Exception(f"Authentication failed - XML response: {response.text[:500]}")
            
            try:
                token_data = response.json()
            except ValueError as e:
                raise Exception(f"Invalid JSON response from server: {response.text[:200]}... Error: {str(e)}")
            
            if 'credentials' not in token_data:
                raise Exception(f"Missing 'credentials' in response: {token_data}")
            
            self.site_id = token_data['credentials']['site']['id']
            return token_data['credentials']['token']
            
        except Exception as e:
            raise Exception(f"Failed to get access token: {str(e)}")
    
    def _pick_first_datasource(self, container: dict) -> Optional[Dict[str, Any]]:
        # Prefer first upstream datasource if present
        ds_list = container.get('upstreamDatasources') or []
        if ds_list:
            ds = ds_list[0]
            return {
                'datasource_luid': ds.get('luid'),
                'datasource_name': ds.get('name')
            }
        return None

    def find_datasource_by_workbook(self, workbook_name: str) -> Optional[Dict[str, Any]]:
        """Find datasource information based on workbook name using GraphQL"""
        try:
            access_token = self.get_access_token()
            
            print(f"🔍 Debug: Using GraphQL approach for workbook: {workbook_name}")
            graphql_url = f"{self.domain}/api/metadata/graphql"
            
            query = """
            query Find_Datasource_By_Workbook($workbookName: String) {
                tableauSites {
                    name
                    workbooks(filter: { name: $workbookName }) {
                        name
                        luid
                        uri
                        upstreamDatasources {
                            name
                            luid
                            uri
                            projectName
                            description
                            owner {
                                username
                                name
                                email
                            }
                            hasActiveWarning
                            extractLastRefreshTime
                            extractLastIncrementalUpdateTime
                            extractLastUpdateTime
                        }
                    }
                }
            }
            """
            
            headers = {
                'Content-Type': 'application/json',
                'X-Tableau-Auth': access_token
            }
            payload = { 'query': query, 'variables': {'workbookName': workbook_name} }
            
            response = requests.post(graphql_url, headers=headers, json=payload)
            print(f"🔍 Debug: GraphQL response status: {response.status_code}")
            
            if not response.ok:
                print(f"🔍 Debug: GraphQL failed ({response.status_code}): {response.text}")
                raise Exception(f"GraphQL failed ({response.status_code}): {response.text}")
            
            result = response.json()
            print(f"🔍 Debug: GraphQL response: {result}")
            
            if 'data' in result and 'tableauSites' in result['data']:
                for site in result['data']['tableauSites']:
                    if 'workbooks' in site and site['workbooks']:
                        for workbook in site['workbooks']:
                            ds_list = workbook.get('upstreamDatasources') or []
                            if ds_list:
                                ds = ds_list[0]
                                print(f"🔍 Debug: Found datasource: {ds.get('name')} (LUID: {ds.get('luid')})")
                                return {
                                    'datasource_luid': ds.get('luid'),
                                    'datasource_name': ds.get('name'),
                                    'workbook_name': workbook.get('name'),
                                    'workbook_luid': workbook.get('luid'),
                                    'site_name': site.get('name'),
                                    'project_name': ds.get('projectName'),
                                    'owner': ds.get('owner', {}).get('username') if ds.get('owner') else None,
                                    'has_active_warning': ds.get('hasActiveWarning', False),
                                    'last_refresh_time': ds.get('extractLastRefreshTime'),
                                    'last_update_time': ds.get('extractLastUpdateTime')
                                }
                            else:
                                print(f"🔍 Debug: No upstream datasources found for workbook: {workbook.get('name')}")
                    else:
                        print(f"🔍 Debug: No workbooks found in site: {site.get('name')}")
            else:
                print(f"🔍 Debug: No data or tableauSites in response: {result}")
                raise Exception(f"No data found in GraphQL response: {result}")
            
            return None
            
        except Exception as e:
            raise Exception(f"Failed to find datasource by workbook: {str(e)}")
    
    def find_datasource_by_view_luid(self, view_luid: str) -> Optional[Dict[str, Any]]:
        """Find datasource information based on view LUID"""
        try:
            access_token = self.get_access_token()
            
            graphql_url = f"{self.domain}/api/metadata/graphql"
            
            query = """
            query Find_Datasource_By_View_LUID($viewLuid: ID!) {
                tableauSites {
                    name
                    views(filter: { luid: $viewLuid }) {
                        name
                        luid
                        upstreamDatasources {
                            name
                            luid
                            projectName
                            description
                        }
                    }
                }
            }
            """
            
            headers = {
                'Content-Type': 'application/json',
                'X-Tableau-Auth': access_token
            }
            payload = { 'query': query, 'variables': {'viewLuid': view_luid} }
            
            response = requests.post(graphql_url, headers=headers, json=payload)
            if not response.ok:
                raise Exception(f"GraphQL failed ({response.status_code}): {response.text}")
            result = response.json()
            
            if 'data' in result and 'tableauSites' in result['data']:
                for site in result['data']['tableauSites']:
                    if 'views' in site:
                        for view in site['views']:
                            ds_list = view.get('upstreamDatasources') or []
                            if ds_list:
                                ds = ds_list[0]
                                return {
                                    'datasource_luid': ds.get('luid'),
                                    'datasource_name': ds.get('name'),
                                    'view_name': view.get('name'),
                                    'site_name': site.get('name')
                                }
            return None
            
        except Exception as e:
            raise Exception(f"Failed to find datasource by view LUID: {str(e)}")
