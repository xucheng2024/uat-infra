#!/usr/bin/env python3
"""Read-only validation and host diagnosis for co-located UAT runners."""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


ALLOWED_TOP_LEVEL = {"version", "profiles"}
ALLOWED_PROFILE = {"executor", "os", "architecture", "node_major", "commands", "docker_compose", "co_located", "failure_retention", "dedicated", "labels"}
ALLOWED_EXECUTORS = {"github_hosted", "prepared_host"}
ALLOWED_RETENTION = {"artifacts_only", "live_host"}
COMMAND_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
COMPOSE_FILENAMES = ("compose.yaml", "compose.yml", "docker-compose.yaml", "docker-compose.yml")
DEFAULT_NODE_MAJOR = 22


@dataclass(frozen=True)
class Probe:
    command: str
    available: bool
    version: str | None


def fail(message: str, code: int) -> int:
    print(json.dumps({"schema": "uat-infra-report-v1", "status": "invalid" if code == 2 else "not_ready", "error": message}, sort_keys=True))
    return code


def load_config(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        document = json.load(handle)
    if not isinstance(document, dict) or set(document) - ALLOWED_TOP_LEVEL or document.get("version") != 1:
        raise ValueError("config must be a version 1 object with only version and profiles")
    if not isinstance(document.get("profiles"), dict) or not document["profiles"]:
        raise ValueError("profiles must be a non-empty object")
    for profile_id, profile in document["profiles"].items():
        if not isinstance(profile_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", profile_id):
            raise ValueError("profile IDs must be lowercase hyphenated identifiers")
        validate_profile(profile)
    return document


def project_node_major(project_root: Path) -> tuple[int, str]:
    package_json = project_root / "package.json"
    try:
        package = json.loads(package_json.read_text(encoding="utf-8"))
        engine = package.get("engines", {}).get("node") if isinstance(package, dict) else None
        if isinstance(engine, str) and (match := re.search(r"\d{2}", engine)):
            return int(match.group()), "package_json"
    except (OSError, json.JSONDecodeError):
        pass
    try:
        nvm_version = (project_root / ".nvmrc").read_text(encoding="utf-8").strip()
        if match := re.search(r"\d{2}", nvm_version):
            return int(match.group()), "nvmrc"
    except OSError:
        pass
    return DEFAULT_NODE_MAJOR, "default"


def build_plan(project_root: Path, profile_id: str) -> dict[str, Any]:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", profile_id):
        raise ValueError("profile IDs must be lowercase hyphenated identifiers")
    node_version, node_source = project_node_major(project_root)
    compose_detected = any((project_root / filename).is_file() for filename in COMPOSE_FILENAMES)
    profile = {
        "executor": "github_hosted",
        "os": "ubuntu-24.04",
        "architecture": "x64",
        "node_major": node_version,
        "commands": ["git", "node", "docker"],
        "docker_compose": True,
        "co_located": True,
        "failure_retention": "artifacts_only",
        "dedicated": False,
        "labels": [profile_id],
    }
    return {
        "schema": "uat-infra-plan-v1",
        "status": "proposed",
        "detection": {"compose_file": compose_detected, "node_major_source": node_source},
        "config": {"version": 1, "profiles": {profile_id: profile}},
    }


def run_plan(project_root: Path, profile_id: str) -> int:
    if not project_root.is_dir():
        return fail("project root must be an existing directory", 2)
    try:
        proposal = build_plan(project_root, profile_id)
    except ValueError as error:
        return fail(str(error), 2)
    print(json.dumps(proposal, sort_keys=True))
    return 0


def validate_profile(profile: Any) -> None:
    if not isinstance(profile, dict) or set(profile) - ALLOWED_PROFILE:
        raise ValueError("profiles contain unsupported or secret-bearing fields")
    if profile.get("executor") not in ALLOWED_EXECUTORS:
        raise ValueError("executor must be github_hosted or prepared_host")
    if profile.get("os") not in {"linux", "ubuntu-24.04"} or profile.get("architecture") not in {"x64", "arm64"}:
        raise ValueError("os must be linux or ubuntu-24.04 with an explicit x64 or arm64 architecture")
    if not isinstance(profile.get("node_major"), int) or profile["node_major"] < 18:
        raise ValueError("node_major must be an integer of at least 18")
    if not isinstance(profile.get("commands"), list) or "docker" not in profile["commands"] or any(not isinstance(command, str) or not COMMAND_PATTERN.fullmatch(command) for command in profile["commands"]):
        raise ValueError("commands must include docker and contain only safe command names")
    if profile.get("docker_compose") is not True:
        raise ValueError("docker_compose must be true for co-located Docker UAT")
    if profile.get("co_located") is not True or profile.get("failure_retention") not in ALLOWED_RETENTION:
        raise ValueError("co_located must be true and failure_retention must be explicit")
    if not isinstance(profile.get("dedicated"), bool) or not isinstance(profile.get("labels"), list) or any(not isinstance(label, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+", label) for label in profile["labels"]):
        raise ValueError("dedicated must be boolean and labels must be safe identifiers")
    if profile["executor"] == "github_hosted" and profile["failure_retention"] != "artifacts_only":
        raise ValueError("github_hosted supports only artifacts_only failure retention")
    if profile["executor"] == "github_hosted" and profile["dedicated"]:
        raise ValueError("github_hosted cannot be dedicated")
    if profile["executor"] == "prepared_host" and not profile["dedicated"]:
        raise ValueError("prepared_host must be dedicated")


def node_major() -> int | None:
    executable = shutil.which("node")
    if executable is None:
        return None
    try:
        result = subprocess.run([executable, "--version"], capture_output=True, text=True, timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    match = re.fullmatch(r"v(\d+)\.\d+\.\d+\s*", result.stdout)
    return int(match.group(1)) if result.returncode == 0 and match else None


def docker_daemon() -> bool:
    executable = shutil.which("docker")
    if executable is None:
        return False
    try:
        return subprocess.run([executable, "info", "--format", "{{.ServerVersion}}"], capture_output=True, text=True, timeout=10, check=False).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def docker_compose() -> bool:
    executable = shutil.which("docker")
    if executable is None:
        return False
    try:
        return subprocess.run([executable, "compose", "version"], capture_output=True, text=True, timeout=10, check=False).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def detected_os() -> str:
    if platform.system().lower() != "linux":
        return platform.system().lower()
    try:
        fields = dict(line.split("=", 1) for line in Path("/etc/os-release").read_text(encoding="utf-8").splitlines() if "=" in line)
    except OSError:
        return "linux"
    return "ubuntu-24.04" if fields.get("ID", "").strip('"') == "ubuntu" and fields.get("VERSION_ID", "").strip('"') == "24.04" else "linux"


def run_doctor(profile_id: str, profile: dict[str, Any]) -> int:
    observed_arch = {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64", "arm64": "arm64"}.get(platform.machine().lower(), "unknown")
    observed_os = detected_os()
    checks: list[dict[str, Any]] = [
        {"id": "os", "ok": observed_os == profile["os"] or (profile["os"] == "linux" and observed_os == "ubuntu-24.04")},
        {"id": "architecture", "ok": observed_arch == profile["architecture"]},
        {"id": "node-major", "ok": (major := node_major()) is not None and major >= profile["node_major"], "observed_major": major},
    ]
    for command in profile["commands"]:
        checks.append({"id": f"command-{command}", "ok": shutil.which(command) is not None})
    checks.extend([
        {"id": "docker-daemon", "ok": docker_daemon()},
        {"id": "docker-compose", "ok": docker_compose()},
    ])
    status = "ready" if all(check["ok"] for check in checks) else "not_ready"
    declarations = {key: profile[key] for key in ("co_located", "dedicated", "failure_retention", "labels")}
    print(json.dumps({"schema": "uat-infra-report-v1", "status": status, "profile": profile_id, "executor": profile["executor"], "checks": checks, "declarations": declarations}, sort_keys=True))
    return 0 if status == "ready" else 3


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate and diagnose a UAT runner contract")
    parser.add_argument("command", choices=("plan", "validate", "doctor"))
    parser.add_argument("--config", type=Path)
    parser.add_argument("--profile")
    parser.add_argument("--project-root", type=Path, default=Path("."))
    args = parser.parse_args(argv)
    if args.command == "plan":
        return run_plan(args.project_root, args.profile or "browser-uat")
    if args.config is None:
        parser.error("--config is required for validate and doctor")
    try:
        config = load_config(args.config)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        return fail(str(error), 2)
    if args.command == "validate":
        print(json.dumps({"schema": "uat-infra-report-v1", "status": "valid", "profiles": sorted(config["profiles"])}, sort_keys=True))
        return 0
    if args.profile not in config["profiles"]:
        return fail("doctor requires a configured profile", 2)
    return run_doctor(args.profile, config["profiles"][args.profile])


if __name__ == "__main__":
    sys.exit(main())
