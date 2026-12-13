# Deployment guide

How url@himc29 is deployed on a Raspberry Pi 2 Model B behind a Cloudflare Tunnel, served at `https://url.himc29.dev`.

## Overview

```
Browser -> Cloudflare (HTTPS, Turnstile) -> cloudflared tunnel -> Gunicorn (127.0.0.1:8000) -> Flask -> SQLite on HDD
```

- **Hardware:** Raspberry Pi 2 Model B (32-bit ARMv7), Raspberry Pi OS, Python 3.11
- **Storage:** 1 TB ext4 HDD mounted at `/mnt/nas`; the database lives in `/mnt/nas/url-at-himc29-data/`
- **App server:** Gunicorn, 1 worker with 4 threads, bound to localhost only
- **Public access:** Cloudflare Tunnel (no port forwarding, home IP stays hidden)
- **Bot protection:** Cloudflare Turnstile plus per-IP rate limiting

## 1. Prerequisites

- A domain on Cloudflare (here: `himc29.dev`, using the subdomain `url.himc29.dev`)
- SSH access to the Pi
- The data drive formatted as **ext4** and mounted at boot via `/etc/fstab` (use the UUID from `blkid`). Do not use NTFS or exFAT, and never put the SQLite DB on a network share.

Check the mount:

```bash
lsblk -f
grep nas /etc/fstab
```

## 2. Database folder

```bash
mkdir -p /mnt/nas/url-at-himc29-data
```

The app creates `links.db` here on first run. Do not open the DB from another computer over Samba while the app is running, as this can corrupt it.

## 3. App setup

```bash
cd ~
git clone https://github.com/HimC29/url-at-himc29
cd url-at-himc29
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt gunicorn
```

On a Pi 2, `python3 -m venv` and `pip install` can take a few minutes with no output.

## 4. Configuration (`.env`)

Create `~/url-at-himc29/.env` (never commit this file):

```
DB_LOCATION=/mnt/nas/url-at-himc29-data/links.db
BASE_URL=https://url.himc29.dev
TRUST_PROXY_HEADERS=true
TURNSTILE_SECRET_KEY=<your Turnstile secret key>
```

- `TRUST_PROXY_HEADERS=true` is safe only because Gunicorn listens on `127.0.0.1`, so only the tunnel can reach it. Without it, every visitor shares one rate limit.
- `TURNSTILE_SECRET_KEY` must be set together with the site key used in the frontend build (section 5), or link creation will fail.

## 5. Frontend build

Build on a PC, not on the Pi (Node builds on a Pi 2 are very slow).

On the PC, create `frontend/.env.local` (never commit this file):

```
VITE_TURNSTILE_SITE_KEY=<your Turnstile site key>
```

Build and copy to the Pi:

```bash
cd frontend
npm install
npm run build
```

On the Pi, remove the old build so no stale files remain:

```bash
rm -rf ~/url-at-himc29/frontend/dist
```

From the PC:

```bash
scp -r frontend/dist <user>@<pi-ip>:~/url-at-himc29/frontend/
```

No backend restart is needed after a frontend-only update.

## 6. systemd service for the app

`/etc/systemd/system/urlshort.service`:

```ini
[Unit]
Description=url@himc29 Flask app
After=network.target
RequiresMountsFor=/mnt/nas

[Service]
User=himc29
WorkingDirectory=/home/himc29/url-at-himc29
ExecStart=/home/himc29/url-at-himc29/venv/bin/gunicorn --workers 1 --threads 4 --bind 127.0.0.1:8000 app:app
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

`RequiresMountsFor=/mnt/nas` stops the app from starting (and creating an empty DB elsewhere) if the drive is not mounted.

Enable and start:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now urlshort
systemctl status urlshort --no-pager
curl -I http://127.0.0.1:8000/
```

## 7. Cloudflare Tunnel

Install `cloudflared` (the Pi 2 B uses the `armhf` build):

```bash
cd ~
wget https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-armhf.deb
sudo dpkg -i cloudflared-linux-armhf.deb
```

Authenticate, create the tunnel, and add the DNS record:

```bash
cloudflared tunnel login
cloudflared tunnel create url-at-himc29
cloudflared tunnel route dns url-at-himc29 url.himc29.dev
```

`tunnel login` prints a URL. Open it in a browser, pick the domain, and authorize.

Copy the credentials and write the config:

```bash
sudo mkdir -p /etc/cloudflared
sudo cp ~/.cloudflared/<TUNNEL_ID>.json /etc/cloudflared/
sudo nano /etc/cloudflared/config.yml
```

`/etc/cloudflared/config.yml`:

```yaml
tunnel: <TUNNEL_ID>
credentials-file: /etc/cloudflared/<TUNNEL_ID>.json
ingress:
    - hostname: url.himc29.dev
      service: http://127.0.0.1:8000
    - service: http_status:404
```

Install as a service:

```bash
sudo cloudflared service install
sudo systemctl enable --now cloudflared
systemctl status cloudflared --no-pager
```

## 8. Turnstile (captcha)

1. In the Cloudflare dashboard, open **Turnstile** and add a widget for the hostname `url.himc29.dev` (mode: Managed).
2. Put the **site key** in `frontend/.env.local` on the PC and rebuild (section 5).
3. Put the **secret key** in `.env` on the Pi, then `sudo systemctl restart urlshort`.

Invisible mode is not used. It would require referencing Cloudflare's Turnstile Privacy Addendum in the privacy policy (which the policy already does).

## 9. Cron jobs

Edit with `crontab -e`:

```cron
# Nightly DB backup at 3:00 (one file per weekday, e.g. links-Mon.db)
0 3 * * * sqlite3 /mnt/nas/url-at-himc29-data/links.db ".backup '/home/himc29/backups/links-$(date +\%a).db'"

# Nightly cleanup at 3:30: delete rate-limit rows (client IPs) older than 1 day
30 3 * * * sqlite3 /mnt/nas/url-at-himc29-data/links.db "DELETE FROM rate_limits WHERE window_start < strftime('\%Y-\%m-\%dT\%H:\%M:\%S', 'now', '-1 day');"
```

Notes:

- The `\%` escapes are required inside crontab. When running these commands manually in a shell, remove the backslashes.
- Create the backup folder first: `mkdir -p ~/backups` and install the tool with `sudo apt install sqlite3`.
- Backups are stored on the SD card, so they survive an HDD failure. Occasionally copy one to another machine.
- The cleanup job exists because the app does not delete old `rate_limits` rows itself, and the privacy policy promises IPs are deleted within about 24 hours.

## 10. Updating

Backend change:

```bash
cd ~/url-at-himc29
git pull
source venv/bin/activate
pip install -r requirements.txt
sudo systemctl restart urlshort
```

Frontend change: rebuild on the PC and copy `dist` over (section 5).

## 11. Troubleshooting

```bash
journalctl -u urlshort -n 30 --no-pager     # app logs
journalctl -u cloudflared -n 30 --no-pager  # tunnel logs
systemctl status urlshort --no-pager
systemctl status cloudflared --no-pager
curl -I http://127.0.0.1:8000/              # test the app locally, bypassing the tunnel
```

| Symptom                              | Likely cause                                                                   |
| ------------------------------------ | ------------------------------------------------------------------------------ |
| Site unreachable, local `curl` works | Tunnel down or wrong `service:` URL in `config.yml`                            |
| Local `curl` fails                   | App not running, wrong port, or DB drive not mounted                           |
| Link creation returns 403            | Turnstile keys missing or mismatched (site key in build, secret key in `.env`) |
| All visitors rate-limited together   | `TRUST_PROXY_HEADERS` not set to `true`                                        |
| App won't start after reboot         | `/mnt/nas` not mounted; check `/etc/fstab` and `lsblk -f`                      |

## 12. Never commit these

- `.env`
- `frontend/.env.local`
- `~/.cloudflared/*.json`, `/etc/cloudflared/*.json` and `cert.pem` (tunnel credentials)
- The database or any backups

## 13. Reboot test

After any major change, run `sudo reboot` and confirm that the drive mounts, the app starts, the tunnel reconnects, and `https://url.himc29.dev` loads without manual steps.
