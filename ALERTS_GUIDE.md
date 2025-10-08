# Alert System Guide

## 🎯 Smart Alert Overview

The tracker uses **intelligent state-based alerting** to notify you only when conditions **change**, preventing spam while keeping you informed of important market events.

## 🔔 Alert Types

### 1. Top Signal Index (TSI) Alerts

**When:** TSI crosses critical thresholds

**Triggers:**
- ⬆️ TSI crosses **above 75** → Entering DANGER zone
- ⬇️ TSI crosses **below 25** → Entering ACCUMULATION zone

**Example Alert:**
```
🔴🔴 TOP SIGNAL INDEX ALERT 🔴🔴

Index Score: 82.8/100
Zone: EXTREME DANGER
Threshold (HIGH): 75

📊 Likely near market top - Consider taking profits

⏰ 2025-10-08 15:03:57 UTC
```

**Smart Behavior:**
- Alert sent when TSI first crosses 75
- No repeated alerts while TSI stays above 75
- New alert only when TSI drops below 75, then crosses above again

---

### 2. Extreme Metric Alerts

**When:** Individual metrics reach extreme levels indicating potential market top

**Triggers:**
- 🚨 **MVRV > 0.90** (90%) - Extreme overvaluation
- 🚨 **Puell > 0.95** (95%) - Extreme miner profitability  
- 🚨 **RUPL > 0.90** (90%) - Extreme unrealized profits

**Example Alert:**
```
🚨 EXTREME ALERT: Puell 🚨

Puell has reached extreme levels!

Current: 0.9600 (96.0%)
Extreme Threshold: 0.9500

⚠️ This indicates potential market extreme conditions
⏰ 2025-10-08 15:03:57 UTC
```

**Smart Behavior:**
- Alert sent when metric first crosses threshold
- No spam while metric stays above threshold
- New alert only when metric drops below, then crosses above again

**Current Status (Oct 8, 2025):**
- MVRV: 0.8090 (NOT triggered - below 0.90)
- Puell: 0.8969 (NOT triggered - below 0.95)
- RUPL: 0.8601 (NOT triggered - below 0.90)

---

### 3. Price Alerts

#### A. All-Time High (ATH)

**When:** Bitcoin reaches a new all-time high

**Example Alert:**
```
🎉 NEW ALL-TIME HIGH! 🎉

Bitcoin: $121,541.10
Previous ATH: $121,400.00

🚀 BTC has reached a new all-time high!
⏰ 2025-10-08 15:03:57 UTC
```

**Smart Behavior:**
- Alert sent ONCE when new ATH is reached
- Won't spam if price stays at ATH
- New alert only when a higher ATH is reached

**Current ATH:** $121,541.10 ✅

#### B. 1-Hour Price Changes

**When:** Price surges or dumps 5%+ in 1 hour

**Example Alert:**
```
📈 PRICE SURGE! 📈

Bitcoin surged 8.2% in 1h

Threshold: 5%
⏰ 2025-10-08 15:03:57 UTC
```

**Smart Behavior:**
- Alert sent when price first exceeds ±5% change
- Won't spam during sustained movements
- Requires price to stabilize then move again for new alert

#### C. 24-Hour Price Changes

**When:** Price moves 10%+ in 24 hours

**Threshold:** ±10%

#### D. 7-Day Price Changes

**When:** Price moves 20%+ in 7 days

**Threshold:** ±20%

---

## ⚙️ Configuration

### Adjust Alert Sensitivity

Edit `config.yaml`:

```yaml
# Top Signal Index thresholds
thresholds:
  TopSignalIndex:
    high: 75     # Lower = more sensitive (e.g., 70 for earlier warnings)
    low: 25      # Higher = more sensitive (e.g., 30 for earlier signals)
    enabled: true

# Extreme metric thresholds
extreme_alerts:
  mvrv_extreme:
    threshold: 0.90    # Lower = more sensitive (e.g., 0.85)
    enabled: true
  
  puell_extreme:
    threshold: 0.95    # Lower = more sensitive (e.g., 0.90)
    enabled: true
  
  rupl_extreme:
    threshold: 0.90    # Lower = more sensitive (e.g., 0.85)
    enabled: true

# Price change thresholds
price_alerts:
  ath_enabled: true
  change_1h_threshold: 5     # Lower = more alerts (e.g., 3 for 3%)
  change_24h_threshold: 10   # Lower = more alerts (e.g., 7 for 7%)
  change_7d_threshold: 20    # Lower = more alerts (e.g., 15 for 15%)
```

### Disable Specific Alerts

```yaml
extreme_alerts:
  mvrv_extreme:
    enabled: false    # Disable MVRV extreme alerts
  
  puell_extreme:
    enabled: true     # Keep Puell alerts
```

