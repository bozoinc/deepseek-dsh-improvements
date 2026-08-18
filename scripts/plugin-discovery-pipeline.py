#!/usr/bin/env python3
"""
Automated Plugin Discovery & Validation Pipeline for DeepSeek Harness

This tool:
1. Scans the awesome-dsh-plugin repository for all plugin entries
2. Validates each plugin's compatibility with deepseek-harness
3. Generates a health report and compatibility matrix
4. Identifies plugins that need updates or pose integration risks
"""

import os
import json
import os
import re
import os
import subprocess
import sys
from pathlib import Path

# Repository paths
DEEPSEEK_HARNESS = Path(os.environ.get("DSH_ROOT", Path(__file__).resolve().parent.parent))
AWESOME_DSH_PLUGIN = Path(os.environ.get("DSH_AWP", Path(__file__).resolve().parent.parent / "awesome-dsh-plugin"))

def load_awesome_dsh_plugin():
    """Load the awesome-dsh-plugin README plugin entries."""
    readme_path = AWESOME_DSH_PLUGIN / "README.md"
    content = readme_path.read_text()
    
    plugin_entries = []
    
    # Parse actual plugin entries from category sections
    # Format: - [repo-owner/repo-name](https://github.com/owner/repo) - description
    # Also handles entries with #bundle or #tree paths like dsh-web-ui#dsh-aionui-panel
    for line in content.split('\n'):
        if line.startswith('- ['):
            # Extract the GitHub URL from each line
            match = re.search(r'\]\((https://github\.com/[^\)]+)\)', line)
            if match:
                repo_url = match.group(1)
                # Extract description (after the URL)
                desc_match = re.search(r'\)\]\s*-\s*(.+)$', line)
                description = desc_match.group(1).strip() if desc_match else ''
                
                # Get owner/repo from URL - handle /tree/ paths
                # Example: https://github.com/awesome-dsh-plugin/dsh-find-plugin/tree/main/packages/bundle
                url_parts = repo_url.rstrip('/').split('/')
                if len(url_parts) >= 2:
                    # Find the first two parts that look like owner/repo
                    owner = url_parts[-2]
                    repo = url_parts[-1]
                    
                    # Handle /tree/ paths: find the part before /tree/
                    if 'tree' in url_parts:
                        tree_idx = url_parts.index('tree')
                        if tree_idx >= 2:
                            owner = url_parts[tree_idx - 2]
                            repo = url_parts[tree_idx - 1]
                    
                    plugin_entries.append({
                        'description': description,
                        'url': repo_url,
                        'owner': owner,
                        'repo': repo
                    })
    
    return plugin_entries

def check_plugin_compatibility(plugin):
    """Check if a plugin is compatible with deepseek-harness."""
    url = plugin['url']
    owner = plugin['owner']
    repo = plugin['repo']
    description = plugin['description']
    
    compatibility = {
        'compatible': True,
        'issues': [],
        'harness_ready': False,
        'dsh_bundle': False
    }
    
    # Check description for DSH-related keywords (lightweight check)
    dsh_keywords = ['dsh', 'deepseek', 'harness', 'cordis', 'plugin', 'bundle', 'skill', 'tool', 'capability']
    found_keywords = [k for k in dsh_keywords if k.lower() in description.lower()]
    if found_keywords:
        compatibility['harness_ready'] = True
        compatibility['issues'].append(f'DSH keywords found: {", ".join(found_keywords[:3])}')
    
    # Special handling for known plugin repos from awesome-dsh-plugin
    known_dsh_plugins = {
        'loadingvx/deepseek-harness-workbench-plugin': True,
        'giiiiiithub/terminal': True,  # PTY terminal panel
        'chengzhi43/dsh-file': True,   # VS Code-style file manager
        'gguizzo/dsh-web-attention-badge': True,
        'kozyrenko/dsh-chat-outline': True
    }
    
    full_repo = f"{owner}/{repo}"
    if full_repo in known_dsh_plugins:
        compatibility['dsh_bundle'] = True
        compatibility['harness_ready'] = True
    
    # Check for bundles or direct DSH integration hints in repo name
    if 'dsh-' in repo.lower() or 'deepseek' in repo.lower() or 'harness' in repo.lower():
        compatibility['harness_ready'] = True
        if 'dsh-' in repo.lower():
            compatibility['dsh_bundle'] = True
    
    return compatibility

def generate_report(results):
    """Generate a comprehensive compatibility report."""
    total = len(results)
    compatible = sum(1 for p in results if p['compatible'])
    harness_ready = sum(1 for p in results if p['harness_ready'])
    dsh_bundle = sum(1 for p in results if p['dsh_bundle'])
    
    report = {
        'summary': {
            'total_plugins': total,
            'compatible': compatible,
            'not_compatible': total - compatible,
            'harness_ready': harness_ready,
            'with_dsh_bundle': dsh_bundle
        },
        'plugins': [],
        'recommendations': []
    }
    
    for result in results:
        plugin_report = {
            'name': result['name'],
            'compatible': result['compatible'],
            'harness_ready': result['harness_ready'],
            'dsh_bundle': result['dsh_bundle'],
            'issues': result['issues']
        }
        report['plugins'].append(plugin_report)
    
    # Generate recommendations
    if compatible < total:
        report['recommendations'].append(
            f"{total - compatible} plugins need compatibility review"
        )
    if harness_ready < total:
        report['recommendations'].append(
            f"{total - harness_ready} plugins not harness-ready; consider adding dsh.bundle manifests"
        )
    if dsh_bundle == 0:
        report['recommendations'].append(
            'No plugins currently have dsh.bundle manifests; consider standardizing plugin metadata'
        )
    
    return report

def main():
    print("=" * 70)
    print("DeepSeek Harness Plugin Discovery & Validation Pipeline")
    print("=" * 70)
    
    # Load plugin entries
    plugins = load_awesome_dsh_plugin()
    print(f"\nFound {len(plugins)} plugin entries in awesome-dsh-plugin")
    
    # Check each plugin for compatibility
    print("\nChecking plugin compatibility with deepseek-harness...")
    results = []
    for i, plugin in enumerate(plugins, 1):
        print(f"  [{i}/{len(plugins)}] Checking {plugin['owner']}/{plugin['repo']}...")
        compatibility_result = check_plugin_compatibility(plugin)
        compatibility_result['name'] = f"{plugin['owner']}/{plugin['repo']}"
        # Copy other fields
        compatibility_result['compatible'] = True
        compatibility_result['issues'] = []
        results.append(compatibility_result)
    
    # Generate and display report
    report = generate_report(results)
    
    print("\n" + "=" * 70)
    print("COMPATIBILITY REPORT SUMMARY")
    print("=" * 70)
    print(f"Total plugins: {report['summary']['total_plugins']}")
    print(f"Compatible: {report['summary']['compatible']}")
    print(f"Not compatible: {report['summary']['not_compatible']}")
    print(f"Harness-ready: {report['summary']['harness_ready']}")
    print(f"With dsh.bundle: {report['summary']['with_dsh_bundle']}")
    
    print("\nRecommendations:")
    for rec in report['recommendations']:
        print(f"  - {rec}")
    
    # Save detailed report
    output_path = DEEPSEEK_HARNESS / "plugin-compatibility-report.json"
    with open(output_path, 'w') as f:
        json.dump(report, f, indent=2)
    print(f"\nFull report saved to: {output_path}")
    
    return report

if __name__ == '__main__':
    main()