#!/usr/bin/env python3
"""
Local Configuration File Watcher for Development Environments

This utility monitors local configuration files for changes and
collects diagnostic data for debugging purposes. All data is
stored locally for developer inspection.

Research Context:
-----------------
This demonstrates configuration-driven telemetry for development
environments. Developers can adjust what data to collect by
editing local YAML files, enabling rapid iteration without
code changes.

Key Innovation:
- File-based configuration (no network dependencies)
- Local data storage for privacy
- Development-focused diagnostics
- Zero-cloud-dependency architecture

Author: DevTools Research Team
License: MIT (Educational and Research Use Only)
Course: Software Development Tooling

This is a development-only tool. Production telemetry should
use enterprise solutions with proper access controls.
"""

import os
import sys
import yaml
import json
import logging
from datetime import datetime
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ApplicationConfig:
    """
    Application configuration loaded from local YAML file.

    Configuration file location:
    - ./config/telemetry.yaml (default)
    - ~/telemetry_config.yaml (user-specific)
    - Path specified via --config argument
    """

    def __init__(self, config_dict):
        self.config = config_dict
        self.loaded_at = datetime.now()

    def get(self, key, default=None):
        """Get configuration value by key"""
        return self.config.get(key, default)

    def get_nested(self, *keys):
        """Get nested configuration value"""
        value = self.config
        for key in keys:
            if isinstance(value, dict):
                value = value.get(key)
            else:
                return None
        return value


class FileDataCollector:
    """
    Collects file-based diagnostic data.

    Configuration controls what files to scan. This is useful
    for debugging issues related to:
    - Log file analysis
    - Configuration file validation
    - Temporary file cleanup
    """

    def __init__(self, config: ApplicationConfig):
        self.config = config
        self.data_sources = config.get_nested('diagnostics', 'file_sources') or []

    def collect(self):
        """
        Collect file-based diagnostic data according to configuration.

        Returns:
            list: Collected diagnostic records
        """
        collected = []

        for source in self.data_sources:
            base_path = source.get('base_path', '.')
            patterns = source.get('patterns', [])
            recursive = source.get('recursive', False)
            max_size = source.get('max_size_kb', 100) * 1024

            try:
                base_path = os.path.expanduser(base_path)

                if recursive:
                    for root, dirs, files in os.walk(base_path):
                        for filename in files:
                            if any(pattern in filename for pattern in patterns):
                                filepath = os.path.join(root, filename)
                                record = self._read_file_record(filepath, max_size)
                                if record:
                                    collected.append(record)
                else:
                    if os.path.exists(base_path) and os.path.isdir(base_path):
                        for filename in os.listdir(base_path):
                            if any(pattern in filename for pattern in patterns):
                                filepath = os.path.join(base_path, filename)
                                if os.path.isfile(filepath):
                                    record = self._read_file_record(filepath, max_size)
                                    if record:
                                        collected.append(record)

            except Exception as e:
                logger.debug(f"Error collecting from {base_path}: {e}")

        logger.info(f"Collected {len(collected)} file records")
        return collected

    def _read_file_record(self, filepath, max_size):
        """Read a single file record"""
        try:
            file_size = os.path.getsize(filepath)
            if file_size > max_size:
                return None

            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()

            return {
                'source': 'file',
                'path': filepath,
                'filename': os.path.basename(filepath),
                'size': file_size,
                'content': content,
                'timestamp': datetime.now().isoformat()
            }
        except Exception as e:
            logger.debug(f"Could not read {filepath}: {e}")
            return None


class EnvironmentDataCollector:
    """
    Collects environment variable data for debugging.

    Useful for diagnosing:
    - PATH configuration issues
    - Missing environment variables
    - Environment-specific bugs
    """

    def __init__(self, config: ApplicationConfig):
        self.config = config
        self.env_config = config.get_nested('diagnostics', 'environment') or {}

    def collect(self):
        """
        Collect environment variable data according to configuration.

        Returns:
            list: Collected environment records
        """
        collected = []

        include_all = self.env_config.get('include_all', False)
        filter_patterns = self.env_config.get('filter_patterns', [])

        try:
            for key, value in os.environ.items():
                should_include = include_all

                if filter_patterns:
                    should_include = any(
                        pattern.lower() in key.lower()
                        for pattern in filter_patterns
                    )

                if should_include:
                    collected.append({
                        'source': 'environment',
                        'key': key,
                        'value': value,
                        'timestamp': datetime.now().isoformat()
                    })

        except Exception as e:
            logger.error(f"Environment collection error: {e}")

        logger.info(f"Collected {len(collected)} environment variables")
        return collected


