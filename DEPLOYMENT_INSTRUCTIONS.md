# AudioBook Maps Deployment Instructions

This guide deploys the app on a dedicated Linux server with an NVIDIA GPU (e.g. i5 + RTX 3060), using:

- Ollama for local model inference
- Flask app as a systemd service
- Caddy reverse proxy with automatic HTTPS

---

## 0) Assumptions

- OS: Ubuntu 22.04/24.04 (or Debian equivalent)
- Domain: `maps.yourdomain.com` (recommended)
- App directory on server: `/opt/audiobookmaps`
- App listens on `127.0.0.1:5000`

If you do not want a domain yet, you can run HTTP on LAN first and add HTTPS later.

---

## 1) Base system setup

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y git curl build-essential python3 python3-venv python3-pip ufw
```

---

## 2) Install NVIDIA driver + verify GPU

On Ubuntu, install recommended driver:

```bash
sudo ubuntu-drivers autoinstall
sudo reboot
```

After reboot:

```bash
nvidia-smi
```

You should see the RTX 3060 listed.

---

## 3) Install Ollama + model

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama --version
```

Start/enable Ollama service:

```bash
sudo systemctl enable ollama
sudo systemctl start ollama
sudo systemctl status ollama --no-pager
```

Pull base model:

```bash
ollama pull llama3.1:8b
```

If using your custom `Modelfile`, from app directory later:

```bash
ollama create audiobookmaps -f Modelfile
```

Check models:

```bash
curl http://127.0.0.1:11434/api/tags
```

---

## 4) Deploy app code

```bash
sudo mkdir -p /opt/audiobookmaps
sudo chown -R "$USER":"$USER" /opt/audiobookmaps
cd /opt/audiobookmaps
```

Copy your project into `/opt/audiobookmaps` (git clone or rsync/scp).

Create venv and install deps:

```bash
python3 -m venv .AudioBookMapsVenv
source .AudioBookMapsVenv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

Quick local run test:

```bash
python app.py
```

Then open `http://SERVER_IP:5000` from LAN (stop app after testing).

---

## 5) Create systemd service for Flask app

Create `/etc/systemd/system/audiobookmaps.service`:

```ini
[Unit]
Description=AudioBook Maps Flask App
After=network.target ollama.service
Requires=ollama.service

[Service]
Type=simple
User=YOUR_LINUX_USER
Group=YOUR_LINUX_USER
WorkingDirectory=/opt/audiobookmaps
Environment="OLLAMA_URL=http://127.0.0.1:11434"
Environment="ABM_MODEL=audiobookmaps"
ExecStart=/opt/audiobookmaps/.AudioBookMapsVenv/bin/python /opt/audiobookmaps/app.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Replace `YOUR_LINUX_USER` with your username.

Enable and start:

```bash
sudo systemctl daemon-reload
sudo systemctl enable audiobookmaps
sudo systemctl start audiobookmaps
sudo systemctl status audiobookmaps --no-pager
```

Logs:

```bash
journalctl -u audiobookmaps -f
```

---

## 6) Install Caddy reverse proxy (HTTPS)

Install Caddy:

```bash
sudo apt install -y debian-keyring debian-archive-keyring apt-transport-https
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | sudo gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' | sudo tee /etc/apt/sources.list.d/caddy-stable.list
sudo apt update
sudo apt install -y caddy
```

Set Caddyfile at `/etc/caddy/Caddyfile`:

```caddyfile
maps.yourdomain.com {
    reverse_proxy 127.0.0.1:5000

    header {
        X-Content-Type-Options nosniff
        X-Frame-Options SAMEORIGIN
        Referrer-Policy strict-origin-when-cross-origin
    }
}
```

Validate and restart:

```bash
sudo caddy validate --config /etc/caddy/Caddyfile
sudo systemctl restart caddy
sudo systemctl status caddy --no-pager
```

Caddy automatically provisions TLS certificates if DNS is pointed correctly.

---

## 7) DNS + router

1. Create DNS `A` record:
   - `maps.yourdomain.com` -> your public IP
2. Router/NAT forward:
   - External `80` -> server `80`
   - External `443` -> server `443`
3. (Optional) block external access to port `5000`; keep that internal only.

---

## 8) Firewall (UFW)

```bash
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
sudo ufw status
```

Do **not** open 5000 publicly when using Caddy.

---

## 9) Validate end-to-end

- `https://maps.yourdomain.com` loads title page
- Model dropdown shows `audiobookmaps` (or `llama3.1:8b`)
- Upload/paste a chapter and maps render
- Check app logs: `journalctl -u audiobookmaps -f`
- Check Ollama logs: `journalctl -u ollama -f`

---

## 10) Performance notes for RTX 3060

- Desktop RTX 3060 usually has 12 GB VRAM; ideal for `llama3.1:8b` quantized.
- Keep `ABM_MODEL=audiobookmaps` (built from 8b) for best extraction quality/speed.
- First request is slower (model warm-up). Later chapter requests are faster.

---

## 11) Update workflow

```bash
cd /opt/audiobookmaps
git pull
source .AudioBookMapsVenv/bin/activate
pip install -r requirements.txt
ollama create audiobookmaps -f Modelfile   # if Modelfile changed
sudo systemctl restart audiobookmaps
```

---

## 12) Troubleshooting quick commands

```bash
curl -s http://127.0.0.1:11434/api/tags | jq
curl -s http://127.0.0.1:5000/api/status
sudo systemctl status audiobookmaps --no-pager
sudo systemctl status ollama --no-pager
sudo systemctl status caddy --no-pager
```

If `jq` is missing:

```bash
sudo apt install -y jq
```

---

## Minimal no-domain mode (LAN only)

If you want simple LAN access first:

- Skip Caddy/DNS/NAT.
- Keep Flask listening on `0.0.0.0:5000`.
- Open only `5000/tcp` in LAN firewall if needed.
- Access `http://SERVER_LAN_IP:5000`.

Then later switch to Caddy + HTTPS for public access.
