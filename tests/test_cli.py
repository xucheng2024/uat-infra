import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SKILL_DIR = Path(__file__).parents[1] / "skills" / "uat-infra"
sys.path.insert(0, str(SKILL_DIR / "scripts"))
SCRIPT = SKILL_DIR / "scripts" / "uat_infra.py"

from uat_infra import validate_profile


def profile(**overrides):
    value = {"executor": "prepared_host", "os": "linux", "architecture": "x64", "node_major": 22, "commands": ["git", "node", "docker"], "docker_compose": True, "co_located": True, "failure_retention": "live_host", "dedicated": True, "labels": ["studio-uat"]}
    value.update(overrides)
    return value


class CliTests(unittest.TestCase):
    def run_cli(self, payload, *args):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "uat.infra.json"
            config.write_text(json.dumps(payload), encoding="utf-8")
            return subprocess.run([sys.executable, str(SCRIPT), *args, "--config", str(config)], capture_output=True, text=True, check=False)

    def test_valid_prepared_host_contract(self):
        result = self.run_cli({"version": 1, "profiles": {"studio-uat": profile()}}, "validate")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["status"], "valid")

    def test_rejects_secret_like_unknown_field(self):
        result = self.run_cli({"version": 1, "profiles": {"studio-uat": profile(token="nope")}}, "validate")
        self.assertEqual(result.returncode, 2)

    def test_rejects_live_host_retention_on_github_hosted(self):
        result = self.run_cli({"version": 1, "profiles": {"hosted": profile(executor="github_hosted", dedicated=False)}}, "validate")
        self.assertEqual(result.returncode, 2)

    def test_rejects_a_profile_without_docker(self):
        with self.assertRaisesRegex(ValueError, "include docker"):
            validate_profile(profile(commands=["git", "node"]))

    def test_doctor_returns_bounded_json_for_an_incompatible_host(self):
        result = self.run_cli({"version": 1, "profiles": {"studio-uat": profile(node_major=999)}}, "doctor", "--profile", "studio-uat")
        self.assertEqual(result.returncode, 3)
        self.assertEqual(json.loads(result.stdout)["status"], "not_ready")

    def test_plan_detects_compose_and_package_node_version_without_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            (project / "compose.yaml").write_text("services: {}\n", encoding="utf-8")
            (project / "package.json").write_text(json.dumps({"engines": {"node": ">=20 <23"}}), encoding="utf-8")
            result = subprocess.run([sys.executable, str(SCRIPT), "plan", "--project-root", str(project), "--profile", "demo-uat"], capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 0)
            proposal = json.loads(result.stdout)
            self.assertEqual(proposal["status"], "proposed")
            self.assertTrue(proposal["detection"]["compose_file"])
            self.assertEqual(proposal["detection"]["node_major_source"], "package_json")
            self.assertEqual(proposal["config"]["profiles"]["demo-uat"]["node_major"], 20)
            self.assertFalse((project / "uat.infra.json").exists())


if __name__ == "__main__":
    unittest.main()