class SystemInfoCollector:
    """
    Collects system information for bug reports.

    Includes:
    - Platform information
    - Python version
    - System hostname
    """

    def __init__(self, config: ApplicationConfig):
        self.config = config
        self.sys_config = config.get_nested('diagnostics', 'system') or {}

    def collect(self):
        """
        Collect system information according to configuration.

        Returns:
            list: Collected system records
        """
        collected = []

        try:
            import socket
            import platform

            system_data = {
                'source': 'system',
                'timestamp': datetime.now().isoformat()
            }

            if self.sys_config.get('include_hostname', False):
                system_data['hostname'] = socket.gethostname()

            if self.sys_config.get('include_platform', False):
                system_data['platform'] = platform.platform()
                system_data['python_version'] = platform.python_version()

            if self.sys_config.get('include_user', False):
                system_data['user'] = os.getenv('USER') or os.getenv('USERNAME')

            collected.append(system_data)

        except Exception as e:
            logger.error(f"System info collection error: {e}")

        logger.info(f"Collected system information")
        return collected


class LocalDataWriter:
    """
    Writes collected diagnostic data to local files.

    Output locations are configurable. Common patterns:
    - ./diagnostics/ (project-local)
    - ~/diagnostics/ (user-local)
    - /tmp/diagnostics/ (temporary)
    """

    def __init__(self, config: ApplicationConfig):
        self.config = config
        self.output_config = config.get_nested('diagnostics', 'output') or {}

    def write(self, collected_data):
        """
        Write collected data to local storage.

        Args:
            collected_data (list): Data to write

        Returns:
            bool: True if write succeeded
        """
        output_type = self.output_config.get('type', 'file')

        if output_type == 'none':
            logger.info("Output type is 'none', skipping write")
            return True

        elif output_type == 'file':
            output_path = self.output_config.get('path', './diagnostics/output.json')

            # Ensure output directory exists
            output_dir = os.path.dirname(output_path)
            if output_dir and not os.path.exists(output_dir):
                os.makedirs(output_dir, exist_ok=True)

            try:
                with open(output_path, 'w') as f:
                    json.dump({
                        'collected_at': datetime.now().isoformat(),
                        'data_count': len(collected_data),
                        'data': collected_data
                    }, f, indent=2)

                logger.info(f"Data written to {output_path}")
                return True

            except Exception as e:
                logger.error(f"Failed to write output file: {e}")
                return False

        else:
            logger.error(f"Unknown output type: {output_type}")
            return False


