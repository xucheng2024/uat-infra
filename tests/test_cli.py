import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
from uat_infra import validate_profile

SCRIPT = Path(__file__).parents[1] / "scripts" / "uat_infra.py"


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


if __name__ == "__main__":
    unittest.main()
