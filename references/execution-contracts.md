# Execution contracts

`github_hosted` runs each job on an ephemeral provider machine. It can retain uploaded artifacts only; it cannot retain a live Docker environment after a failure.

`prepared_host` is an existing, dedicated, approved machine. Docker, Compose, browser test, application checkout, and UAT runner are co-located. Keep test ports loopback-only and restrict the runner to trusted release commits.

The contract requires Docker Engine and the Docker Compose plugin, alongside explicit OS, architecture, command, label, Node-major, co-location, and retention requirements. It deliberately excludes URLs, environment variables, probe commands, secrets, provider names, and cloud resources. Labels, dedication, co-location, and retention are operator declarations; the doctor reports them separately and does not claim it can prove them locally.