---

## 📊 Alert State Tracking

The tracker maintains state in `tracker_state.json`:

```json
{
  "alert_states": {
    "TSI_HIGH": true,           // TSI currently above threshold
    "TSI_LOW": false,           // TSI currently below threshold
    "MVRV_EXTREME": false,      // MVRV not at extreme
    "PUELL_EXTREME": false,     // Puell not at extreme
    "RUPL_EXTREME": false       // RUPL not at extreme
  },
  "price_history": [...],       // Price tracking for % changes
  "ath_price": 121541.105      // Current all-time high
}
```

**How it works:**
1. Tracker checks current values
2. Compares against thresholds
3. Updates alert states (true/false)
4. Sends alert **only if state changed from false → true**
5. Saves new state

This ensures you **only get notified when something NEW happens**.

---

## 🎓 Alert Examples & Scenarios

### Scenario 1: Market Approaching Top

**Sequence:**
1. TSI crosses 75 → Alert sent ✅
2. TSI stays at 82 for days → No spam ❌
3. MVRV crosses 0.90 → New alert sent ✅
4. Puell crosses 0.95 → Another alert sent ✅
5. Price surges 6% in 1h → Price surge alert ✅

**Result:** 4 informative alerts, no spam

### Scenario 2: False Alarm / Pullback

**Sequence:**
1. TSI crosses 75 → Alert sent ✅
2. Market pulls back, TSI drops to 70 → No alert (below threshold)
3. TSI rises to 76 again → New alert sent ✅

**Result:** You're informed of both the initial signal and the re-test

### Scenario 3: Gradual Build-Up

**Sequence:**
1. MVRV at 0.85 → No alert (below 0.90)
2. MVRV rises to 0.88 → Still no alert
3. MVRV crosses 0.90 → Alert sent ✅
4. MVRV rises to 0.92 → No spam
5. MVRV rises to 0.95 → Still no spam

**Result:** Single alert when critical threshold first crossed

---

## 💡 Best Practices

### 1. Don't Disable All Alerts
Keep at least TSI and extreme alerts enabled - they're designed to catch major market shifts.

### 2. Adjust Thresholds to Your Strategy

**Conservative (fewer alerts):**
- TSI high: 80, low: 20
- Extreme thresholds: 0.95+

**Moderate (recommended):**
- TSI high: 75, low: 25
- Extreme thresholds: 0.90-0.95

**Aggressive (more alerts):**
- TSI high: 70, low: 30
- Extreme thresholds: 0.85-0.90

### 3. Review Historical Context
Check `TSI_METHODOLOGY.md` to understand what historical readings meant for the market.

### 4. Combine with Price Action
Smart alerts tell you **what** is happening on-chain. Use technical analysis to determine **when** to act.

### 5. Don't Panic on Single Alerts
Multiple concurrent alerts (TSI + MVRV + Puell all HIGH) are more significant than a single alert.

---

## 🔍 Monitoring

### Check Current State
```bash
python main.py --once
```

### View Alert History
```bash
cat tracker.log | grep "Alert sent"
```

### Check State File
```bash
cat tracker_state.json
```

### Current Market Status
As of Oct 8, 2025:
- ✅ TSI at 82.8 - **EXTREME DANGER** (Alert active)
- ⚠️ MVRV at 0.8090 - Close to extreme (8% from threshold)
- ⚠️ Puell at 0.8969 - Very close (5% from threshold)
- ⚠️ RUPL at 0.8601 - Close to extreme (4% from threshold)
- 🎉 BTC at new ATH: $121,541

**Interpretation:** Multiple metrics approaching extreme levels. Market showing signs of significant overheating. High caution warranted.

---

## ⚠️ Important Notes

1. **Alerts are informational** - Not trading signals
2. **Do your own research** - Combine with other analysis
3. **Markets can stay extreme** - Being overbought doesn't mean immediate crash
4. **Historical context matters** - Similar readings preceded major corrections
5. **Risk management is key** - Use alerts to inform position sizing, not panic selling

---

## 🆘 Troubleshooting

### Not Receiving Alerts

**Check:**
1. Telegram credentials in `config.yaml`
2. Alert is enabled in config
3. Condition is actually being met
4. Alert wasn't already sent (check `tracker_state.json`)

**Debug:**
```bash
python main.py --once
# Check logs
cat tracker.log
```

### Too Many Alerts

**Solution:**
1. Increase thresholds (less sensitive)
2. Disable specific alert types
3. Increase cooldown period

### Want to Re-Test Alerts

**Reset state:**
```bash
del tracker_state.json
python main.py --once
```

This will re-send all currently active alerts.

---

**Remember:** Smart alerting means fewer, more meaningful notifications. Trust the system! 🎯

