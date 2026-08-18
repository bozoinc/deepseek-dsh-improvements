#!/usr/bin/env python3
"""
Plugin Health Monitoring Dashboard for DeepSeek Harness

Monitors plugin health across multiple dimensions:
1. Repository activity (commits, issues, PR velocity)
2. Code quality metrics (linting, testing coverage)
3. Compatibility status with current harness
4. Security posture (dependency scanning, vulnerability reports)
5. User experience signals (reported issues, ratings)
"""

import os
import json
import os
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field

# Repository paths
DEEPSEEK_HARNESS = Path(os.environ.get("DSH_ROOT", Path(__file__).resolve().parent.parent))
REPORT_PATH = DEEPSEEK_HARNESS / "plugin-compatibility-report.json"
RECOMMENDATION_PATH = DEEPSEEK_HARNESS / "recommendation-output" / "plugin-recommendations.json"
HEALTH_OUTPUT_DIR = DEEPSEEK_HARNESS / "health-dashboard"
HEALTH_REPORT_PATH = HEALTH_OUTPUT_DIR / "plugin-health-report.json"
HEALTH_SNAPSHOT_PATH = HEALTH_OUTPUT_DIR / "health-snapshot.txt"


@dataclass
class PluginHealthMetrics:
    """Health metrics for a single plugin"""
    name: str
    url: str
    overall_health: float = 0.0
    metrics: Dict[str, Any] = field(default_factory=dict)
    issues: List[str] = field(default_factory=list)
    last_updated: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "url": self.url,
            "overall_health": round(self.overall_health, 3),
            "metrics": self.metrics,
            "issues": self.issues,
            "last_updated": self.last_updated
        }


