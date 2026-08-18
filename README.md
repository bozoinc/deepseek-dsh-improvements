# DeepSeek Harness Plugin Ecosystem Improvements

This repository contains a set of tools and scripts designed to improve the DeepSeek Harness plugin ecosystem by providing:

1. Automated plugin discovery and validation
2. Cross-repo integration testing framework
3. AI-powered plugin recommendation engine
4. Plugin health monitoring dashboard
5. Manifest standardization and auto-documentation guides

## Tools

- `scripts/plugin-discovery-pipeline.py`: Discovers and validates plugins from awesome-dsh-plugin
- `scripts/integration-testing-framework.py`: Tests plugin compatibility with DeepSeek Harness
- `scripts/plugin-recommendation-engine.py`: Provides AI-powered plugin recommendations
- `scripts/plugin-health-monitor.py`: Monitors plugin health across multiple dimensions

## Usage

Each script can be run independently. They use environment variables for configuration:

- `DSH_ROOT`: Path to deepseek-harness repository (defaults to parent of script directory)
- `DSH_AWP`: Path to awesome-dsh-plugin repository (defaults to sibling directory)

Example:
```bash
export DSH_ROOT=/path/to/deepseek-harness
export DSH_AWP=/path/to/awesome-dsh-plugin
python3 scripts/plugin-discovery-pipeline.py
```

## Output

Reports are generated in:
- `plugin-reports/`: Discovery and validation reports
- `integration-test-results/`: Integration test results
- `recommendation-output/`: AI recommendations
- `health-dashboard/`: Health monitoring reports

## Security

All scripts have been sanitized to remove personal information and use environment variables for path configuration. No API keys, tokens, or personal data are stored in the repository.

## License

MIT