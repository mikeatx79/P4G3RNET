# Self-hosting and operations

P4G3RNET is a long-lived stateful TCP service. GitHub Pages can serve docs, not live Telnet or SSH. Use existing equipment; no paid cloud service or payment-enabled account is required.

Follow the [root README](../README.md) for native Python and Docker. A spare PC, Linux machine, NAS with container support or Raspberry Pi is suitable for testing. Capacity has not been benchmarked.

Keep the default loopback addresses during private sysop account setup. Then bind to a specific private LAN address, and restrict firewall access to the private subnet. Do not port-forward TCP 2323; Pager Telnet is plaintext. Desktop SSH TCP 2222 requires prior public key registration and host key verification.

## Native service (optional)

On Linux, after preparing a checkout and configuration, you may run a dedicated unprivileged service. Example systemd unit — adapt paths/account to your installation:

```ini
[Unit]
Description=P4G3RNET BBS
After=network.target

[Service]
Type=simple
User=bbs
WorkingDirectory=/home/bbs/P4G3RNET
ExecStart=/usr/bin/python3 -m pagerbbs
Restart=on-failure
PrivateTmp=true
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
```

Ensure the service account owns the configured data directory and host key path. If you install optional dependencies into a venv, use that Python executable. Run a single process for each database; presence, rate limits and maintenance are process-local.

## Docker

Create config.toml before running Docker Compose. It is mounted read-only. Data and the host key persist in the named bbs_data volume. Default host publishing is loopback only; set BBS_BIND_IP to the host's private LAN IPv4 in an untracked .env file or environment to enable LAN access after bootstrapping locally. Container-internal bind addresses are overridden by Compose. Use docker compose logs bbs to diagnose startup.

## Backups and upgrades

Stop the service before backing up SQLite. Copy the entire data directory, any WAL/SHM files, config.toml and SSH host key to private backup storage. For Docker, use your host's volume backup facility on bbs_data while stopped and separately back up config.toml. Restore with the same ownership/layout. Never commit these files to Git.

Before upgrading, back up, git pull, and restart (or rebuild Docker). Do not remove the named volume. Verify login from your desktop and Pager after each upgrade.

No public hosting or cloud infrastructure has been provisioned.