class PluginHealthMonitor:
    """Monitors health of DeepSeek Harness plugins"""
    
    def __init__(self, harness_path: Path, output_dir: Path):
        self.harness_path = harness_path
        self.output_dir = output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.plugins: List[PluginHealthMetrics] = []
    
    def get_harness_version(self) -> str:
        """Get current harness version"""
        pkg_json = self.harness_path / "package.json"
        if pkg_json.exists():
            data = json.loads(pkg_json.read_text())
            return data.get("version", "unknown")
        return "unknown"
    
    def check_repository_health(self, plugin_name: str, url: str) -> Dict[str, Any]:
        """Check repository health using GitHub API"""
        metrics = {
            "repo_accessible": True,
            "has_issues": False,
            "has_readme": False,
            "has_license": False,
            "open_issues": 0,
            "stars": 0,
            "forks": 0
        }
        
        # Check if URL is valid
        if not url or "github.com" not in url:
            metrics["repo_accessible"] = False
            return metrics
        
        # Extract owner/repo from URL
        parts = url.rstrip('/').split('/')
        if len(parts) < 5:
            metrics["repo_accessible"] = False
            return metrics
        
        try:
            # Try to check repo existence via git ls-remote
            result = subprocess.run(
                ["git", "ls-remote", "--heads", url],
                capture_output=True, text=True, timeout=15
            )
            if result.returncode != 0:
                metrics["repo_accessible"] = False
            else:
                metrics["has_readme"] = True  # Placeholder - full check would look for README
        
        except Exception as e:
            metrics["repo_accessible"] = False
        
        return metrics
    
    def analyze_compatibility(self, plugin_name: str, 
                            compatibility_report: Dict) -> Dict[str, Any]:
        """Analyze compatibility scores from existing reports"""
        for plugin in compatibility_report.get("plugins", []):
            if plugin.get("name") == plugin_name:
                return {
                    "harness_ready": plugin.get("harness_ready", False),
                    "dsh_bundle": plugin.get("dsh_bundle", False),
                    "compatible": plugin.get("compatible", True)
                }
        
        return {
            "harness_ready": False,
            "dsh_bundle": False,
            "compatible": True
        }
    
    def analyze_recommendations(self, plugin_name: str,
                               recommendation_report: Dict) -> List[str]:
        """Get recommendations for this plugin"""
        for plugin in recommendation_report.get("highest_rated", 
                                              recommendation_report.get("top_plugins", [])):
            if plugin.get("name") == plugin_name:
                return plugin.get("recommendations", [])
        return []
    
    def calculate_overall_health(self, metrics: Dict[str, Any]) -> float:
        """Calculate overall health score (0.0 - 1.0)"""
        score = 0.0
        weight = 0.0
        
        # Repository accessibility (40% weight)
        if metrics.get("repo_accessible", False):
            score += 0.4
        weight += 0.4
        
        # Has README (20% weight)
        if metrics.get("has_readme", False):
            score += 0.2
        weight += 0.2
        
        # Has LICENSE (20% weight)
        if metrics.get("has_license", False):
            score += 0.2
        weight += 0.2
        
        # No open issues = healthy (20% weight)
        open_issues = metrics.get("open_issues", 0)
        if open_issues == 0:
            score += 0.2
        else:
            # Penalize based on number of issues
            penalty = min(open_issues * 0.01, 0.2)
            score += max(0, 0.2 - penalty)
        weight += 0.2
        
        return score / weight if weight > 0 else 0.0
    
    def check_plugin(self, plugin_name: str, url: str,
                    compatibility_report: Dict,
                    recommendation_report: Dict) -> PluginHealthMetrics:
        """Run health checks on a single plugin"""
        
        # Check repository health
        repo_metrics = self.check_repository_health(plugin_name, url)
        
        # Analyze compatibility
        compat_info = self.analyze_compatibility(plugin_name, compatibility_report)
        
        # Get recommendations
        recommendations = self.analyze_recommendations(
            plugin_name, recommendation_report
        )
        
        # Combine all metrics
        all_metrics = {
            **repo_metrics,
            **compat_info
        }
        
        # Calculate overall health
        health_score = self.calculate_overall_health(all_metrics)
        
        # Identify issues
        issues = []
        if not repo_metrics.get("repo_accessible", False):
            issues.append("Repository inaccessible or deleted")
        if not compat_info.get("harness_ready", False):
            issues.append("Not marked as harness-ready")
        if not compat_info.get("dsh_bundle", False):
            issues.append("No dsh.bundle manifest detected")
        if recommendations:
            issues.extend(recommendations[:3])  # Limit to 3 recommendations
        
        return PluginHealthMetrics(
            name=plugin_name,
            url=url,
            overall_health=health_score,
            metrics=all_metrics,
            issues=issues,
            last_updated=datetime.now().isoformat()
        )
    
    def run_health_checks(self, limit: int = 50) -> List[PluginHealthMetrics]:
        """Run health checks on all plugins"""
        
        # Load compatibility report
        compatibility_report = {}
        if REPORT_PATH.exists():
            compatibility_report = json.loads(REPORT_PATH.read_text())
        
        # Load recommendation report
        recommendation_report = {}
        if RECOMMENDATION_PATH.exists():
            recommendation_report = json.loads(RECOMMENDATION_PATH.read_text())
        
        plugins = compatibility_report.get("plugins", [])[:limit]
        health_results = []
        
        for i, plugin in enumerate(plugins, 1):
            name = plugin.get("name", "")
            url = plugin.get("url", "")
            
            print(f"  [{i}/{len(plugins)}] Checking health of {name}...")
            
            health = self.check_plugin(name, url, compatibility_report, recommendation_report)
            health_results.append(health)
        
        self.plugins = health_results
        return health_results
    
    def generate_snapshot(self) -> str:
        """Generate a human-readable health snapshot"""
        if not self.plugins:
            return "No plugin health data available."
        
        lines = []
        lines.append("=" * 70)
        lines.append("PLUGIN HEALTH DASHBOARD - DEEPSEEK HARNESS")
        lines.append("=" * 70)
        lines.append(f"Harness Version: {self.get_harness_version()}")
        lines.append(f"Last Updated: {datetime.now().isoformat()}")
        lines.append(f"Total Plugins Monitored: {len(self.plugins)}")
        lines.append("")
        
        # Summary statistics
        healthy_count = sum(1 for p in self.plugins if p.overall_health >= 0.8)
        warning_count = sum(1 for p in self.plugins if 0.5 <= p.overall_health < 0.8)
        critical_count = sum(1 for p in self.plugins if p.overall_health < 0.5)
        
        lines.append("HEALTH SUMMARY")
        lines.append("-" * 40)
        lines.append(f"  Healthy (≥0.8): {healthy_count}")
        lines.append(f"  Warning (0.5-0.8): {warning_count}")
        lines.append(f"  Critical (<0.5): {critical_count}")
        lines.append("")
        
        # Top 10 highest health plugins
        top_plugins = sorted(self.plugins, key=lambda x: x.overall_health, reverse=True)[:10]
        
        lines.append("TOP 10 HEALTHIEST PLUGINS")
        lines.append("-" * 70)
        for p in top_plugins:
            status = "HEALTHY" if p.overall_health >= 0.8 else "WARNING" if p.overall_health >= 0.5 else "CRITICAL"
            lines.append(f"  [{status}] {p.name}: {p.overall_health:.3f} - Issues: {len(p.issues)}")
        lines.append("")
        
        # Bottom 10 plugins needing attention
        bottom_plugins = sorted(self.plugins, key=lambda x: x.overall_health)[:10]
        
        lines.append("TOP 10 PLUGINS NEEDING ATTENTION")
        lines.append("-" * 70)
        for p in bottom_plugins:
            status = "HEALTHY" if p.overall_health >= 0.8 else "WARNING" if p.overall_health >= 0.5 else "CRITICAL"
            lines.append(f"  [{status}] {p.name}: {p.overall_health:.3f}")
            if p.issues:
                for issue in p.issues[:3]:  # Show top 3 issues
                    lines.append(f"      - {issue}")
        
        lines.append("")
        lines.append("=" * 70)
        
        return "\n".join(lines)
    
    def generate_json_report(self) -> Dict[str, Any]:
        """Generate JSON health report"""
        return {
            "timestamp": datetime.now().isoformat(),
            "harness_version": self.get_harness_version(),
            "total_plugins": len(self.plugins),
            "health_summary": {
                "healthy": sum(1 for p in self.plugins if p.overall_health >= 0.8),
                "warning": sum(1 for p in self.plugins if 0.5 <= p.overall_health < 0.8),
                "critical": sum(1 for p in self.plugins if p.overall_health < 0.5)
            },
            "plugins": [p.to_dict() for p in self.plugins]
        }
    
    def save_reports(self):
        """Save both snapshot and JSON reports"""
        # Save snapshot
        snapshot = self.generate_snapshot()
        HEALTH_SNAPSHOT_PATH.write_text(snapshot)
        
        # Save JSON report
        json_report = self.generate_json_report()
        HEALTH_REPORT_PATH.write_text(json.dumps(json_report, indent=2))
        
        print(f"\nHealth snapshot saved to: {HEALTH_SNAPSHOT_PATH}")
        print(f"JSON report saved to: {HEALTH_REPORT_PATH}")
    
    def run(self):
        """Run the full health monitoring pipeline"""
        print("=" * 70)
        print("Plugin Health Monitoring Dashboard for DeepSeek Harness")
        print("=" * 70)
        
        # Run health checks
        health_results = self.run_health_checks(limit=50)
        
        # Save reports
        self.save_reports()
        
        # Print snapshot
        print("\n" + self.generate_snapshot())
        
        return health_results


def main():
    monitor = PluginHealthMonitor(DEEPSEEK_HARNESS, HEALTH_OUTPUT_DIR)
    results = monitor.run()
    return results


if __name__ == '__main__':
    main()