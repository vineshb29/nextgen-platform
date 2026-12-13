"""
Comprehensive Module Discovery and Connectivity Testing
Discovers all frontend modules and tests their backend endpoints
"""
import sys
from pathlib import Path
import httpx
import json
import re
from typing import Dict, List, Set

# Add backend to path
backend_path = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(backend_path))

class ModuleAuditor:
    def __init__(self):
        self.frontend_path = backend_path.parent / "frontend"
        self.base_url = "http://localhost:8000"
        self.results = {
            "modules_discovered": [],
            "endpoints_found": [],
            "endpoint_tests": [],
            "issues": []
        }
    
    def discover_modules(self) -> List[Dict]:
        """Discover all modules in frontend/app/dashboard/modules"""
        modules_path = self.frontend_path / "app" / "dashboard" / "modules"
        modules = []
        
        if not modules_path.exists():
            self.results["issues"].append(f"Modules path not found: {modules_path}")
            return modules
        
        print(f"\n🔍 Scanning: {modules_path}")
        
        for module_dir in modules_path.iterdir():
            if module_dir.is_dir() and not module_dir.name.startswith('.'):
                page_file = module_dir / "page.tsx"
                if page_file.exists():
                    modules.append({
                        "name": module_dir.name,
                        "path": str(module_dir),
                        "page_file": str(page_file)
                    })
        
        self.results["modules_discovered"] = modules
        return modules
    
    def scan_page_for_api_calls(self, page_file: str) -> Set[str]:
        """Scan page.tsx for API endpoint calls"""
        endpoints = set()
        
        try:
            content = Path(page_file).read_text(encoding='utf-8')
            
            # Pattern 1: fetch('/api/...')
            fetch_pattern = r'fetch\s*\(\s*[\'"`]([^\'"`]+)[\'"`]'
            # Pattern 2: axios.post('/api/...')
            axios_pattern = r'axios\.(get|post|put|delete)\s*\(\s*[\'"`]([^\'"`]+)[\'"`]'
            # Pattern 3: '/api/...' in strings
            api_pattern = r'[\'"`](/api/[^\'"` ]+)[\'"`]'
            
            for pattern in [fetch_pattern, axios_pattern, api_pattern]:
                matches = re.finditer(pattern, content)
                for match in matches:
                    endpoint = match.group(1) if pattern == fetch_pattern else match.group(2) if pattern == axios_pattern else match.group(1)
                    if endpoint.startswith('/api/'):
                        endpoints.add(endpoint)
        except Exception as e:
            self.results["issues"].append(f"Error scanning {page_file}: {e}")
        
        return endpoints
    
    def test_endpoint(self, endpoint: str, methods: List[str] = ["GET", "POST", "OPTIONS"]) -> Dict:
        """Test if backend endpoint is reachable"""
        results = {}
        
        for method in methods:
            try:
                client = httpx.Client(timeout=5.0)
                url = f"{self.base_url}{endpoint}"
                
                if method == "GET":
                    response = client.get(url)
                elif method == "POST":
                    response = client.post(url, json={})
                elif method == "OPTIONS":
                    response = client.options(url)
                
                results[method] = {
                    "status": response.status_code,
                    "reachable": True,
                    "message": f"✅ {method} {response.status_code}"
                }
                
                # Interpret status codes
                if response.status_code == 404:
                    results[method]["message"] = f"❌ {method} endpoint not found (404)"
                elif response.status_code >= 500:
                    results[method]["message"] = f"⚠️  {method} server error ({response.status_code})"
                elif response.status_code == 401 or response.status_code == 403:
                    results[method]["message"] = f"🔒 {method} auth required ({response.status_code})"
                elif response.status_code >= 200 and response.status_code < 300:
                    results[method]["message"] = f"✅ {method} success ({response.status_code})"
                    
            except httpx.ConnectError:
                results[method] = {
                    "status": None,
                    "reachable": False,
                    "message": f"❌ {method} cannot connect (is server running?)"
                }
            except Exception as e:
                results[method] = {
                    "status": None,
                    "reachable": False,
                    "message": f"❌ {method} error: {str(e)[:50]}"
                }
        
        return results
    
    def run_comprehensive_audit(self):
        """Run full audit of all modules"""
        print("=" * 80)
        print("🚀 COMPREHENSIVE MODULE AUDIT")
        print("=" * 80)
        
        # Step 1: Discover modules
        print("\n📦 Step 1: Discovering Frontend Modules...")
        modules = self.discover_modules()
        print(f"   Found {len(modules)} modules: {', '.join([m['name'] for m in modules])}")
        
        # Step 2: Scan for endpoints
        print("\n🔎 Step 2: Scanning for API Endpoints...")
        all_endpoints = set()
        for module in modules:
            endpoints = self.scan_page_for_api_calls(module["page_file"])
            if endpoints:
                print(f"   {module['name']}: {len(endpoints)} endpoints")
                for ep in endpoints:
                    print(f"      - {ep}")
            all_endpoints.update(endpoints)
        
        self.results["endpoints_found"] = sorted(list(all_endpoints))
        print(f"\n   Total unique endpoints: {len(all_endpoints)}")
        
        # Step 3: Test known critical endpoints
        print("\n🧪 Step 3: Testing Known Critical Endpoints...")
        critical_endpoints = [
            "/api/chat",
            "/api/tax-memo",
            "/api/bis/analyze",
            "/api/pmo/projects",
            "/api/audit/assistant",
            "/api/tp/analysis",
            "/api/kb/search",
            "/api/documents/generate",
            "/api/health"
        ]
        
        for endpoint in critical_endpoints:
            print(f"\n   Testing: {endpoint}")
            test_results = self.test_endpoint(endpoint)
            self.results["endpoint_tests"].append({
                "endpoint": endpoint,
                "results": test_results
            })
            for method, result in test_results.items():
                print(f"      {result['message']}")
        
        # Step 4: Check if server is running
        print("\n🔌 Step 4: Checking Backend Server...")
        health_test = self.test_endpoint("/api/health", ["GET"])
        if not health_test["GET"]["reachable"]:
            print("   ⚠️  Backend server not reachable at http://localhost:8000")
            print("   💡 Start backend with: cd backend && uvicorn app.main:app --reload")
        else:
            print("   ✅ Backend server is running")
        
        # Step 5: Summary
        print("\n" + "=" * 80)
        print("📊 AUDIT SUMMARY")
        print("=" * 80)
        print(f"Modules Discovered: {len(modules)}")
        print(f"Unique Endpoints Found: {len(all_endpoints)}")
        print(f"Critical Endpoints Tested: {len(critical_endpoints)}")
        
        # Count endpoint statuses
        reachable = sum(1 for test in self.results["endpoint_tests"] for r in test["results"].values() if r["reachable"])
        total_tests = sum(len(test["results"]) for test in self.results["endpoint_tests"])
        print(f"Reachable Endpoints: {reachable}/{total_tests}")
        
        if self.results["issues"]:
            print(f"\n⚠️  Issues Found: {len(self.results['issues'])}")
            for issue in self.results["issues"]:
                print(f"   - {issue}")
        
        # Save report
        report_path = Path(__file__).parent / "audit_report.json"
        with open(report_path, 'w') as f:
            json.dump(self.results, f, indent=2)
        print(f"\n💾 Full report saved: {report_path}")
        
        return self.results

if __name__ == "__main__":
    auditor = ModuleAuditor()
    auditor.run_comprehensive_audit()
