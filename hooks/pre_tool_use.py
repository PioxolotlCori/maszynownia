"""PreToolUse hook of the maszynownia plugin: H1 (no self-acceptance), H2 (no edits of accepted files), ADR 0006.

All logic lives in `masz hook pre-tool-use`; this script only runs it from the plugin's own sources, so the hook needs
no installed package. hooks.json refuses the call (exit 2) when this script cannot run at all.
"""

import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
cli = importlib.import_module("maszynownia.cli")
sys.exit(cli.main(["hook", "pre-tool-use"]))
