# UAT Infrastructure Skill

`uat-infra` is a portable Agent Skill for safely validating the execution host for reproducible Docker browser UAT and release gates. It complements browser-UAT skills; it does not create cloud accounts, install software, register runners, or handle credentials.

## What it does

- Validates a small, credential-free runner contract before CI wiring is added.
- Runs a read-only readiness check on an already prepared Linux host.
- Emits bounded JSON suitable for a release gate or a CI diagnostic.
- Makes confirmation boundaries explicit for account, credential, network, and infrastructure changes.

## Install as an Agent Skill

Clone this repository, then expose it to your agent tool as a skill directory. For example, Claude Code accepts:

```sh
mkdir -p ~/.claude/skills
ln -s /path/to/uat-infra/skills/uat-infra ~/.claude/skills/uat-infra
```

Cursor also discovers the compatible `~/.claude/skills/uat-infra` location. Codex users can link it into their configured skills directory. Restart or open a new agent session after installation.

## Runner contract

When a project has no contract yet, ask an agent to use the skill. It can produce a read-only proposal from the project's Compose and Node-version signals:

```sh
python3 skills/uat-infra/scripts/uat_infra.py plan --project-root .
```

The command never writes files. Review and explicitly approve the resulting `uat.infra.json` before the agent creates it. A typical proposal is:

```json
{
  "version": 1,
  "profiles": {
    "browser-uat": {
      "executor": "github_hosted",
      "os": "ubuntu-24.04",
      "architecture": "x64",
      "node_major": 22,
      "commands": ["git", "node", "docker"],
      "docker_compose": true,
      "co_located": true,
      "failure_retention": "artifacts_only",
      "dedicated": false,
      "labels": ["browser-uat"]
    }
  }
}
```

Validate the contract before adding CI wiring:

```sh
python3 skills/uat-infra/scripts/uat_infra.py validate --config uat.infra.json
```

On a prepared, dedicated host, run the read-only doctor:

```sh
python3 skills/uat-infra/scripts/uat_infra.py doctor --config uat.infra.json --profile browser-uat
```

See [the skill workflow](skills/uat-infra/SKILL.md) for the agent workflow and [its references](skills/uat-infra/references/) for executor and confirmation semantics.

## Safety boundary

This repository deliberately does not select a provider, create accounts or resources, inject secrets, install software, register runners, change firewalls, start Docker, or run the browser test flow. Those actions remain subject to explicit confirmation in the target project.

## Development

```sh
python3 -m unittest discover -s tests -v
```

Licensed under [MIT](LICENSE).
