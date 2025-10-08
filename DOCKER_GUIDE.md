# Docker Deployment Guide

## 🐳 Quick Start

### Prerequisites
- Docker installed
- Docker Compose installed
- Telegram bot token and chat ID

### Option 1: Using docker-compose (Recommended)

1. **Configure your credentials in config.yaml**
   ```bash
   # Make sure config.yaml has your Telegram credentials
   ```

2. **Create data directory**
   ```bash
   mkdir -p data
   ```

3. **Start the container**
   ```bash
   docker-compose up -d
   ```

4. **Check logs**
   ```bash
   docker-compose logs -f
   ```

### Option 2: Using environment variables

1. **Set environment variables**
   ```bash
   export TELEGRAM_BOT_TOKEN="your_bot_token_here"
   export TELEGRAM_CHAT_ID="your_chat_id_here"
   ```

2. **Start the container**
   ```bash
   docker-compose up -d
   ```

---

## 📋 Detailed Setup

### Step 1: Build the Docker Image

```bash
# Build from Dockerfile
docker-compose build

# Or build manually
docker build -t btc-tracker .
```

### Step 2: Configure

You have two options for configuration:

#### A. Using config.yaml (Recommended)

Edit `config.yaml` with your settings:
```yaml
telegram:
  bot_token: "YOUR_BOT_TOKEN"
  chat_id: "YOUR_CHAT_ID"

thresholds:
  TopSignalIndex:
    high: 75
    low: 25
    enabled: true

extreme_alerts:
  mvrv_extreme:
    threshold: 0.90
    enabled: true
  puell_extreme:
    threshold: 0.95
    enabled: true
  rupl_extreme:
    threshold: 0.90
    enabled: true
```

#### B. Using Environment Variables

Edit `docker-compose.yml`:
```yaml
environment:
  - TELEGRAM_BOT_TOKEN=your_token_here
  - TELEGRAM_CHAT_ID=your_chat_id_here
```

### Step 3: Create Data Directory

```bash
# Create directory for persistent data
mkdir -p data

# Optional: Set permissions
chmod 755 data
```

This directory will contain:
- `tracker_state.json` - Alert state and history
- `tracker.log` - Application logs

### Step 4: Run

```bash
# Start in background
docker-compose up -d

# Start with logs
docker-compose up

# Start with specific compose file
docker-compose -f docker-compose.yml up -d
```

---

## 🔧 Docker Commands

### Container Management

```bash
# Start container
docker-compose up -d

# Stop container
docker-compose down

# Restart container
docker-compose restart

# View status
docker-compose ps

# Remove container (keeps data)
docker-compose down

# Remove container and volumes (deletes data!)
docker-compose down -v
```

### Logs and Monitoring

```bash
# View live logs
docker-compose logs -f

# View last 100 lines
docker-compose logs --tail=100

# View logs for specific service
docker-compose logs btc-tracker

# Check container health
docker inspect btc-tracker | grep -A 10 Health
```

### Debugging

```bash
# Enter container shell
docker exec -it btc-tracker sh

# Run command in container
docker exec btc-tracker python -c "import main; print('OK')"

# View container stats
docker stats btc-tracker

# Inspect container
docker inspect btc-tracker
```

---

## 📁 Volume Mapping

The container uses volumes for persistent data:

```yaml
volumes:
  # Config file (read-only)
  - ./config.yaml:/app/config.yaml:ro
  
  # Data directory (read-write)
  - ./data:/app/data
```

**Local path → Container path**
- `./config.yaml` → `/app/config.yaml`
- `./data/` → `/app/data/`

### Data Directory Contents

```
data/
├── tracker_state.json    # Alert states, price history, ATH
└── tracker.log          # Application logs
```

---

## 🔄 Updates and Maintenance

### Update the Container

```bash
# Stop container
docker-compose down

# Pull latest code
git pull

# Rebuild image
docker-compose build

# Start updated container
docker-compose up -d
```

### Reset State (Re-trigger All Alerts)

```bash
# Remove state file
rm data/tracker_state.json

# Restart container
docker-compose restart
```

### View Logs

```bash
# In container
docker exec btc-tracker cat /app/data/tracker.log

# On host
cat data/tracker.log

# Live tail
tail -f data/tracker.log
```

### Backup Data

```bash
# Backup data directory
tar -czf btc-tracker-backup-$(date +%Y%m%d).tar.gz data/

# Or just copy
cp -r data/ data-backup/
```

---

## ⚙️ Configuration Options

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `DATA_DIR` | Directory for state and logs | `/app/data` |
| `TELEGRAM_BOT_TOKEN` | Telegram bot token | From config.yaml |
| `TELEGRAM_CHAT_ID` | Telegram chat ID | From config.yaml |
| `CHECK_INTERVAL` | Seconds between checks | `3600` (1 hour) |
| `COOLDOWN_PERIOD` | Seconds between duplicate alerts | `7200` (2 hours) |
| `TZ` | Container timezone | `UTC` |

### Resource Limits

Default limits in docker-compose.yml:
```yaml
deploy:
  resources:
    limits:
      cpus: '0.5'        # Max 50% of 1 CPU
      memory: 256M       # Max 256MB RAM
    reservations:
      cpus: '0.25'       # Reserve 25% CPU
      memory: 128M       # Reserve 128MB RAM
```

Adjust based on your needs:
```yaml
# For lower resource usage
limits:
  cpus: '0.25'
  memory: 128M

# For higher performance
limits:
  cpus: '1.0'
  memory: 512M
```

---

## 🏥 Health Checks

The container includes health checks:

```yaml
healthcheck:
  test: ["CMD", "python", "-c", "import os; exit(0 if os.path.exists('/app/data/tracker_state.json') else 1)"]
  interval: 5m           # Check every 5 minutes
  timeout: 10s          # Timeout after 10 seconds
  retries: 3            # Retry 3 times before unhealthy
  start_period: 30s     # Wait 30s before starting checks
```