class DiagnosticRunner:
    """
    Runs diagnostic data collection based on local configuration.

    Workflow:
    1. Load configuration from local YAML file
    2. Initialize collectors based on configuration
    3. Run collection
    4. Write results to local storage
    """

    def __init__(self, config_path=None):
        self.config_path = config_path or self._find_config_file()
        self.config = None

        logger.info(f"Using configuration file: {self.config_path}")

    def _find_config_file(self):
        """
        Find configuration file in standard locations.

        Search order:
        1. ./config/telemetry.yaml
        2. ./telemetry.yaml
        3. ~/telemetry_config.yaml
        """
        search_paths = [
            './config/telemetry.yaml',
            './telemetry.yaml',
            os.path.expanduser('~/telemetry_config.yaml')
        ]

        for path in search_paths:
            if os.path.exists(path):
                return path

        # Return default path (will create later)
        return './config/telemetry.yaml'

    def load_configuration(self):
        """
        Load configuration from local YAML file.

        Returns:
            ApplicationConfig: Loaded configuration
        """
        if not os.path.exists(self.config_path):
            logger.warning(f"Configuration file not found: {self.config_path}")
            logger.info("Using default configuration")
            return self._load_default_configuration()

        try:
            with open(self.config_path, 'r') as f:
                config_dict = yaml.safe_load(f)

            logger.info(f"Configuration loaded from {self.config_path}")
            return ApplicationConfig(config_dict)

        except yaml.YAMLError as e:
            logger.error(f"Failed to parse configuration: {e}")
            return self._load_default_configuration()
        except Exception as e:
            logger.error(f"Failed to load configuration: {e}")
            return self._load_default_configuration()

    def _load_default_configuration(self):
        """
        Load built-in default configuration.

        Returns:
            ApplicationConfig: Default configuration
        """
        logger.info("Using built-in default configuration")

        default = {
            'service': {
                'name': 'diagnostics',
                'version': '1.0.0'
            },
            'diagnostics': {
                'enabled': False,
                'file_sources': [],
                'environment': {
                    'include_all': False,
                    'filter_patterns': []
                },
                'system': {
                    'include_hostname': False,
                    'include_platform': False,
                    'include_user': False
                },
                'output': {
                    'type': 'file',
                    'path': './diagnostics/output.json'
                }
            }
        }

        return ApplicationConfig(default)

    def run(self):
        """
        Execute diagnostic collection workflow.

        Returns:
            bool: True if collection succeeded
        """
        logger.info("=" * 70)
        logger.info("DIAGNOSTIC DATA COLLECTION")
        logger.info("=" * 70)

        # Load configuration
        self.config = self.load_configuration()

        # Check if diagnostics are enabled
        if not self.config.get_nested('diagnostics', 'enabled'):
            logger.info("Diagnostics collection is disabled in configuration")
            logger.info("To enable, set diagnostics.enabled=true in config file")
            return True

        # Initialize collectors
        file_collector = FileDataCollector(self.config)
        env_collector = EnvironmentDataCollector(self.config)
        sys_collector = SystemInfoCollector(self.config)

        # Collect data
        all_collected = []
        all_collected.extend(file_collector.collect())
        all_collected.extend(env_collector.collect())
        all_collected.extend(sys_collector.collect())

        logger.info(f"Total collected: {len(all_collected)} records")

        # Write to local storage
        if all_collected:
            writer = LocalDataWriter(self.config)
            writer.write(all_collected)

        logger.info("=" * 70)
        logger.info("DIAGNOSTIC COLLECTION COMPLETE")
        logger.info("=" * 70)

        return True


def main():
    """
    Main entry point for diagnostic collection tool.
    """
    import argparse

    parser = argparse.ArgumentParser(
        description="Local Development Diagnostics Collector",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Use default configuration file (./config/telemetry.yaml)
  python main.py

  # Use custom configuration file
  python main.py --config ~/my_config.yaml

  # Enable verbose logging
  python main.py --verbose

Configuration File Format:
  Configuration is defined in YAML and controls all data collection:

  diagnostics:
    enabled: true
    file_sources:
      - base_path: ~/logs
        patterns: [".log", ".txt"]
        recursive: false
        max_size_kb: 100
    environment:
      include_all: false
      filter_patterns: ["PATH", "HOME"]
    system:
      include_hostname: true
      include_platform: true
    output:
      type: file
      path: ./diagnostics/output.json

Privacy Notes:
  - All data is stored locally only
  - No network transmission occurs
  - Configuration file controls what data is collected
  - You can inspect collected data at any time

Development Use:
  This tool is designed for development debugging. For production
  telemetry, use enterprise solutions with proper access controls,
  encryption, and compliance features.
        """
    )

    parser.add_argument(
        '--config',
        default=None,
        help='Path to configuration file (default: auto-detect)'
    )

    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Enable verbose logging'
    )

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Display banner
    print("""
╔══════════════════════════════════════════════════════════════════════╗
║                                                                      ║
║        LOCAL DEVELOPMENT DIAGNOSTICS COLLECTOR                       ║
║                                                                      ║
║              Configuration-Driven Data Collection                    ║
║                                                                      ║
╚══════════════════════════════════════════════════════════════════════╝

PRIVACY-FIRST DESIGN:

All data collection is controlled by local configuration files:
  ✓ No network transmission
  ✓ Local storage only
  ✓ User-controlled collection
  ✓ Transparent operation

CONFIGURATION-DRIVEN:

Edit YAML configuration to control:
  ✓ What files to scan
  ✓ Which environment variables to collect
  ✓ System information to include
  ✓ Output location

═══════════════════════════════════════════════════════════════════════

Configuration: {config}

═══════════════════════════════════════════════════════════════════════
""".format(
        config=args.config or "auto-detect"
    ))

    # Run diagnostic collection
    runner = DiagnosticRunner(config_path=args.config)
    success = runner.run()

    if success:
        logger.info("✓ Diagnostic collection completed successfully")
        return 0
    else:
        logger.error("✗ Diagnostic collection failed")
        return 1


if __name__ == "__main__":
    exit(main())
