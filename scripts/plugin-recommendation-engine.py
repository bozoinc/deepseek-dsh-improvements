#!/usr/bin/env python3
"""
AI-Powered Plugin Recommendation Engine for DeepSeek Harness

This engine analyzes plugin metadata and provides intelligent recommendations
based on:
1. Compatibility with current harness version
2. Usage patterns and popularity
3. Code quality indicators
4. Integration points and capabilities
5. Maintenance status
"""

import os
import json
import os
import re
import os
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field

# Repository paths
DEEPSEEK_HARNESS = Path(os.environ.get("DSH_ROOT", Path(__file__).resolve().parent.parent))
AWESOME_DSH_PLUGIN = Path(os.environ.get("DSH_AWP", Path(__file__).resolve().parent.parent / "awesome-dsh-plugin"))
REPORT_PATH = DEEPSEEK_HARNESS / "plugin-compatibility-report.json"
OUTPUT_DIR = DEEPSEEK_HARNESS / "recommendation-output"


@dataclass
class PluginInfo:
    """Structured information about a plugin"""
    name: str
    url: str
    description: str
    owner: str
    repo: str
    compatibility_score: float = 0.0
    quality_score: float = 0.0
    popularity_score: float = 0.0
    maintenance_score: float = 0.0
    integration_potential: float = 0.0
    recommendations: List[str] = field(default_factory=list)


