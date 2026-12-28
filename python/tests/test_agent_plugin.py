"""Guard the portable Agent Plugin against accidental expansion of access."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "https://agent-plugins.org/schemas/1.0.0/"


class AgentPluginTest(unittest.TestCase):
    def test_manifest(self):
        manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["$schema"], SCHEMA + "plugin.schema.json")
        self.assertEqual(manifest["name"], "loopdose")
        self.assertEqual(manifest["license"], "MIT")
        self.assertEqual(manifest["repository"], "https://github.com/loopdose/loopdose")

    def test_mcp_is_read_only_without_secrets_or_commands(self):
        mcp = json.loads((ROOT / "mcp.json").read_text(encoding="utf-8"))
        self.assertEqual(mcp, {
            "$schema": SCHEMA + "mcp.schema.json",
            "mcpServers": {"loopdose": {
                "type": "streamable-http",
                "url": "https://loopdose.com/mcp/read",
            }},
        })
        self.assertFalse((ROOT / "hooks.json").exists())
        self.assertFalse((ROOT / "hooks").exists())

    def test_uses_existing_skill(self):
        skill = ROOT / "skills" / "loopdose"
        self.assertTrue((skill / "SKILL.md").read_text(encoding="utf-8").startswith("---\nname: loopdose\n"))
        for path in ["references/input.md", "scripts/measure.py"]:
            self.assertTrue((skill / path).is_file(), path)


if __name__ == "__main__":
    unittest.main()
