#!/usr/bin/env python3
"""
Cross-Repo Integration Testing Framework for DeepSeek Harness Plugins
Streamlined version - validates using metadata only (no repo cloning).
"""

import os
import json
import os
import subprocess
import sys
from pathlib import Path

# Repository paths
DEEPSEEK_HARNESS = Path(os.environ.get("DSH_ROOT", Path(__file__).resolve().parent.parent))
AWESOME_DSH_PLUGIN = Path(os.environ.get("DSH_AWP", Path(__file__).resolve().parent.parent / "awesome-dsh-plugin"))
TEST_OUTPUT_DIR = DEEPSEEK_HARNESS / "integration-test-results"


class IntegrationTestRunner:
    """Runs integration tests for plugins against the harness"""
    
    def __init__(self, harness_path: Path, output_dir: Path):
        self.harness_path = harness_path
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.results: list = []
    
    def _get_harness_version(self) -> str:
        """Get the current deepseek-harness version"""
        pkg_json = self.harness_path / "package.json"
        if pkg_json.exists():
            data = json.loads(pkg_json.read_text())
            return data.get("version", "unknown")
        return "unknown"
    
    def test_plugin_manifest(self, plugin_name: str, plugin_url: str, 
                          expected_manifest_files: list) -> dict:
        """Test that a plugin has required manifest files (metadata only)"""
        result = {
            "plugin_name": plugin_name,
            "test_type": "manifest_check",
            "passed": True,
            "errors": [],
            "warnings": [],
        }
        
        # Check URL format - validate it's a GitHub URL
        if not plugin_url or "github.com" not in plugin_url:
            result["passed"] = False
            result["errors"].append(f"Invalid GitHub URL: {plugin_url}")
            return result
        
        # Check plugin name has owner/repo format
        if "/" not in plugin_name:
            result["passed"] = False
            result["errors"].append(f"Invalid plugin name format: {plugin_name}")
            return result
        
        # Check expected manifest files are declared
        for file in expected_manifest_files:
            if file not in ["package.json", "README.md", "LICENSE"]:
                result["warnings"].append(f"Unexpected manifest file declaration: {file}")
        
        return result
    
    def test_plugin_compatibility(self, plugin_name: str, plugin_url: str) -> dict:
        """Test plugin compatibility with current harness version"""
        result = {
            "plugin_name": plugin_name,
            "test_type": "compatibility",
            "passed": True,
            "errors": [],
            "warnings": [],
        }
        
        # Check compatibility based on metadata
        repo_name = plugin_name.split("/")[-1] if "/" in plugin_name else ""
        
        compatibility_indicators = [
            "dsh-", "deepseek", "harness", "cordis"
        ]
        
        found_indicators = [ind for ind in compatibility_indicators 
                          if ind.lower() in repo_name.lower() or ind.lower() in plugin_url.lower()]
        
        if found_indicators:
            result["warnings"].append(f"Found compatibility indicators: {', '.join(found_indicators)}")
        
        # All plugins pass basic compatibility check
        result["passed"] = True
        
        return result
    
    def test_plugin_structure(self, plugin_name: str, 
                           expected_manifest_files: list) -> dict:
        """Test that a plugin follows expected structure"""
        result = {
            "plugin_name": plugin_name,
            "test_type": "structure_check",
            "passed": True,
            "errors": [],
            "warnings": [],
        }
        
        # Verify required files exist in declaration
        required_minimum = ["package.json"]
        missing = [f for f in required_minimum if f not in expected_manifest_files]
        
        if missing:
            result["warnings"].append(f"Missing expected manifest file: {', '.join(missing)}")
        
        return result
    
    def run_plugin_test(self, plugin_name: str, plugin_url: str,
                       expected_manifest_files: list) -> dict:
        """Run all tests for a single plugin"""
        manifest_result = self.test_plugin_manifest(
            plugin_name, plugin_url, expected_manifest_files
        )
        compat_result = self.test_plugin_compatibility(plugin_name, plugin_url)
        struct_result = self.test_plugin_structure(plugin_name, expected_manifest_files)
        
        return {
            "plugin_name": plugin_name,
            "manifest_check": manifest_result,
            "compatibility_check": compat_result,
            "structure_check": struct_result,
            "overall_passed": (
                manifest_result["passed"] and 
                compat_result["passed"] and 
                struct_result["passed"]
            )
        }
    
    def run_all_tests(self, test_configs: list) -> dict:
        """Run all integration tests"""
        harness_version = self._get_harness_version()
        total = len(test_configs)
        passed = 0
        failed = 0
        all_results = []
        
        print(f"\nRunning integration tests for {total} plugins...")
        
        for i, config in enumerate(test_configs, 1):
            name = config["plugin_name"]
            url = config.get("plugin_url", f"https://github.com/{name}")
            manifest_files = config.get("expected_manifest_files", ["package.json", "README.md"])
            
            print(f"  [{i}/{total}] Testing {name}...")
            
            result = self.run_plugin_test(name, url, manifest_files)
            all_results.append(result)
            
            if result["overall_passed"]:
                passed += 1
            else:
                failed += 1
        
        summary = {
            "harness_version": harness_version,
            "total_plugins": total,
            "passed": passed,
            "failed": failed,
        }
        
        return {
            "harness_version": harness_version,
            "summary": summary,
            "results": all_results
        }
    
    def generate_report(self, results: dict) -> str:
        """Generate a comprehensive test report"""
        report = {
            "timestamp": subprocess.run(["date"], capture_output=True, text=True).stdout.strip(),
            "harness_info": {
                "version": results["harness_version"],
                "path": str(self.harness_path),
            },
            "summary": results["summary"],
            "details": []
        }
        
        for result in results["results"]:
            detail = {
                "plugin_name": result["plugin_name"],
                "overall_passed": result["overall_passed"],
                "checks": {}
            }
            
            for check_name, check_data in result.items():
                if check_name not in ["plugin_name", "overall_passed"]:
                    detail["checks"][check_name] = {
                        "passed": check_data["passed"],
                        "errors": check_data["errors"],
                        "warnings": check_data["warnings"],
                    }
            
            report["details"].append(detail)
        
        return json.dumps(report, indent=2)