**Check health status:**
```bash
docker inspect btc-tracker | jq '.[0].State.Health'
```

---

## 🚨 Error Alerts

The tracker automatically sends Telegram alerts for:

### API Errors
- ⚠️ API Timeout
- ⚠️ API Connection Error
- ⚠️ API HTTP Error (404, 500, etc.)
- ⚠️ Invalid JSON response

### Metric Errors
- ⚠️ Missing critical metrics (MVRV, Puell, RUPL)
- ⚠️ Metric unavailable

### Example Error Alert
```
⚠️ TRACKER ERROR ⚠️

Type: API Connection Error
Error: Cannot connect to API: https://...

The tracker encountered an issue and will retry.
⏰ 2025-10-08 15:30:45 UTC
```

The tracker will:
1. Log the error
2. Send Telegram notification
3. Continue running
4. Retry on next cycle

---

## 🎯 Production Deployment

### Recommended Setup

1. **Use docker-compose**
   ```bash
   docker-compose up -d
   ```

2. **Enable restart policy**
   ```yaml
   restart: unless-stopped
   ```

3. **Set up log rotation**
   ```yaml
   logging:
     driver: "json-file"
     options:
       max-size: "10m"
       max-file: "3"
   ```

4. **Monitor with health checks**
   ```bash
   # Add to crontab
   */5 * * * * docker inspect btc-tracker | grep -q '"Status":"healthy"' || docker restart btc-tracker
   ```

5. **Regular backups**
   ```bash
   # Daily backup script
   0 0 * * * tar -czf /backups/btc-tracker-$(date +\%Y\%m\%d).tar.gz /path/to/data/
   ```

### Server Deployment

```bash
# On your server
git clone https://github.com/yourusername/cbbi-tracker.git
cd cbbi-tracker

# Configure
cp config.example.yaml config.yaml
nano config.yaml  # Add your credentials

# Create data directory
mkdir -p data

# Start container
docker-compose up -d

# Verify it's running
docker-compose ps
docker-compose logs --tail=50
```

### Auto-start on Server Reboot

Docker Compose with `restart: unless-stopped` will automatically restart the container after a server reboot.

Or use systemd:

```bash
# Create /etc/systemd/system/btc-tracker.service
[Unit]
Description=BTC Tracker Docker Container
Requires=docker.service
After=docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
WorkingDirectory=/path/to/cbbi-tracker
ExecStart=/usr/local/bin/docker-compose up -d
ExecStop=/usr/local/bin/docker-compose down
TimeoutStartSec=0

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable btc-tracker
sudo systemctl start btc-tracker
```

---

## 🐛 Troubleshooting

### Container Won't Start

```bash
# Check logs
docker-compose logs

# Check if port is in use
docker-compose ps

# Remove and recreate
docker-compose down
docker-compose up -d
```

### No Alerts Received

```bash
# Check if container is running
docker-compose ps

# Check logs for errors
docker-compose logs | grep ERROR

# Test Telegram credentials
docker exec btc-tracker python -c "
from main import CBBITracker
t = CBBITracker()
t.send_telegram_message('Test from Docker')
"

# Verify config
docker exec btc-tracker cat /app/config.yaml
```

### Permission Issues

```bash
# Fix data directory permissions
sudo chown -R $(id -u):$(id -g) data/

# Or make it world-writable (less secure)
chmod 777 data/
```

### High Memory Usage

```bash
# Check resource usage
docker stats btc-tracker

# Reduce memory limit
# Edit docker-compose.yml
limits:
  memory: 128M

# Restart
docker-compose restart
```

### Container Keeps Restarting

```bash
# Check why it's restarting
docker logs btc-tracker

# Check health status
docker inspect btc-tracker | jq '.[0].State'

# Disable health check temporarily
# Comment out healthcheck in docker-compose.yml
docker-compose up -d
```

---

## 📊 Example Deployment Scenarios

### Scenario 1: Home Server

```bash
# Simple setup on Raspberry Pi or home server
cd ~/cbbi-tracker
docker-compose up -d

# Monitor
watch docker-compose ps
```

### Scenario 2: Cloud VPS (DigitalOcean, Linode, etc.)

```bash
# SSH to server
ssh user@your-server.com

# Install Docker
curl -fsSL https://get.docker.com | sh

# Clone and run
git clone https://github.com/yourusername/cbbi-tracker.git
cd cbbi-tracker
cp config.example.yaml config.yaml
nano config.yaml
docker-compose up -d
```

### Scenario 3: Multiple Instances

```bash
# Run multiple trackers with different configs
docker-compose -f docker-compose.conservative.yml up -d
docker-compose -f docker-compose.aggressive.yml up -d
```

---

## 🎓 Best Practices

1. ✅ Always use volume for data persistence
2. ✅ Set resource limits
3. ✅ Enable log rotation
4. ✅ Use health checks
5. ✅ Monitor container status
6. ✅ Regular backups of data/
7. ✅ Keep Docker images updated
8. ✅ Use environment variables for secrets
9. ✅ Check logs periodically
10. ✅ Test error alerts

---

## 🆘 Support

**Container won't start?**
```bash
docker-compose logs
```

**Need to reset?**
```bash
docker-compose down -v  # Removes volumes too!
rm -rf data/*
docker-compose up -d
```

**Still having issues?**
- Check logs in `data/tracker.log`
- Verify config.yaml is valid
- Test Telegram credentials
- Check Docker is running: `docker ps`

---

**Ready to deploy!** 🚀

Your BTC tracker will now run 24/7 in Docker, sending you alerts for market conditions and any errors that occur!

