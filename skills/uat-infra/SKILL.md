---
name: uat-infra
description: Validate a confirmation-gated CI or cloud runner for reproducible Docker browser UAT and release gates. Use when Codex needs to assess an explicitly selected GitHub-hosted or prepared self-hosted runner, diagnose runner capacity and required tools, or add safe runner readiness checks without creating accounts, exposing credentials, or changing production.
---

# UAT Infrastructure

Use this skill as the infrastructure companion to `uat-browser`. Keep browser UAT, Compose lifecycle, target/data-access gates, and evidence inside `uat-browser`; use this skill only to validate an explicitly chosen execution host.

## Safe workflow

1. If the project has no `uat.infra.json`, run `scripts/uat_infra.py plan --project-root <project>` to produce a read-only, credential-free candidate configuration. Inspect its detection output and proposed profile; it never writes files or modifies CI.
2. Present the proposed `uat.infra.json` and any CI wiring as a single reviewable change. Write them only after the user explicitly confirms the proposed files.
3. Run `scripts/uat_infra.py validate --config uat.infra.json` before adding CI wiring. The command accepts a closed, credential-free contract.
4. Run `scripts/uat_infra.py doctor --config uat.infra.json --profile <id>` on a prepared host. It is read-only and emits bounded JSON without paths, environment values, or credentials.
5. Use a `github_hosted` profile only for artifact-based failure retention. Use a `prepared_host` profile only for a dedicated, already approved machine with co-located Docker and browser UAT.
6. Require explicit user confirmation before installation, runner registration, credential injection, provider resource creation, firewall changes, updates, or destruction. Keep secrets in the provider secret store.

Do not choose a provider, create an account, perform MFA/CAPTCHA/payment flows, call cloud APIs, start Docker, or execute UAT flows. A project can own resource names and service identities; a real person or organization must own the external account.

## Resources

- Run `scripts/uat_infra.py --help` for the contract validator and host doctor.
- Run `scripts/uat_infra.py plan --project-root <project>` to discover a candidate configuration without writing it.
- Read `references/execution-contracts.md` for executor and retention semantics.
- Read `references/confirmation-boundaries.md` before adding provider integration, secret setup, installation, or upgrade work.
