import os
import requests
import json
from typing import Optional, Dict, Any
from dotenv import load_dotenv

load_dotenv()

class TableauDatasourceFinder:
    """Utility class to find Tableau datasources based on workbook and view context"""
    
    def __init__(self):
        self.domain = (os.environ.get('TABLEAU_DOMAIN') or '').rstrip('/')
        self.site = os.environ.get('TABLEAU_SITE')
        self.jwt_client_id = os.environ.get('TABLEAU_JWT_CLIENT_ID')
        self.jwt_secret_id = os.environ.get('TABLEAU_JWT_SECRET_ID')
        self.jwt_secret = os.environ.get('TABLEAU_JWT_SECRET')
        self.api_version = os.environ.get('TABLEAU_API_VERSION', '3.21')
        self.user = os.environ.get('TABLEAU_USER')
        
        if not all([self.domain, self.site, self.jwt_client_id, self.jwt_secret_id, self.jwt_secret, self.user]):
            raise ValueError("Missing required Tableau environment variables")
    
    def get_access_token(self) -> str:
        """Get JWT access token for Tableau API"""
        try:
            # Create JWT token
            import jwt
            from datetime import datetime, timedelta
            
            payload = {
                'iss': self.jwt_client_id,
                'sub': self.user,
                'aud': 'tableau',
                'exp': datetime.utcnow() + timedelta(minutes=5),
                'scp': ['tableau:content:read', 'tableau:metadata:read']
            }
            
            # Sign JWT with secret id as key id header
            headers = { 'kid': self.jwt_secret_id }
            token = jwt.encode(payload, self.jwt_secret, algorithm='HS256', headers=headers)
            
            # Exchange JWT for access token
            token_url = f"{self.domain}/api/{self.api_version}/auth/signin"
            req_headers = { 'Content-Type': 'application/json' }
            data = {
                'credentials': {
                    'jwt': token,
                    'site': { 'contentUrl': self.site }
                }
            }
            
            response = requests.post(token_url, headers=req_headers, json=data)
            if not response.ok:
                raise Exception(f"Signin failed ({response.status_code}): {response.text}")
            
            token_data = response.json()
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

    def find_datasource_by_workbook(self, workbook_name: str, view_name: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Find datasource information based on workbook and optionally view name"""
        try:
            access_token = self.get_access_token()
            
            graphql_url = f"{self.domain}/api/{self.api_version}/metadata/graphql"
            
            query_path = os.path.join(os.path.dirname(__file__), 'find_datasource_by_workbook.gql')
            with open(query_path, 'r') as f:
                query = f.read()
            
            variables = {"workbookName": workbook_name}
            if view_name:
                variables["viewName"] = view_name
            
            headers = {
                'Content-Type': 'application/json',
                'X-Tableau-Auth': access_token
            }
            
            payload = { 'query': query, 'variables': variables }
            
            response = requests.post(graphql_url, headers=headers, json=payload)
            if not response.ok:
                raise Exception(f"GraphQL failed ({response.status_code}): {response.text}")
            result = response.json()
            
            if 'data' in result and 'tableauSites' in result['data']:
                for site in result['data']['tableauSites']:
                    if 'workbooks' in site:
                        for workbook in site['workbooks']:
                            if view_name and 'views' in workbook and workbook['views']:
                                ds = self._pick_first_datasource(workbook['views'][0])
                                if ds:
                                    return {
                                        **ds,
                                        'workbook_name': workbook.get('name'),
                                        'view_name': workbook['views'][0].get('name'),
                                        'site_name': site.get('name')
                                    }
                            ds = self._pick_first_datasource(workbook)
                            if ds:
                                return {
                                    **ds,
                                    'workbook_name': workbook.get('name'),
                                    'view_name': view_name,
                                    'site_name': site.get('name')
                                }
            return None
            
        except Exception as e:
            raise Exception(f"Failed to find datasource: {str(e)}")
    
    def find_datasource_by_view_luid(self, view_luid: str) -> Optional[Dict[str, Any]]:
        """Find datasource information based on view LUID"""
        try:
            access_token = self.get_access_token()
            
            graphql_url = f"{self.domain}/api/{self.api_version}/metadata/graphql"
            
            query = """
            query Find_Datasource_By_View_LUID($viewLuid: ID!) {
                tableauSites {
                    name
                    views(filter: { luid: $viewLuid }) {
                        name
                        luid
                        uri
                        upstreamDatasources {
                            name
                            luid
                            uri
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