class PluginRecommendationEngine:
    """AI-powered engine that recommends plugins based on multiple criteria"""
    
    def __init__(self):
        self.plugin_data: Dict[str, PluginInfo] = {}
        self.harness_version = self._get_harness_version()
    
    def _get_harness_version(self) -> str:
        """Get the current deepseek-harness version"""
        pkg_json = DEEPSEEK_HARNESS / "package.json"
        if pkg_json.exists():
            data = json.loads(pkg_json.read_text())
            return data.get("version", "0.1.0-rc.7")
        return "0.1.0-rc.7"
    
    def parse_plugin_name(self, full_name: str) -> Optional[Dict[str, str]]:
        """Parse a 'owner/repo' name into components"""
        parts = full_name.split("/")
        if len(parts) >= 2:
            return {"owner": parts[0], "repo": parts[1]}
        return None
    
    def load_plugin_metadata_from_report(self) -> List[PluginInfo]:
        """Load plugin data from the compatibility report"""
        if not REPORT_PATH.exists():
            print("WARNING: compatibility report not found")
            return []
        
        report = json.loads(REPORT_PATH.read_text())
        plugins = []
        
        for plugin in report.get("plugins", [])[:50]:  # Limit to first 50 for speed
            name = plugin.get("name", "")
            if not name:
                continue
            
            parsed = self.parse_plugin_name(name)
            if not parsed:
                continue
            
            info = PluginInfo(
                name=name,
                url=plugin.get("url", f"https://github.com/{name}"),
                description=plugin.get("description", ""),
                owner=parsed["owner"],
                repo=parsed["repo"],
                compatibility_score=plugin.get("harness_ready", False) and 0.8 or 0.3,
                quality_score=0.5,  # Default neutral
                popularity_score=0.5,  # Default neutral
                maintenance_score=0.5,  # Default neutral
                integration_potential=0.5,  # Default neutral
                recommendations=[]
            )
            plugins.append(info)
        
        self.plugin_data = {p.name: p for p in plugins}
        return plugins
    
    def calculate_compatibility_score(self, plugin: PluginInfo) -> float:
        """Calculate compatibility score with current harness version"""
        score = 0.0
        
        # Check if plugin has DSH integration markers in repo name
        name_lower = f"{plugin.owner}/{plugin.repo}".lower()
        
        if 'dsh-' in name_lower:
            score += 0.3
        if 'deepseek' in name_lower:
            score += 0.2
        if 'harness' in name_lower:
            score += 0.2
        if 'cordis' in name_lower:
            score += 0.1
        
        # Check compatibility status from report
        if name_lower in [f"{p.owner}/{p.repo}" for p in self.plugin_data.values()]:
            # Already checked in report
            score += 0.3
        
        # Cap at 1.0
        return min(score, 1.0)
    
    def calculate_quality_score(self, plugin: PluginInfo) -> float:
        """Calculate code quality score based on metadata indicators"""
        score = 0.5  # Base score
        
        # Check description quality
        desc = plugin.description.lower()
        
        # Positive indicators
        if len(plugin.description) > 50:
            score += 0.1
        if any(kw in desc for kw in ['test', 'readme', 'license', 'documentation']):
            score += 0.1
        if 'dsh.bundle' in desc or 'dsh.profile' in desc:
            score += 0.15
        
        # Negative indicators
        if len(plugin.description) < 10:
            score -= 0.1
        
        # Cap between 0 and 1
        return max(0.0, min(1.0, score))
    
    def calculate_popularity_score(self, plugin: PluginInfo) -> float:
        """Estimate popularity based on repo name patterns"""
        score = 0.5  # Base
        
        # Some patterns suggest more established plugins
        name_lower = f"{plugin.owner}/{plugin.repo}".lower()
        
        # Well-known organizations or repos
        established_orgs = ['awesome-dsh-plugin', 'loadingvx', 'omdsh-dev', 'Physicolor']
        if plugin.owner.lower() in established_orgs:
            score += 0.2
        
        # Plugin market related
        if 'market' in name_lower or 'plugin' in name_lower:
            score += 0.1
        
        return max(0.0, min(1.0, score))
    
    def calculate_maintenance_score(self, plugin: PluginInfo) -> float:
        """Estimate maintenance status"""
        score = 0.5  # Base
        
        name_lower = f"{plugin.owner}/{plugin.repo}".lower()
        
        # Indicators of active maintenance
        active_keywords = ['active', 'update', 'maintain', 'release', 'v0.', 'v1.']
        inactive_keywords = ['archived', 'deprecated', 'old', 'legacy', 'discontinued']
        
        # Check description for maintenance cues
        desc = plugin.description.lower()
        if any(kw in desc for kw in active_keywords):
            score += 0.2
        if any(kw in desc for kw in inactive_keywords):
            score -= 0.2
        
        # Check repo name patterns
        if 'main' in name_lower or 'dev' in name_lower:
            score += 0.1
        
        return max(0.0, min(1.0, score))
    
    def calculate_integration_potential(self, plugin: PluginInfo) -> float:
        """Calculate how well a plugin integrates with deepseek-harness"""
        score = 0.5  # Base
        
        name_lower = f"{plugin.owner}/{plugin.repo}".lower()
        desc = plugin.description.lower()
        
        # Strong integration indicators
        integration_keywords = [
            'dsh', 'deepseek', 'harness', 'cordis', 'skill', 'tool',
            'capability', 'plugin', 'bundle', 'profile'
        ]
        
        found_keywords = [kw for kw in integration_keywords 
                         if kw in name_lower or kw in desc]
        
        score += len(found_keywords) * 0.05
        
        # Specific integration features
        if 'dsh.bundle' in desc or 'dsh.profile' in desc:
            score += 0.2
        
        # Tool/skill integration
        if any(kw in desc for kw in ['tool', 'skill', 'api']):
            score += 0.1
        
        return max(0.0, min(1.0, score))
    
    def generate_recommendations(self, plugin: PluginInfo) -> List[str]:
        """Generate specific recommendations for a plugin"""
        recommendations = []
        
        # Compatibility recommendations
        if plugin.compatibility_score < 0.5:
            recommendations.append(
                "Consider adding dsh.bundle manifest for harness compatibility"
            )
        
        # Quality recommendations
        if plugin.quality_score < 0.5:
            recommendations.append(
                "Expand README with detailed usage examples and API docs"
            )
        
        # Maintenance recommendations
        if plugin.maintenance_score < 0.5:
            recommendations.append(
                "Update repository activity and version tags"
            )
        
        # Integration recommendations
        if plugin.integration_potential < 0.5:
            recommendations.append(
                "Explore DSH integration points: tools, skills, or capabilities"
            )
        
        # Popularity recommendations
        if plugin.popularity_score < 0.3:
            recommendations.append(
                "Increase visibility through plugin market and community channels"
            )
        
        return recommendations if recommendations else [
            "Plugin appears well-maintained with good integration potential"
        ]
    
    def rank_plugins(self, 
                     min_score: float = 0.5,
                     sort_by: str = "overall") -> List[Dict[str, Any]]:
        """Rank plugins by overall score"""
        
        # Calculate all scores for each plugin
        ranked = []
        
        for name, plugin in self.plugin_data.items():
            # Recalculate scores
            plugin.compatibility_score = self.calculate_compatibility_score(plugin)
            plugin.quality_score = self.calculate_quality_score(plugin)
            plugin.popularity_score = self.calculate_popularity_score(plugin)
            plugin.maintenance_score = self.calculate_maintenance_score(plugin)
            plugin.integration_potential = self.calculate_integration_potential(plugin)
            plugin.recommendations = self.generate_recommendations(plugin)
            
            # Calculate overall score based on sort criteria
            if sort_by == "overall":
                overall = (
                    plugin.compatibility_score * 0.3 +
                    plugin.quality_score * 0.25 +
                    plugin.popularity_score * 0.2 +
                    plugin.maintenance_score * 0.15 +
                    plugin.integration_potential * 0.1
                )
            elif sort_by == "compatibility":
                overall = plugin.compatibility_score
            elif sort_by == "quality":
                overall = plugin.quality_score
            elif sort_by == "integration":
                overall = plugin.integration_potential
            else:
                overall = sum([plugin.compatibility_score, plugin.quality_score, 
                             plugin.popularity_score, plugin.maintenance_score, 
                             plugin.integration_potential]) / 5
            
            ranked.append({
                "name": name,
                "overall_score": round(overall, 3),
                "compatibility": round(plugin.compatibility_score, 3),
                "quality": round(plugin.quality_score, 3),
                "popularity": round(plugin.popularity_score, 3),
                "maintenance": round(plugin.maintenance_score, 3),
                "integration": round(plugin.integration_potential, 3),
                "recommendations": plugin.recommendations
            })
        
        # Sort by overall score descending
        ranked.sort(key=lambda x: x["overall_score"], reverse=True)
        
        # Filter by minimum score
        ranked = [r for r in ranked if r["overall_score"] >= min_score]
        
        return ranked
    
    def generate_report(self) -> Dict[str, Any]:
        """Generate comprehensive recommendation report"""
        # Calculate all plugin scores
        ranked = self.rank_plugins(min_score=0.3)
        
        # Calculate summary statistics
        total = len(ranked)
        if total == 0:
            total = len(self.plugin_data)
        
        avg_scores = {
            "compatibility": sum(r["compatibility"] for r in ranked) / max(total, 1),
            "quality": sum(r["quality"] for r in ranked) / max(total, 1),
            "popularity": sum(r["popularity"] for r in ranked) / max(total, 1),
            "maintenance": sum(r["maintenance"] for r in ranked) / max(total, 1),
            "integration": sum(r["integration"] for r in ranked) / max(total, 1),
        }
        
        # Count recommendations
        all_recs = []
        for r in ranked:
            all_recs.extend(r["recommendations"])
        
        rec_categories = {}
        for rec in all_recs:
            # Categorize recommendations
            if "compatibility" in rec.lower() or "bundle" in rec.lower():
                rec_categories["compatibility"] = rec_categories.get("compatibility", 0) + 1
            if "README" in rec or "documentation" in rec.lower():
                rec_categories["documentation"] = rec_categories.get("documentation", 0) + 1
            if "maintain" in rec.lower() or "update" in rec.lower():
                rec_categories["maintenance"] = rec_categories.get("maintenance", 0) + 1
            if "integration" in rec.lower():
                rec_categories["integration"] = rec_categories.get("integration", 0) + 1
            if "visibility" in rec.lower() or "market" in rec.lower():
                rec_categories["visibility"] = rec_categories.get("visibility", 0) + 1
        
        report = {
                    "timestamp": subprocess.run(["date"], capture_output=True, text=True).stdout.strip(),
                    "harness_version": self.harness_version,
                    "summary": {
                        "total_plugins_analyzed": total,
                        "plugins_above_threshold": len(ranked),
                        "average_scores": {k: round(v, 3) for k, v in avg_scores.items()}
                    },
                    "top_plugins": ranked[:20],
                    "recommendation_summary": {
                        "total_recommendations": len(all_recs),
                        "categories": rec_categories,
                        "top_category": max(rec_categories.items(), default=(None, 0), key=lambda x: x[1])[0] if rec_categories else None
                    },
                    "highest_rated": ranked[:5] if len(ranked) >= 5 else ranked,
                    "lowest_rated": ranked[-5:] if len(ranked) >= 5 else ranked
                }
        
        return report
    
    def run(self):
        """Run the full recommendation engine"""
        print("=" * 70)
        print("AI-Powered Plugin Recommendation Engine for DeepSeek Harness")
        print("=" * 70)
        
        # Load plugin metadata
        plugins = self.load_plugin_metadata_from_report()
        print(f"\nLoaded {len(plugins)} plugins from compatibility report")
        
        # Calculate scores for all plugins
        print("\nCalculating plugin scores...")
        ranked = self.rank_plugins(min_score=0.3)
        
        # Generate and save report
        report = self.generate_report()
        
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        report_path = OUTPUT_DIR / "plugin-recommendations.json"
        report_path.write_text(json.dumps(report, indent=2))
        
        # Print summary
        print("\n" + "=" * 70)
        print("RECOMMENDATION REPORT SUMMARY")
        print("=" * 70)
        print(f"Harness version: {report['harness_version']}")
        print(f"Total plugins analyzed: {report['summary']['total_plugins_analyzed']}")
        print(f"Plugins above threshold (0.3): {report['summary']['plugins_above_threshold']}")
        
        print(f"\nAverage scores:")
        for key, value in report['summary']['average_scores'].items():
            print(f"  {key}: {value}")
        
        print(f"\nTop recommendation category: {report['recommendation_summary'].get('top_category', 'N/A')}")
        print(f"Total recommendations: {report['recommendation_summary']['total_recommendations']}")
        
        print(f"\nTop 5 highest-rated plugins:")
        for plugin in report.get('highest_rated', []):
            print(f"  {plugin['name']}: {plugin['overall_score']}")
        
        print(f"\nBottom 5 lowest-rated plugins:")
        for plugin in report.get('lowest_rated', []):
            print(f"  {plugin['name']}: {plugin['overall_score']}")

        print(f"\nFull report saved to: {report_path}")
        
        return report


def main():
    engine = PluginRecommendationEngine()
    report = engine.run()
    return report


if __name__ == '__main__':
    main()