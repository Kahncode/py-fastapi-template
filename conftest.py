"""Settings load when the app is imported: point them at the test config before pytest collects anything."""

import os
from pathlib import Path

os.environ.setdefault("CONFIG_YAML_PATH", str(Path(__file__).parent / "tests" / "config.yaml"))
