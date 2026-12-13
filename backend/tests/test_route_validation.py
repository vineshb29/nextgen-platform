"""
Route Validation Test - Validates all registered routes and identifies missing endpoints
"""
import sys
from pathlib import Path
import httpx
import json

backend_path = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(backend_path))

# Import the app to inspect routes
from app.main import app

class RouteValidator:
    def __init__(self):
        self.base_url = "http://localhost:8000"
        self.results = {
            "registered_routes": [],
            "tested_routes": [],
            "missing_modules": [],
            "working_routes": [],
            "broken_routes": []
        }
    
    def get_all_routes(self):
        """Extract all registered routes from FastAPI app"""
        print("\n📋 Extracting Registered Routes...")
        routes = []
        
        for route in app.routes:
            if hasattr(route, 'methods') and hasattr(route, 'path'):
                methods = list(route.methods)
                # Filter out HEAD and OPTIONS for simplicity
                methods = [m for m in methods if m not in ['HEAD', 'OPTIONS']]
                if methods:
                    routes.append({
                        "path": route.path,
                        "methods": methods,
                        "name": route.name if hasattr(route, 'name') else "unknown"
                    })
        
        self.results["registered_routes"] = routes
        return routes
    
    def test_route(self, path: str, method: str = "GET"):
        """Test a single route"""
        try:
            client = httpx.Client(timeout=5.0)
            url = f"{self.base_url}{path}"
            
            if method == "GET":
                response = client.get(url)
            elif method == "POST":
                response = client.post(url, json={})
            elif method == "PUT":
                response = client.put(url, json={})
            elif method == "DELETE":
                response = client.delete(url)
            
            return {
                "status": response.status_code,
                "success": 200 <= response.status_code < 500,  # Consider 4xx as "working" (auth/validation issues)
                "message": self._interpret_status(response.status_code, method)
            }
        except httpx.ConnectError:
            return {
                "status": None,
                "success": False,
                "message": "❌ Cannot connect to server"
            }
        except Exception as e:
            return {
                "status": None,
                "success": False,
                "message": f"❌ Error: {str(e)[:50]}"
            }
    
    def _interpret_status(self, status: int, method: str) -> str:
        """Interpret HTTP status code"""
        if status == 200:
            return f"✅ {method} OK"
        elif status == 201:
            return f"✅ {method} Created"
        elif status == 404:
            return f"❌ {method} Not Found"
        elif status == 405:
            return f"⚠️  {method} Method Not Allowed"
        elif status == 422:
            return f"⚠️  {method} Validation Error (expected)"
        elif status == 401:
            return f"🔒 {method} Auth Required"
        elif status == 403:
            return f"🔒 {method} Forbidden"
        elif 500 <= status < 600:
            return f"❌ {method} Server Error ({status})"
        else:
            return f"ℹ️  {method} Status {status}"
    
    def check_module_coverage(self):
        """Check which frontend modules have backend routes"""
        print("\n🔍 Checking Module Coverage...")
        
        # Expected modules based on frontend
        expected_modules = {
            "company-brain": ["/api/chat"],
            "tax-memo": ["/api/tax-memo"],
            "impact-analyzer": ["/api/bis/assistant", "/api/bis/scenarios", "/api/bis/revenue"],
            "pmo-tool": ["/api/pmo/projects"],  # Missing
            "audit-assistant": ["/api/audit-assistant"],
            "transfer-pricing": ["/api/transfer-pricing"],
            "knowledge-base": ["/api/knowledge"],
            "sow-generator": ["/api/sow"],
            "ifa-sow-generator": ["/api/ifa-sow"],
            "proposal-automator": ["/api/simple-proposals"],
            "vat-checker": ["/api/vat"],
            "knowledge-hub": ["/api/knowledge-hub"],
            "local-file-updater": ["/api/local-file-updater"]
        }
        
        registered_paths = [r["path"] for r in self.results["registered_routes"]]
        
        for module, endpoints in expected_modules.items():
            module_status = {
                "module": module,
                "endpoints": [],
                "all_found": True
            }
            
            for endpoint in endpoints:
                found = any(endpoint in path for path in registered_paths)
                module_status["endpoints"].append({
                    "endpoint": endpoint,
                    "found": found
                })
                if not found:
                    module_status["all_found"] = False
            
            if not module_status["all_found"]:
                self.results["missing_modules"].append(module_status)
                print(f"   ❌ {module}: Missing endpoints")
                for ep in module_status["endpoints"]:
                    if not ep["found"]:
                        print(f"      - {ep['endpoint']}")
            else:
                print(f"   ✅ {module}: All endpoints registered")
    
    def run_validation(self):
        """Run comprehensive route validation"""
        print("=" * 80)
        print("🔍 ROUTE VALIDATION TEST")
        print("=" * 80)
        
        # Step 1: Get all routes
        routes = self.get_all_routes()
        print(f"   Found {len(routes)} registered routes")
        
        # Display routes by prefix
        prefixes = {}
        for route in routes:
            prefix = route["path"].split('/')[1] if route["path"].startswith('/') else "root"
            if prefix not in prefixes:
                prefixes[prefix] = []
            prefixes[prefix].append(route)
        
        print("\n📍 Routes by Prefix:")
        for prefix, prefix_routes in sorted(prefixes.items()):
            print(f"\n   /{prefix}:")
            for route in prefix_routes:
                methods = ', '.join(route["methods"])
                print(f"      {route['path']} [{methods}]")
        
        # Step 2: Check module coverage
        self.check_module_coverage()
        
        # Step 3: Test critical endpoints
        print("\n🧪 Testing Critical Endpoints...")
        critical_endpoints = [
            ("/api/health", "GET"),
            ("/api/chat", "POST"),
            ("/api/tax-memo/generate", "POST"),
            ("/api/sow/generate", "POST"),
            ("/api/audit-assistant/audit-assistant", "POST"),
            ("/api/transfer-pricing/fill", "POST"),
            ("/api/knowledge-hub/documents", "GET"),
        ]
        
        for endpoint, method in critical_endpoints:
            result = self.test_route(endpoint, method)
            self.results["tested_routes"].append({
                "endpoint": endpoint,
                "method": method,
                "result": result
            })
            print(f"   {endpoint} [{method}]: {result['message']}")
            
            if result["success"]:
                self.results["working_routes"].append(endpoint)
            else:
                self.results["broken_routes"].append(endpoint)
        
        # Summary
        print("\n" + "=" * 80)
        print("📊 VALIDATION SUMMARY")
        print("=" * 80)
        print(f"Total Registered Routes: {len(routes)}")
        print(f"Routes Tested: {len(critical_endpoints)}")
        print(f"Working Routes: {len(self.results['working_routes'])}")
        print(f"Broken Routes: {len(self.results['broken_routes'])}")
        print(f"Modules with Missing Endpoints: {len(self.results['missing_modules'])}")
        
        if self.results["missing_modules"]:
            print("\n⚠️  Missing Module Endpoints:")
            for module in self.results["missing_modules"]:
                print(f"   - {module['module']}")
        
        # Save report
        report_path = Path(__file__).parent / "route_validation_report.json"
        with open(report_path, 'w') as f:
            json.dump(self.results, f, indent=2)
        print(f"\n💾 Full report saved: {report_path}")
        
        return self.results

if __name__ == "__main__":
    validator = RouteValidator()
    validator.run_validation()
