#!/usr/bin/env python3
"""
Test script for the new dynamic datasource finder functionality
"""

import os
from dotenv import load_dotenv
from utilities.datasource_finder import TableauDatasourceFinder

def test_datasource_finder():
    """Test the datasource finder functionality"""
    
    # Load environment variables
    load_dotenv()
    
    print("🧪 Testing Dynamic Datasource Finder")
    print("=" * 50)
    
    try:
        # Initialize the finder
        print("1. Initializing TableauDatasourceFinder...")
        finder = TableauDatasourceFinder()
        print("✅ Successfully initialized")
        
        # Test finding datasource by workbook name
        print("\n2. Testing workbook-based datasource lookup...")
        workbook_name = "Films of A24"  # Using a workbook owned by the same user
        
        datasource_info = finder.find_datasource_by_workbook(workbook_name)
        
        if datasource_info:
            print("✅ Found datasource!")
            print(f"   📊 Datasource Name: {datasource_info['datasource_name']}")
            print(f"   🔑 Datasource LUID: {datasource_info['datasource_luid']}")
            print(f"   📈 View Name: {datasource_info['view_name']}")
            print(f"   📚 Workbook: {datasource_info['workbook_name']}")
            print(f"   🌐 Site: {datasource_info['site_name']}")
        else:
            print(f"❌ No datasource found for workbook: {workbook_name}")
            print("   💡 Make sure the workbook name is correct and accessible")
        
        print("\n3. Testing access token generation...")
        try:
            token = finder.get_access_token()
            print(f"✅ Successfully generated access token: {token[:20]}...")
        except Exception as e:
            print(f"❌ Failed to generate access token: {str(e)}")
        
        print("\n" + "=" * 50)
        print("🎯 Test completed!")
        
        if datasource_info:
            print("\n💡 You can now use this datasource LUID in your app:")
            print(f"   DATASOURCE_LUID={datasource_info['datasource_luid']}")
        
    except Exception as e:
        print(f"❌ Test failed with error: {str(e)}")
        print("\n🔧 Troubleshooting tips:")
        print("   1. Check your .env file has all required Tableau credentials")
        print("   2. Verify your Tableau server is accessible")
        print("   3. Ensure your JWT credentials are correct")
        print("   4. Check that the workbook name exists and is accessible")

if __name__ == "__main__":
    test_datasource_finder()
