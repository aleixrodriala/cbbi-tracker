# BTC Sentiment Tracker

Track Bitcoin on-chain metrics and get Telegram alerts when thresholds are reached.

## 🎯 Top Signal Index (TSI)

Custom composite index (0-100) that combines multiple on-chain metrics to predict market tops/bottoms:

- **80-100**: 🔴🔴 **EXTREME DANGER** - Likely near market top
- **60-80**: 🔴 **HIGH RISK** - Overbought conditions  
- **40-60**: 🟡 **NEUTRAL** - Normal market
- **20-40**: 🟢 **ACCUMULATION** - Buying zone
- **0-20**: 🟢🟢 **EXTREME FEAR** - Likely near bottom

### Index Composition

**Primary Metrics (70%):**
- MVRV: 25% (market valuation)
- Puell: 20% (miner profitability)
- RUPL: 25% (unrealized profit/loss)

**Secondary Metrics (30%):**
- Reserve Risk: 15% (holder confidence)
- RHODL: 10% (HODLer strength)
- Confidence: 5% (overall sentiment)

## Setup

### 🐳 Option 1: Docker (Recommended)

**Easiest way to run 24/7 with automatic restarts and error notifications:**

```bash
# 1. Configure Telegram
cp config.example.yaml config.yaml
# Edit config.yaml with your bot token and chat ID

# 2. Create data directory
mkdir -p data

# 3. Start container
docker-compose up -d

# 4. Check logs
docker-compose logs -f
```

See [DOCKER_GUIDE.md](DOCKER_GUIDE.md) for full documentation.

### 🐍 Option 2: Python (Local)

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure Telegram bot
cp config.example.yaml config.yaml
# Edit config.yaml with your credentials
# Get token from @BotFather, chat ID from @userinfobot

# 3. Run
python main.py --once      # Test
python main.py             # Run continuously
```

## Configuration

Edit `config.yaml` to customize alerts:

```yaml
telegram:
  bot_token: "YOUR_TOKEN"
  chat_id: "YOUR_CHAT_ID"

# Top Signal Index Alerts
thresholds:
  TopSignalIndex:
    high: 75     # Alert when crossing above 75 (danger zone)
    low: 25      # Alert when crossing below 25 (buy zone)
    enabled: true

# Extreme Metric Alerts (Market Top Signals)
extreme_alerts:
  mvrv_extreme:
    threshold: 0.90    # Alert when MVRV > 90%
    enabled: true
  
  puell_extreme:
    threshold: 0.95    # Alert when Puell > 95%
    enabled: true
  
  rupl_extreme:
    threshold: 0.90    # Alert when RUPL > 90% (NUPL equivalent)
    enabled: true

# Price Change Alerts
price_alerts:
  ath_enabled: true              # Alert on new ATH
  change_1h_threshold: 5         # Alert on 5%+ change in 1h
  change_24h_threshold: 10       # Alert on 10%+ change in 24h
  change_7d_threshold: 20        # Alert on 20%+ change in 7d

monitoring:
  check_interval: 3600    # Check every hour
  cooldown_period: 7200   # Wait 2 hours between alerts
```

## 🔔 Smart Alert System

**Intelligent alerting that only notifies you when conditions change:**

### Alert Types

1. **Top Signal Index Alerts**
   - TSI crosses above 75 (Danger Zone)
   - TSI crosses below 25 (Accumulation Zone)

2. **Extreme Metric Alerts** (Market Top Signals)
   - MVRV > 90% (Extreme overvaluation)
   - Puell > 95% (Extreme miner profitability)
   - RUPL > 90% (Extreme unrealized profits - NUPL equivalent)

3. **Price Alerts**
   - 🎉 New All-Time High
   - 📈 5%+ price surge in 1 hour
   - 📉 5%+ price dump in 1 hour
   - 📊 10%+ change in 24 hours
   - 📊 20%+ change in 7 days

### How Smart Alerting Works

- **Only alerts when crossing thresholds** - No repeated spam
- **State tracking** - Remembers which conditions are active
- **ATH detection** - Automatic all-time high tracking
- **Price history** - Tracks price changes over time

Example: If TSI is at 82 (above threshold), you get ONE alert. It won't spam you every hour while it stays above 82. You'll only get alerted again if it drops below 75 and then rises above it again.

## Current Market Status

Example output (live data):
```
🎯 TOP SIGNAL INDEX: 82.8/100 🔴🔴
   Zone: EXTREME DANGER
   Likely near market top - Consider taking profits

Individual Metrics:
  MVRV: 0.8090
  Puell: 0.8969
  RUPL: 0.8601
  BTC Price: $121,541.10 (ATH!)
```

## Individual Metrics

- **MVRV**: Market valuation (low <0.4 = buy, high >0.8 = sell)
- **Puell**: Miner revenue (low <0.5 = accumulation, high >0.8 = distribution)  
- **RUPL**: Network profit/loss (low <0.6 = bottom, high >0.85 = top)
- **Reserve Risk**: Long-term holder confidence
- **RHODL**: HODLer strength indicator
- **Confidence**: Overall market confidence

## Strategy Guide

**When TSI > 75 (EXTREME DANGER):**
- Consider taking profits
- Reduce position size
- Set tighter stop losses
- Avoid new longs

**When TSI < 25 (ACCUMULATION):**
- Dollar-cost average
- Build positions
- Long-term accumulation zone
- Market fear presents opportunity

## 🚨 Error Notifications

The tracker automatically sends Telegram alerts when things go wrong:

**You'll be notified if:**
- ⚠️ API is down or unreachable
- ⚠️ API timeout or connection errors
- ⚠️ Critical metrics (MVRV, Puell, RUPL) are unavailable
- ⚠️ Invalid data from API

**Example Error Alert:**
```
⚠️ TRACKER ERROR ⚠️

Type: API Connection Error
Error: Cannot connect to API: https://...

The tracker encountered an issue and will retry.
⏰ 2025-10-08 15:30:45 UTC
```

The tracker will continue running and retry on the next cycle.

## 📚 Documentation

- **[DOCKER_GUIDE.md](DOCKER_GUIDE.md)** - Complete Docker deployment guide
- **[ALERTS_GUIDE.md](ALERTS_GUIDE.md)** - Alert system documentation
- **[TSI_METHODOLOGY.md](TSI_METHODOLOGY.md)** - Research and methodology

## Disclaimer

For informational purposes only. Not financial advice. Do your own research.
