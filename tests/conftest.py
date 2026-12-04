"""Use the Skill's bundled code without installing a package or command."""

import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "cite-audit" / "scripts"))
