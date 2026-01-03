import requests
import sys
import json
from datetime import datetime

class VaelisAPITester:
    def __init__(self, base_url="https://smartagent-hub-18.preview.emergentagent.com"):
        self.base_url = base_url
        self.token = None
        self.user_id = None
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []

    def log_test(self, name, success, details=""):
        """Log test result"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
            print(f"✅ {name} - PASSED")
        else:
            print(f"❌ {name} - FAILED: {details}")
        
        self.test_results.append({
            "test": name,
            "success": success,
            "details": details
        })

    def run_test(self, name, method, endpoint, expected_status, data=None, headers=None):
        """Run a single API test"""
        url = f"{self.base_url}/{endpoint}"
        test_headers = {'Content-Type': 'application/json'}
        
        if self.token:
            test_headers['Authorization'] = f'Bearer {self.token}'
        
        if headers:
            test_headers.update(headers)

        try:
            if method == 'GET':
                response = requests.get(url, headers=test_headers, timeout=30)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=test_headers, timeout=30)
            elif method == 'PUT':
                response = requests.put(url, json=data, headers=test_headers, timeout=30)
            elif method == 'DELETE':
                response = requests.delete(url, headers=test_headers, timeout=30)

            success = response.status_code == expected_status
            
            if success:
                self.log_test(name, True)
                try:
                    return True, response.json()
                except:
                    return True, response.text
            else:
                self.log_test(name, False, f"Expected {expected_status}, got {response.status_code}: {response.text}")
                return False, {}

        except Exception as e:
            self.log_test(name, False, f"Exception: {str(e)}")
            return False, {}

    def test_auth_register(self):
        """Test user registration"""
        test_email = f"test_{datetime.now().strftime('%H%M%S')}@vaelis.com"
        test_data = {
            "email": test_email,
            "name": "Test User",
            "password": "TestPass123!"
        }
        
        success, response = self.run_test(
            "User Registration",
            "POST",
            "api/auth/register",
            200,
            data=test_data
        )
        
        if success and 'token' in response:
            self.token = response['token']
            self.user_id = response['user']['id']
            return True
        return False

    def test_auth_login(self):
        """Test user login with existing credentials"""
        login_data = {
            "email": "test@vaelis.com",
            "password": "TestPass123!"
        }
        
        success, response = self.run_test(
            "User Login",
            "POST",
            "api/auth/login",
            200,
            data=login_data
        )
        
        if success and 'token' in response:
            self.token = response['token']
            self.user_id = response['user']['id']
            return True
        return False

    def test_auth_me(self):
        """Test get current user"""
        success, response = self.run_test(
            "Get Current User",
            "GET",
            "api/auth/me",
            200
        )
        return success

    def test_dashboard_stats(self):
        """Test dashboard stats endpoint"""
        success, response = self.run_test(
            "Dashboard Stats",
            "GET",
            "api/dashboard/stats",
            200
        )
        
        if success:
            required_fields = ['agents', 'runs', 'tools', 'intelligence_score']
            for field in required_fields:
                if field not in response:
                    self.log_test(f"Dashboard Stats - {field} field", False, f"Missing {field} in response")
                    return False
            self.log_test("Dashboard Stats - All Fields Present", True)
        
        return success

    def test_agents_crud(self):
        """Test agent CRUD operations"""
        # Create agent
        agent_data = {
            "name": "Test Agent",
            "description": "A test agent for API testing",
            "category": "general",
            "prompt": "You are a helpful test agent.",
            "memory_scope": "conversation"
        }
        
        success, response = self.run_test(
            "Create Agent",
            "POST",
            "api/agents",
            200,
            data=agent_data
        )
        
        if not success:
            return False
        
        agent_id = response.get('id')
        if not agent_id:
            self.log_test("Create Agent - ID in Response", False, "No agent ID in response")
            return False
        
        # Get agents list
        success, response = self.run_test(
            "Get Agents List",
            "GET",
            "api/agents",
            200
        )
        
        if not success:
            return False
        
        # Get specific agent
        success, response = self.run_test(
            "Get Specific Agent",
            "GET",
            f"api/agents/{agent_id}",
            200
        )
        
        if not success:
            return False
        
        # Update agent
        updated_data = {
            "name": "Updated Test Agent",
            "description": "Updated description",
            "category": "general",
            "prompt": "You are an updated test agent.",
            "memory_scope": "conversation"
        }
        
        success, response = self.run_test(
            "Update Agent",
            "PUT",
            f"api/agents/{agent_id}",
            200,
            data=updated_data
        )
        
        if not success:
            return False
        
        # Delete agent
        success, response = self.run_test(
            "Delete Agent",
            "DELETE",
            f"api/agents/{agent_id}",
            200
        )
        
        return success

    def test_tools_endpoint(self):
        """Test tools endpoint"""
        success, response = self.run_test(
            "Get Tools List",
            "GET",
            "api/tools",
            200
        )
        
        if success:
            if not isinstance(response, list):
                self.log_test("Tools List - Array Response", False, "Response is not an array")
                return False
            
            if len(response) == 0:
                self.log_test("Tools List - Has Tools", False, "No tools returned")
                return False
            
            # Check tool structure
            tool = response[0]
            required_fields = ['id', 'name', 'category', 'description', 'icon']
            for field in required_fields:
                if field not in tool:
                    self.log_test(f"Tools List - {field} field", False, f"Missing {field} in tool")
                    return False
            
            self.log_test("Tools List - Structure Valid", True)
            
            # Check for specific tools
            tool_ids = [tool['id'] for tool in response]
            if 'image-gen' not in tool_ids:
                self.log_test("Tools List - Image Generator Present", False, "Image generator tool not found")
                return False
            
            self.log_test("Tools List - Image Generator Present", True)
        
        return success

    def test_image_generation(self):
        """Test image generation tool"""
        image_data = {
            "prompt": "A futuristic AI interface with neon purple and cyan colors"
        }
        
        success, response = self.run_test(
            "Image Generation Tool",
            "POST",
            "api/tools/image-gen/execute",
            200,
            data=image_data
        )
        
        if success:
            if 'success' not in response:
                self.log_test("Image Generation - Success Field", False, "No success field in response")
                return False
            
            if response.get('success'):
                if 'images' not in response:
                    self.log_test("Image Generation - Images Field", False, "No images field in response")
                    return False
                self.log_test("Image Generation - Images Generated", True)
            else:
                self.log_test("Image Generation - Success Status", False, f"Generation failed: {response.get('message', 'Unknown error')}")
                return False
        
        return success

    def test_intelligence_analysis(self):
        """Test intelligence analysis"""
        analysis_data = {
            "text": "The stock market is showing signs of volatility due to recent economic indicators.",
            "analysis_type": "general"
        }
        
        success, response = self.run_test(
            "Intelligence Analysis - General",
            "POST",
            "api/intelligence/analyze",
            200,
            data=analysis_data
        )
        
        if success:
            required_fields = ['analysis', 'type']
            for field in required_fields:
                if field not in response:
                    self.log_test(f"Intelligence Analysis - {field} field", False, f"Missing {field} in response")
                    return False
            self.log_test("Intelligence Analysis - Structure Valid", True)
        
        if not success:
            return False
        
        # Test bias detection
        bias_data = {
            "text": "This investment is definitely going to make you rich quickly with no risk.",
            "analysis_type": "bias"
        }
        
        success, response = self.run_test(
            "Intelligence Analysis - Bias Detection",
            "POST",
            "api/intelligence/analyze",
            200,
            data=bias_data
        )
        
        return success

    def run_all_tests(self):
        """Run all API tests"""
        print("🚀 Starting Vaelis API Testing...")
        print(f"🔗 Base URL: {self.base_url}")
        print("=" * 60)
        
        # Test registration first
        if not self.test_auth_register():
            print("❌ Registration failed, trying login...")
            if not self.test_auth_login():
                print("❌ Both registration and login failed, stopping tests")
                return False
        
        # Test authenticated endpoints
        self.test_auth_me()
        self.test_dashboard_stats()
        self.test_agents_crud()
        self.test_tools_endpoint()
        
        # Test AI integrations (these might take longer)
        print("\n🧠 Testing AI Integrations...")
        self.test_intelligence_analysis()
        self.test_image_generation()
        
        # Print summary
        print("\n" + "=" * 60)
        print(f"📊 Tests completed: {self.tests_passed}/{self.tests_run}")
        print(f"✅ Success rate: {(self.tests_passed/self.tests_run)*100:.1f}%")
        
        if self.tests_passed == self.tests_run:
            print("🎉 All tests passed!")
            return True
        else:
            print("⚠️  Some tests failed. Check details above.")
            return False

def main():
    tester = VaelisAPITester()
    success = tester.run_all_tests()
    
    # Save test results
    with open('/app/test_reports/backend_test_results.json', 'w') as f:
        json.dump({
            'timestamp': datetime.now().isoformat(),
            'total_tests': tester.tests_run,
            'passed_tests': tester.tests_passed,
            'success_rate': (tester.tests_passed/tester.tests_run)*100 if tester.tests_run > 0 else 0,
            'results': tester.test_results
        }, f, indent=2)
    
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())