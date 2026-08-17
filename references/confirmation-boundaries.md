# Confirmation boundaries

Read-only discovery, contract validation, and host diagnosis may run automatically. Require explicit confirmation before any external state change, including account registration, terms acceptance, MFA, billing, cloud/IAM/network resources, runner registration, secret changes, package installation, reboot, major upgrade, database migration, volume deletion, or production promotion.

Store secrets only in the approved secret manager or CI environment. Generate private keys locally with restrictive permissions, upload only public keys, and avoid printing values. Never use a remote Docker daemon for UAT.
