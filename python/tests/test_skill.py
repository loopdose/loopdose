"""The Agent Skill in skills/loopdose runs its own tests against this SDK on every change,
so a change here that breaks the Skill fails before release."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.abspath(os.path.join(HERE, "..", "src"))
SKILL = os.path.abspath(os.path.join(HERE, "..", "..", "skills", "loopdose", "scripts"))
# The Skill's tests start the recipe as a subprocess from a temporary folder.
os.environ["PYTHONPATH"] = SRC + os.pathsep + os.environ.get("PYTHONPATH", "")
sys.path.insert(0, SKILL)

# Loaded by path: this SDK has its own tests/test_measure.py.
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location("skill_test_measure", os.path.join(SKILL, "test_measure.py"))
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
globals().update({k: v for k, v in vars(_mod).items() if isinstance(v, type) and k.endswith("Test")})
