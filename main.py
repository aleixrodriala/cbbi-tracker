#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BTC Sentiment and Analytics Tracker
Monitors Bitcoin on-chain metrics and sends Telegram alerts
"""

import requests
import yaml
import logging
import time
import json
import sys
import os
import io
from datetime import datetime
from typing import Dict, Optional, List, Tuple
from pathlib import Path

# Fix Windows console encoding issues
if sys.platform == 'win32':
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')
    except:
        pass  # If already wrapped or not available


class CBBITracker:
    """Main tracker class for monitoring BTC metrics"""
    
    def __init__(self, config_path: str = "config.yaml"):
        """Initialize tracker with configuration"""
        self.config = self._load_config(config_path)
        self._apply_env_overrides()
        self._setup_logging()
        self.last_alerts: Dict[str, float] = {}  # Track when last alert was sent
        self.alert_states: Dict[str, bool] = {}  # Track alert state (triggered or not)
        self.price_history: List[Dict] = []  # Track price history for % change
        self.ath_price: float = 0  # Track all-time high
        
        # Use /app/data for Docker, current dir otherwise
        data_dir = Path(os.environ.get('DATA_DIR', '.'))
        self.state_file = data_dir / "tracker_state.json"
        self._load_state()
        
    def _load_config(self, config_path: str) -> dict:
        """Load configuration from YAML file"""
        try:
            with open(config_path, 'r') as f:
                return yaml.safe_load(f)
        except FileNotFoundError:
            logging.error(f"Configuration file {config_path} not found!")
            raise
        except yaml.YAMLError as e:
            logging.error(f"Error parsing configuration file: {e}")
            raise
    
    def _apply_env_overrides(self):
        """Apply environment variable overrides to config"""
        # Telegram credentials from environment
        if os.environ.get('TELEGRAM_BOT_TOKEN'):
            self.config['telegram']['bot_token'] = os.environ['TELEGRAM_BOT_TOKEN']
        
        if os.environ.get('TELEGRAM_CHAT_ID'):
            self.config['telegram']['chat_id'] = os.environ['TELEGRAM_CHAT_ID']
        
        # Monitoring settings from environment
        if os.environ.get('CHECK_INTERVAL'):
            self.config['monitoring']['check_interval'] = int(os.environ['CHECK_INTERVAL'])
        
        if os.environ.get('COOLDOWN_PERIOD'):
            self.config['monitoring']['cooldown_period'] = int(os.environ['COOLDOWN_PERIOD'])
    
    def _setup_logging(self):
        """Configure logging"""
        log_level = getattr(logging, self.config['logging']['level'].upper())
        log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        
        # Use /app/data for Docker, current dir otherwise
        data_dir = Path(os.environ.get('DATA_DIR', '.'))
        log_file = data_dir / self.config['logging']['file']
        
        # File handler with UTF-8 encoding
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setFormatter(logging.Formatter(log_format))
        
        # Console handler with UTF-8 encoding
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(logging.Formatter(log_format))
        
        logging.basicConfig(
            level=log_level,
            format=log_format,
            handlers=[file_handler, console_handler]
        )
        self.logger = logging.getLogger(__name__)
    
    def _load_state(self):
        """Load previous state from file"""
        if self.state_file.exists():
            try:
                with open(self.state_file, 'r') as f:
                    state = json.load(f)
                    self.last_alerts = state.get('last_alerts', {})
                    self.alert_states = state.get('alert_states', {})
                    self.price_history = state.get('price_history', [])
                    self.ath_price = state.get('ath_price', 0)
                self.logger.info("Loaded previous state")
            except Exception as e:
                self.logger.warning(f"Could not load state: {e}")
    
    def _save_state(self):
        """Save current state to file"""
        try:
            state = {
                'last_alerts': self.last_alerts,
                'alert_states': self.alert_states,
                'price_history': self.price_history[-100:],  # Keep last 100 prices
                'ath_price': self.ath_price,
                'last_updated': datetime.now().isoformat()
            }
            with open(self.state_file, 'w') as f:
                json.dump(state, f, indent=2)
        except Exception as e:
            self.logger.error(f"Could not save state: {e}")
    
    def fetch_metrics(self) -> Optional[Dict]:
        """Fetch latest metrics from API"""
        try:
            url = self.config['api']['url']
            timeout = self.config['api']['timeout']
            
            # API requires User-Agent header
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            
            self.logger.debug(f"Fetching data from {url}")
            response = requests.get(url, headers=headers, timeout=timeout)
            response.raise_for_status()
            
            data = response.json()
            self.logger.info("Successfully fetched metrics data")
            return data
            
        except requests.Timeout as e:
            error_msg = f"API timeout after {timeout}s: {url}"
            self.logger.error(error_msg)
            self.send_error_alert("API Timeout", error_msg)
            return None
        except requests.ConnectionError as e:
            error_msg = f"Cannot connect to API: {url}"
            self.logger.error(error_msg)
            self.send_error_alert("API Connection Error", error_msg)
            return None
        except requests.HTTPError as e:
            error_msg = f"API HTTP error {response.status_code}: {url}"
            self.logger.error(error_msg)
            self.send_error_alert("API HTTP Error", error_msg)
            return None
        except requests.RequestException as e:
            error_msg = f"API request failed: {str(e)}"
            self.logger.error(error_msg)
            self.send_error_alert("API Request Error", error_msg)
            return None
        except json.JSONDecodeError as e:
            error_msg = f"Invalid JSON from API: {str(e)}"
            self.logger.error(error_msg)
            self.send_error_alert("API Data Error", error_msg)
            return None
    
    def get_latest_value(self, metric_data: Dict[str, float]) -> Optional[float]:
        """Extract the most recent value from a metric's time series"""
        if not metric_data:
            return None
        
        # Get the latest timestamp (max key)
        latest_timestamp = max(metric_data.keys())
        value = metric_data[latest_timestamp]
        
        # Handle null values
        return value if value is not None else None
    
    def calculate_top_signal_index(self, data: Dict) -> Optional[float]:
        """
        Calculate custom Top Signal Index (0-100)
        
        Combines multiple on-chain metrics to predict market tops:
        - 80-100: EXTREME DANGER - Likely near top
        - 60-80:  HIGH RISK - Overbought conditions
        - 40-60:  NEUTRAL - Normal market
        - 20-40:  ACCUMULATION - Potential buying zone
        - 0-20:   EXTREME FEAR - Likely near bottom
        
        Weights based on historical correlation with market tops:
        - MVRV: 25% (valuation)
        - Puell: 20% (miner profitability)
        - RUPL: 25% (unrealized profit/loss)
        - Reserve Risk: 15% (long-term holder confidence)
        - RHODL: 10% (HODLer strength)
        - Confidence: 5% (overall market confidence)
        """
        try:
            # Primary metrics (70% weight)
            mvrv = self.get_latest_value(data.get('MVRV', {}))
            puell = self.get_latest_value(data.get('Puell', {}))
            rupl = self.get_latest_value(data.get('RUPL', {}))
            
            # Secondary metrics (30% weight)
            reserve_risk = self.get_latest_value(data.get('ReserveRisk', {}))
            rhodl = self.get_latest_value(data.get('RHODL', {}))
            confidence = self.get_latest_value(data.get('Confidence', {}))
            
            # Check if we have the minimum required metrics
            if mvrv is None or puell is None or rupl is None:
                error_msg = "Missing critical metrics for TSI calculation (MVRV, Puell, or RUPL)"
                self.logger.warning(error_msg)
                self.send_error_alert("Metric Missing", error_msg)
                return None
            
            # CBBI metrics are already normalized 0-1, convert to 0-100 scale
            score = 0.0
            
            # Primary indicators (70%)
            score += mvrv * 100 * 0.25      # MVRV: 25%
            score += puell * 100 * 0.20     # Puell: 20%
            score += rupl * 100 * 0.25      # RUPL: 25%
            
            # Secondary indicators (30%)
            if reserve_risk is not None:
                score += reserve_risk * 100 * 0.15  # Reserve Risk: 15%
            else:
                # Redistribute weight to primary metrics if not available
                score += mvrv * 100 * 0.075
                score += puell * 100 * 0.075
            
            if rhodl is not None:
                score += rhodl * 100 * 0.10  # RHODL: 10%
            else:
                score += rupl * 100 * 0.10
            
            if confidence is not None:
                score += confidence * 100 * 0.05  # Confidence: 5%
            else:
                score += mvrv * 100 * 0.05
            
            # Ensure score is within bounds
            score = max(0, min(100, score))
            
            return round(score, 2)
            
        except Exception as e:
            self.logger.error(f"Error calculating Top Signal Index: {e}")
            return None
    
    def get_tsi_interpretation(self, tsi: float) -> tuple:
        """
        Get interpretation of Top Signal Index value
        Returns (zone_name, emoji, description)
        """
        if tsi >= 80:
            return ("EXTREME DANGER", "🔴🔴", "Likely near market top - Consider taking profits")
        elif tsi >= 60:
            return ("HIGH RISK", "🔴", "Overbought conditions - Be cautious")
        elif tsi >= 40:
            return ("NEUTRAL", "🟡", "Normal market conditions")
        elif tsi >= 20:
            return ("ACCUMULATION", "🟢", "Potential buying zone")
        else:
            return ("EXTREME FEAR", "🟢🟢", "Likely near bottom - Strong buy zone")
    
    def update_price_history(self, current_price: float):
        """Update price history for change detection"""
        now = time.time()
        self.price_history.append({
            'price': current_price,
            'timestamp': now
        })
        
        # Update ATH
        if current_price > self.ath_price:
            self.ath_price = current_price
            self.logger.info(f"New ATH detected: ${current_price:,.2f}")
        
        # Keep only last 7 days of history
        cutoff = now - (7 * 24 * 3600)
        self.price_history = [p for p in self.price_history if p['timestamp'] > cutoff]
    
    def get_price_change(self, current_price: float, hours: int) -> Optional[float]:
        """Calculate percentage price change over specified hours"""
        if not self.price_history:
            return None
        
        cutoff_time = time.time() - (hours * 3600)
        
        # Find closest price to the cutoff time
        old_prices = [p for p in self.price_history if p['timestamp'] <= cutoff_time]
        if not old_prices:
            return None
        
        old_price = old_prices[-1]['price']
        change_pct = ((current_price - old_price) / old_price) * 100
        return round(change_pct, 2)
    
    def check_price_alerts(self, current_price: float) -> List[Tuple[str, str, float, float]]:
        """Check for price-based alerts (ATH, significant changes)"""
        alerts = []
        
        # Check ATH
        if current_price >= self.ath_price * 0.999:  # Within 0.1% of ATH
            if current_price > self.ath_price:
                alerts.append(("PriceATH", "NEW_ATH", current_price, self.ath_price))
        
        # Check 1-hour change
        change_1h = self.get_price_change(current_price, 1)
        if change_1h is not None:
            if abs(change_1h) >= 5:  # 5% change in 1 hour
                alert_type = "SURGE" if change_1h > 0 else "DUMP"
                alerts.append(("Price1h", alert_type, change_1h, 5))
        
        # Check 24-hour change
        change_24h = self.get_price_change(current_price, 24)
        if change_24h is not None:
            if abs(change_24h) >= 10:  # 10% change in 24 hours
                alert_type = "SURGE" if change_24h > 0 else "DUMP"
                alerts.append(("Price24h", alert_type, change_24h, 10))
        
        # Check 7-day change
        change_7d = self.get_price_change(current_price, 168)  # 7 days
        if change_7d is not None:
            if abs(change_7d) >= 20:  # 20% change in 7 days
                alert_type = "SURGE" if change_7d > 0 else "DUMP"
                alerts.append(("Price7d", alert_type, change_7d, 20))
        
        return alerts
    
    def should_send_smart_alert(self, alert_key: str, condition_met: bool) -> bool:
        """
        Smart alert logic: only send when state changes
        Returns True if alert should be sent
        """
        previous_state = self.alert_states.get(alert_key, False)
        self.alert_states[alert_key] = condition_met
        
        # Only alert when crossing threshold (False -> True)
        if condition_met and not previous_state:
            return True
        
        return False
    
    def check_thresholds(self, data: Dict) -> List[Tuple[str, str, float, float]]:
        """
        Check all metrics against configured thresholds
        Uses smart alerting - only fires when crossing thresholds
        
        Returns:
            List of tuples: (metric_name, alert_type, current_value, threshold)
        """
        alerts = []
        thresholds_config = self.config.get('thresholds', {})
        
        # Check Top Signal Index
        if thresholds_config.get('TopSignalIndex', {}).get('enabled', False):
            tsi = self.calculate_top_signal_index(data)
            if tsi is not None:
                config = thresholds_config['TopSignalIndex']
                self.logger.debug(f"TopSignalIndex: {tsi:.2f}")
                
                # Smart alert for high TSI
                if 'high' in config:
                    condition_met = tsi >= config['high']
                    if self.should_send_smart_alert('TSI_HIGH', condition_met) and condition_met:
                        alerts.append(('TopSignalIndex', 'HIGH', tsi, config['high']))
                
                # Smart alert for low TSI
                if 'low' in config:
                    condition_met = tsi <= config['low']
                    if self.should_send_smart_alert('TSI_LOW', condition_met) and condition_met:
                        alerts.append(('TopSignalIndex', 'LOW', tsi, config['low']))
        
        # Check extreme metrics with smart alerting
        extreme_config = self.config.get('extreme_alerts', {})
        
        # MVRV > 0.90
        if extreme_config.get('mvrv_extreme', {}).get('enabled', False):
            mvrv = self.get_latest_value(data.get('MVRV', {}))
            if mvrv is not None:
                threshold = extreme_config['mvrv_extreme']['threshold']
                condition_met = mvrv >= threshold
                if self.should_send_smart_alert('MVRV_EXTREME', condition_met) and condition_met:
                    alerts.append(('MVRV', 'EXTREME', mvrv, threshold))
        
        # Puell > 0.95
        if extreme_config.get('puell_extreme', {}).get('enabled', False):
            puell = self.get_latest_value(data.get('Puell', {}))
            if puell is not None:
                threshold = extreme_config['puell_extreme']['threshold']
                condition_met = puell >= threshold
                if self.should_send_smart_alert('PUELL_EXTREME', condition_met) and condition_met:
                    alerts.append(('Puell', 'EXTREME', puell, threshold))
        
        # RUPL > 0.90 (using RUPL as NUPL equivalent)
        if extreme_config.get('rupl_extreme', {}).get('enabled', False):
            rupl = self.get_latest_value(data.get('RUPL', {}))
            if rupl is not None:
                threshold = extreme_config['rupl_extreme']['threshold']
                condition_met = rupl >= threshold
                if self.should_send_smart_alert('RUPL_EXTREME', condition_met) and condition_met:
                    alerts.append(('RUPL', 'EXTREME', rupl, threshold))
        
        # Check price alerts
        if 'Price' in data:
            current_price = self.get_latest_value(data['Price'])
            if current_price is not None:
                # Update price history
                self.update_price_history(current_price)
                
                # Check for price-based alerts
                price_alerts = self.check_price_alerts(current_price)
                for alert in price_alerts:
                    metric_name, alert_type, value, threshold = alert
                    alert_key = f"{metric_name}_{alert_type}"
                    
                    # All price alerts use smart alerting
                    if self.should_send_smart_alert(alert_key, True):
                        alerts.append(alert)
        
        # Check regular configured thresholds
        for metric_name, config in thresholds_config.items():
            if metric_name == 'TopSignalIndex' or not config.get('enabled', False):
                continue
            
            if metric_name not in data:
                continue
            
            metric_data = data[metric_name]
            current_value = self.get_latest_value(metric_data)
            
            if current_value is None:
                continue
            
            self.logger.debug(f"{metric_name}: {current_value:.4f}")
            
            # Smart alert for high threshold
            if 'high' in config:
                condition_met = current_value >= config['high']
                alert_key = f"{metric_name}_HIGH"
                if self.should_send_smart_alert(alert_key, condition_met) and condition_met:
                    alerts.append((metric_name, 'HIGH', current_value, config['high']))
            
            # Smart alert for low threshold
            if 'low' in config:
                condition_met = current_value <= config['low']
                alert_key = f"{metric_name}_LOW"
                if self.should_send_smart_alert(alert_key, condition_met) and condition_met:
                    alerts.append((metric_name, 'LOW', current_value, config['low']))
        
        return alerts
    
    def should_send_alert(self, metric_name: str, alert_type: str) -> bool:
        """Check if alert should be sent based on cooldown period"""
        alert_key = f"{metric_name}_{alert_type}"
        cooldown = self.config['monitoring']['cooldown_period']
        
        if alert_key not in self.last_alerts:
            return True
        
        time_since_last = time.time() - self.last_alerts[alert_key]
        return time_since_last >= cooldown
    
    def send_telegram_message(self, message: str, parse_mode: str = 'HTML') -> bool:
        """Send a raw message to Telegram"""
        try:
            bot_token = self.config['telegram']['bot_token']
            chat_id = self.config['telegram']['chat_id']
            
            # Check for placeholder values
            if bot_token == "YOUR_BOT_TOKEN_HERE" or chat_id == "YOUR_CHAT_ID_HERE":
                self.logger.warning("Telegram credentials not configured")
                return False
            
            url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
            payload = {
                'chat_id': chat_id,
                'text': message,
                'parse_mode': parse_mode
            }
            
            response = requests.post(url, json=payload, timeout=10)
            response.raise_for_status()
            return True
            
        except Exception as e:
            self.logger.error(f"Error sending Telegram message: {e}")
            return False
    
    def send_error_alert(self, error_type: str, error_message: str):
        """Send error notification to Telegram"""
        message = (
            f"⚠️ <b>TRACKER ERROR</b> ⚠️\n\n"
            f"<b>Type:</b> {error_type}\n"
            f"<b>Error:</b> {error_message}\n\n"
            f"The tracker encountered an issue and will retry.\n"
            f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}"
        )
        self.send_telegram_message(message)
    
    def send_telegram_alert(self, metric_name: str, alert_type: str, 
                          current_value: float, threshold: float) -> bool:
        """Send alert via Telegram"""
        try:
            bot_token = self.config['telegram']['bot_token']
            chat_id = self.config['telegram']['chat_id']
            
            # Check for placeholder values
            if bot_token == "YOUR_BOT_TOKEN_HERE" or chat_id == "YOUR_CHAT_ID_HERE":
                self.logger.warning("Telegram credentials not configured - skipping alert")
                return False
            
            # Create alert message
            emoji = "🔴" if alert_type == "HIGH" else "🟢"
            direction = "above" if alert_type == "HIGH" else "below"
            
            # Special formatting for different alert types
            if metric_name == "TopSignalIndex":
                zone, zone_emoji, description = self.get_tsi_interpretation(current_value)
                message = (
                    f"{zone_emoji} <b>TOP SIGNAL INDEX ALERT</b> {zone_emoji}\n\n"
                    f"<b>Index Score: {current_value:.1f}/100</b>\n"
                    f"Zone: <b>{zone}</b>\n"
                    f"Threshold ({alert_type}): {threshold:.0f}\n\n"
                    f"📊 {description}\n\n"
                    f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}"
                )
            
            elif metric_name == "PriceATH":
                message = (
                    f"🎉 <b>NEW ALL-TIME HIGH!</b> 🎉\n\n"
                    f"Bitcoin: <b>${current_value:,.2f}</b>\n"
                    f"Previous ATH: ${threshold:,.2f}\n\n"
                    f"🚀 BTC has reached a new all-time high!\n"
                    f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}"
                )
            
            elif metric_name in ["Price1h", "Price24h", "Price7d"]:
                timeframe = metric_name.replace("Price", "")
                emoji_alert = "📈" if alert_type == "SURGE" else "📉"
                action = "surged" if alert_type == "SURGE" else "dumped"
                message = (
                    f"{emoji_alert} <b>PRICE {alert_type}!</b> {emoji_alert}\n\n"
                    f"Bitcoin {action} <b>{abs(current_value):.1f}%</b> in {timeframe}\n\n"
                    f"Threshold: {threshold}%\n"
                    f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}"
                )
            
            elif alert_type == "EXTREME":
                message = (
                    f"🚨 <b>EXTREME ALERT: {metric_name}</b> 🚨\n\n"
                    f"<b>{metric_name} has reached extreme levels!</b>\n\n"
                    f"Current: <code>{current_value:.4f}</code> ({current_value*100:.1f}%)\n"
                    f"Extreme Threshold: <code>{threshold:.4f}</code>\n\n"
                    f"⚠️ This indicates potential market extreme conditions\n"
                    f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}"
                )
            
            else:
                message = (
                    f"{emoji} <b>BTC Alert: {metric_name}</b>\n\n"
                    f"Current Value: <code>{current_value:.4f}</code>\n"
                    f"Threshold ({alert_type}): <code>{threshold:.4f}</code>\n\n"
                    f"📊 {metric_name} is {direction} {threshold:.4f}\n"
                    f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}"
                )
            
            # Send message
            url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
            payload = {
                'chat_id': chat_id,
                'text': message,
                'parse_mode': 'HTML'
            }
            
            response = requests.post(url, json=payload, timeout=10)
            response.raise_for_status()
            
            self.logger.info(f"Alert sent: {metric_name} {alert_type}")
            return True
            
        except requests.RequestException as e:
            self.logger.error(f"Error sending Telegram alert: {e}")
            return False
    
    def process_alerts(self, alerts: List[Tuple[str, str, float, float]]):
        """Process and send alerts"""
        for metric_name, alert_type, current_value, threshold in alerts:
            if self.should_send_alert(metric_name, alert_type):
                if self.send_telegram_alert(metric_name, alert_type, current_value, threshold):
                    # Update last alert time
                    alert_key = f"{metric_name}_{alert_type}"
                    self.last_alerts[alert_key] = time.time()
                    self._save_state()
            else:
                self.logger.debug(
                    f"Skipping {metric_name} {alert_type} alert (cooldown period)"
                )
    
    def get_metrics_summary(self, data: Dict) -> str:
        """Generate a summary of current metrics"""
        summary_lines = ["📈 Current BTC Metrics:"]
        
        # Calculate Top Signal Index
        tsi = self.calculate_top_signal_index(data)
        if tsi is not None:
            zone, emoji, description = self.get_tsi_interpretation(tsi)
            summary_lines.append("")
            summary_lines.append(f"🎯 TOP SIGNAL INDEX: {tsi:.1f}/100 {emoji}")
            summary_lines.append(f"   Zone: {zone}")
            summary_lines.append(f"   {description}")
            summary_lines.append("")
        
        # Individual metrics
        summary_lines.append("Individual Metrics:")
        metrics = ['MVRV', 'Puell', 'RUPL', 'Confidence', 'ReserveRisk', 'RHODL']
        
        for metric in metrics:
            if metric in data:
                value = self.get_latest_value(data[metric])
                if value is not None:
                    summary_lines.append(f"  {metric}: {value:.4f}")
        
        # Add price if available
        if 'Price' in data:
            price = self.get_latest_value(data['Price'])
            if price is not None:
                summary_lines.append(f"\n  BTC Price: ${price:,.2f}")
        
        return '\n'.join(summary_lines)
    
    def run_once(self):
        """Run a single check cycle"""
        self.logger.info("Starting metrics check...")
        
        # Fetch data
        data = self.fetch_metrics()
        if not data:
            self.logger.error("Failed to fetch metrics")
            return
        
        # Log summary
        summary = self.get_metrics_summary(data)
        self.logger.info(f"\n{summary}")
        
        # Check thresholds
        alerts = self.check_thresholds(data)
        
        if alerts:
            self.logger.info(f"Found {len(alerts)} alert(s)")
            self.process_alerts(alerts)
        else:
            self.logger.info("No alerts triggered")
    
    def run_continuous(self):
        """Run tracker continuously"""
        interval = self.config['monitoring']['check_interval']
        self.logger.info(f"Starting continuous monitoring (interval: {interval}s)")
        
        while True:
            try:
                self.run_once()
            except KeyboardInterrupt:
                self.logger.info("Shutting down tracker...")
                break
            except Exception as e:
                self.logger.error(f"Unexpected error: {e}", exc_info=True)
            
            self.logger.info(f"Waiting {interval} seconds until next check...")
            time.sleep(interval)


def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(
        description='BTC Sentiment and Analytics Tracker'
    )
    parser.add_argument(
        '--config', 
        default='config.yaml',
        help='Path to configuration file (default: config.yaml)'
    )
    parser.add_argument(
        '--once',
        action='store_true',
        help='Run once and exit (instead of continuous monitoring)'
    )
    
    args = parser.parse_args()
    
    try:
        tracker = CBBITracker(config_path=args.config)
        
        if args.once:
            tracker.run_once()
        else:
            tracker.run_continuous()
            
    except KeyboardInterrupt:
        print("\nTracker stopped by user")
    except Exception as e:
        logging.error(f"Fatal error: {e}", exc_info=True)
        return 1
    
    return 0


if __name__ == '__main__':
    exit(main())