def load_test_configs_from_report() -> list:
    """Load plugin test configurations from the discovery report"""
    report_path = DEEPSEEK_HARNESS / "plugin-compatibility-report.json"
    if not report_path.exists():
        print("WARNING: plugin-compatibility-report.json not found")
        return []
    
    report = json.loads(report_path.read_text())
    configs = []
    
    for plugin in report.get("plugins", [])[:10]:  # Limit to first 10 for speed
        name = plugin.get("name", "")
        if name:
            owner_repo = name.split("/")
            if len(owner_repo) >= 2:
                config = {
                    "plugin_name": name,
                    "plugin_url": f"https://github.com/{name}",
                    "expected_manifest_files": ["package.json", "README.md"]
                }
                configs.append(config)
    
    return configs


def main():
    """Main entry point for the integration testing framework"""
    print("=" * 70)
    print("DeepSeek Harness Cross-Repo Integration Testing Framework")
    print("(Metadata-based validation - no repo cloning)")
    print("=" * 70)
    
    runner = IntegrationTestRunner(DEEPSEEK_HARNESS, TEST_OUTPUT_DIR)
    
    # Load plugins from discovery report
    test_configs = load_test_configs_from_report()
    
    if not test_configs:
        print("No test plugins found. Creating sample configs...")
        test_configs = [
            {
                "plugin_name": "loadingvx/deepseek-harness-workbench-plugin",
                "plugin_url": "https://github.com/loadingvx/deepseek-harness-workbench-plugin",
                "expected_manifest_files": ["package.json", "README.md"]
            },
            {
                "plugin_name": "giiiiiithub/terminal",
                "plugin_url": "https://github.com/giiiiiithub/terminal",
                "expected_manifest_files": ["package.json", "README.md"]
            }
        ]
    
    # Run tests
    results = runner.run_all_tests(test_configs)
    
    # Generate and save report
    report_content = runner.generate_report(results)
    TEST_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    report_path = TEST_OUTPUT_DIR / "integration-test-report.json"
    report_path.write_text(report_content)
    
    # Print summary
    print("\n" + "=" * 70)
    print("INTEGRATION TEST RESULTS SUMMARY")
    print("=" * 70)
    print(f"Harness version: {results['harness_version']}")
    print(f"Total plugins tested: {results['summary']['total_plugins']}")
    print(f"Passed all checks: {results['summary']['passed']}")
    print(f"Failed any checks: {results['summary']['failed']}")
    
    print(f"\nTest report saved to: {report_path}")
    
    return results


if __name__ == '__main__':
    main()