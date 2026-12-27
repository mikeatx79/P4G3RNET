# Pager BBS — deployment & operations

A BBS is a **long-lived, stateful TCP service**, so "serverless" (Lambda / scale
-to-zero) does not fit — telnet/SSH sessions stay open. Run it on a small
**always-on VM**. The recommended, genuinely-free host is **Oracle Cloud Always
Free (Arm)**. This guide covers that, alternatives, running it reliably, and
scaling.

> Capacity: a turn-based text BBS is mostly-idle sockets, so a single small VM
> serves a **low-thousands of concurrent users**; see "Scaling" below.

## 1. Oracle Cloud Always Free (recommended)

Always-Free Arm allowance (as of 2026-06-15, Oracle **halved** it): **2 OCPU /
12 GB RAM** total (was 4/24), 200 GB block storage, 10 TB/mo egress. Plenty for
a BBS.

Two gotchas:
- **Idle reclamation.** Oracle may reclaim an idle Always-Free VM (7-day P95 CPU
  <20%). A quiet BBS can trip this — **upgrade the account to Pay-As-You-Go**
  (you still pay nothing within the free caps) to be exempt.
- **"Out of host capacity."** Arm capacity is often exhausted in busy regions;
  pick a quieter home region or retry.

Create the VM:
1. Console → Compute → Instances → Create. Shape **VM.Standard.A1.Flex**, 2
   OCPU / 12 GB (look for the "Always Free-eligible" tag). Image: Ubuntu 24.04
   (aarch64). Assign a public IPv4. Upload your SSH public key.
2. SSH in: `ssh ubuntu@<PUBLIC_IP>`.

**Open the port in BOTH firewall layers** (missing either fails silently). Say
telnet 2323 + ssh 2222:

VCN Security List (console) → Add Ingress Rules: source `0.0.0.0/0`, TCP, dest
port `2323` (and a second for `2222`).

OS firewall (Oracle Ubuntu images default-deny via iptables):
```bash
sudo iptables -I INPUT -p tcp --dport 2323 -j ACCEPT
sudo iptables -I INPUT -p tcp --dport 2222 -j ACCEPT
sudo apt-get install -y iptables-persistent && sudo netfilter-persistent save
```
(Oracle Linux instead uses firewalld: `sudo firewall-cmd --permanent
--add-port=2323/tcp --add-port=2222/tcp && sudo firewall-cmd --reload`.)

Verify from your laptop: `nc -vz <PUBLIC_IP> 2323`.

## 2. Alternatives

- **Google Cloud e2-micro** always-free (us-west1/central1/east1), 1 GB RAM —
  fine for a small board; simpler firewall (VPC rule only).
- **fly.io** — no longer free; a 256 MB always-on machine is ~$2–5/mo (don't
  enable scale-to-zero; a raw TCP listener can't cold-start).
- **Self-host at home** — avoid: CGNAT/dynamic IP/exposing your LAN; if you must,
  use a cheap VPS + WireGuard reverse tunnel (at which point just use the VPS).

## 3. Run it

### Docker (simplest)
```bash
git clone <repo> && cd pager-bbs
docker compose up -d        # builds, runs telnet :2323 + ssh :2222
docker compose logs -f
```
The compose file already runs non-root, read-only rootfs, raised fd ulimit,
`restart: unless-stopped`, and persists `./data` (SQLite + SSH host key).

### systemd (no Docker)
```bash
sudo useradd --system --home-dir /opt/bbs --shell /usr/sbin/nologin bbs
sudo mkdir -p /opt/bbs && sudo chown bbs /opt/bbs
sudo -u bbs python3 -m venv /opt/bbs/.venv
sudo -u bbs /opt/bbs/.venv/bin/pip install asyncssh
# copy the pagerbbs/ package + config.toml into /opt/bbs
```
`/etc/systemd/system/bbs.service`:
```ini
[Unit]
Description=Pager BBS
After=network-online.target
Wants=network-online.target
[Service]
User=bbs
WorkingDirectory=/opt/bbs
ExecStart=/opt/bbs/.venv/bin/python -m pagerbbs -c /opt/bbs/config.toml
Restart=always
RestartSec=3
LimitNOFILE=1048576
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
ReadWritePaths=/opt/bbs/data
[Install]
WantedBy=multi-user.target
```
```bash
sudo systemctl enable --now bbs
journalctl -u bbs -f
```
Ports 2323/2222 are >1024, so no capability is needed to bind them.

## 4. Security ops

- Keep the **host** sshd on 22, key-only (`PasswordAuthentication no`); the BBS
  listens on its own 2222/2323 as the `bbs` user.
- **fail2ban** protects host sshd out of the box (`apt install fail2ban`; set
  `ignoreip` to your IP). The BBS does its own per-IP + auth rate limiting
  (config `[security]`).
- `unattended-upgrades` for automatic security patches.
- Firewall: allow only 22, 2323, 2222 inbound.

## 5. Scaling

Start on SQLite/WAL (default) — perfect for one host, even multi-process.

1. **One process**: thousands of idle telnet sessions on the 2-OCPU VM.
2. **One process per core** with `SO_REUSEPORT` (transports already pass
   `reuse_port=True`): run two copies under a systemd template; the kernel load
   -balances accepts. Optional `uvloop` for more headroom.
3. **Multiple VMs** behind an **L4/TCP** load balancer (HAProxy/nginx stream /
   OCI NLB) + **PostgreSQL** (move when you cross one host, or hit write
   contention) + Redis/PG `LISTEN/NOTIFY` for cross-process presence/chat. All
   SQL is behind `db.py`, so the Postgres swap is localized.

## 6. Backups

The whole world is one SQLite file: `data/pagerbbs.db` (+ `-wal`/`-shm`).
`sqlite3 data/pagerbbs.db ".backup data/backup.db"` (safe while running), or just
copy the file during a quiet window. Keep the `ssh_host_key` too so clients don't
see a changed host key.
