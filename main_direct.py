#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BTC Sentiment and Analytics Tracker - Direct Scraping Version
Monitors Bitcoin on-chain metrics using raw data from source APIs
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
from data_scraper import MetricDataScraper

# Fix Windows console encoding issues
if sys.platform == 'win32':
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')
    except:
        pass


class DirectCBBITracker:
    """Main tracker class using direct data scraping"""
    
    # Raw value thresholds for alerts
    RAW_THRESHOLDS = {
        'MVRV': {
            'high': 3.5,      # Historical top zone
            'low': 1.0,       # Historical bottom zone
            'extreme_high': 4.5,
        },
        'Puell': {
            'high': 2.5,      # High miner profitability
            'low': 0.5,       # Miner capitulation
            'extreme_high': 3.5,
        },
        'RUPL': {
            'high': 0.75,     # High unrealized profit
            'low': 0.30,      # High unrealized loss
            'extreme_high': 0.85,
        },
        'RHODL': {
            'high': 50000,    # Needs adjustment based on actual data
            'low': 2000,
            'extreme_high': 80000,
        },
        'ReserveRisk': {
            'high': 0.02,     # High risk (selling)
            'low': 0.002,     # Low risk (hodling)
            'extreme_high': 0.03,
        },
    }
    
    def __init__(self, config_path: str = "config.yaml"):
        """Initialize tracker with configuration"""
        self.config = self._load_config(config_path)
        self._apply_env_overrides()
        self._setup_logging()
        self.scraper = MetricDataScraper()
        self.last_alerts: Dict[str, float] = {}
        self.alert_states: Dict[str, bool] = {}
        self.price_history: List[Dict] = []
        self.ath_price: float = 0
        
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
        if os.environ.get('TELEGRAM_BOT_TOKEN'):
            self.config['telegram']['bot_token'] = os.environ['TELEGRAM_BOT_TOKEN']
        if os.environ.get('TELEGRAM_CHAT_ID'):
            self.config['telegram']['chat_id'] = os.environ['TELEGRAM_CHAT_ID']
        if os.environ.get('CHECK_INTERVAL'):
            self.config['monitoring']['check_interval'] = int(os.environ['CHECK_INTERVAL'])
        if os.environ.get('COOLDOWN_PERIOD'):
            self.config['monitoring']['cooldown_period'] = int(os.environ['COOLDOWN_PERIOD'])
    
    def _setup_logging(self):
        """Configure logging"""
        log_level = getattr(logging, self.config['logging']['level'].upper())
        log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        
        data_dir = Path(os.environ.get('DATA_DIR', '.'))
        log_file = data_dir / self.config['logging']['file']
        
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setFormatter(logging.Formatter(log_format))
        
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
                'price_history': self.price_history[-100:],
                'ath_price': self.ath_price,
                'last_updated': datetime.now().isoformat()
            }
            with open(self.state_file, 'w') as f:
                json.dump(state, f, indent=2)
        except Exception as e:
            self.logger.error(f"Could not save state: {e}")
    
    def fetch_metrics(self) -> Optional[Dict[str, float]]:
        """Fetch latest metrics from direct sources"""
        try:
            self.logger.info("Fetching metrics directly from source APIs...")
            
            # Fetch all raw data
            all_data = self.scraper.fetch_all_metrics()
            
            # Extract latest values
            latest_values = {}
            for metric_name, metric_data in all_data.items():
                if metric_data:
                    latest_value = self.scraper.get_latest_value(metric_data)
                    if latest_value is not None:
                        latest_values[metric_name] = latest_value
            
            if not latest_values:
                self.logger.error("No metrics fetched successfully")
                return None
            
            self.logger.info(f"Successfully fetched {len(latest_values)} metrics")
            return latest_values
            
        except Exception as e:
            error_msg = f"Error fetching metrics: {str(e)}"
            self.logger.error(error_msg)
            self.send_error_alert("Metric Fetch Error", error_msg)
            return None
    
    def calculate_simple_index(self, metrics: Dict[str, float]) -> Optional[float]:
        """
        Calculate a simple composite index (0-100) from raw metrics
        Uses metric positions within their typical ranges
        """
        try:
            scores = []
            
            # MVRV score (0-100)
            if 'MVRV' in metrics:
                mvrv = metrics['MVRV']
                # Map 0.5->0, 2.0->50, 5.0->100
                mvrv_score = ((mvrv - 0.5) / (5.0 - 0.5)) * 100
                scores.append(max(0, min(100, mvrv_score)))
            
            # Puell score (0-100)
            if 'Puell' in metrics:
                puell = metrics['Puell']
                # Map 0.3->0, 1.5->50, 4.0->100
                puell_score = ((puell - 0.3) / (4.0 - 0.3)) * 100
                scores.append(max(0, min(100, puell_score)))
            
            # RUPL score (0-100) - already in good range
            if 'RUPL' in metrics:
                rupl = metrics['RUPL']
                rupl_score = rupl * 100
                scores.append(max(0, min(100, rupl_score)))
            
            # Reserve Risk score (0-100)
            if 'ReserveRisk' in metrics:
                rr = metrics['ReserveRisk']
                # Map 0.0001->0, 0.01->50, 0.04->100
                rr_score = ((rr - 0.0001) / (0.04 - 0.0001)) * 100
                scores.append(max(0, min(100, rr_score)))
            
            if not scores:
                return None
            
            # Average of all available scores
            index = sum(scores) / len(scores)
            return round(index, 2)
            
        except Exception as e:
            self.logger.error(f"Error calculating index: {e}")
            return None
    
    def get_index_interpretation(self, index: float) -> tuple:
        """Get interpretation of index value"""
        if index >= 80:
            return ("EXTREME DANGER", "🔴🔴", "Likely near market top - Consider taking profits")
        elif index >= 60:
            return ("HIGH RISK", "🔴", "Overbought conditions - Be cautious")
        elif index >= 40:
            return ("NEUTRAL", "🟡", "Normal market conditions")
        elif index >= 20:
            return ("ACCUMULATION", "🟢", "Potential buying zone")
        else:
            return ("EXTREME FEAR", "🟢🟢", "Likely near bottom - Strong buy zone")
    
    def update_price_history(self, current_price: float):
        """Update price history for change detection"""
        now = time.time()
        self.price_history.append({'price': current_price, 'timestamp': now})
        
        if current_price > self.ath_price:
            self.ath_price = current_price
            self.logger.info(f"New ATH detected: ${current_price:,.2f}")
        
        # Keep only last 7 days
        cutoff = now - (7 * 24 * 3600)
        self.price_history = [p for p in self.price_history if p['timestamp'] > cutoff]
    
    def get_price_change(self, current_price: float, hours: int) -> Optional[float]:
        """Calculate percentage price change over specified hours"""
        if not self.price_history:
            return None
        
        cutoff_time = time.time() - (hours * 3600)
        old_prices = [p for p in self.price_history if p['timestamp'] <= cutoff_time]
        
        if not old_prices:
            return None
        
        old_price = old_prices[-1]['price']
        change_pct = ((current_price - old_price) / old_price) * 100
        return round(change_pct, 2)
    
    def check_price_alerts(self, current_price: float) -> List[Tuple[str, str, float, float]]:
        """Check for price-based alerts"""
        alerts = []
        
        # ATH check
        if current_price >= self.ath_price * 0.999:
            if current_price > self.ath_price:
                alerts.append(("PriceATH", "NEW_ATH", current_price, self.ath_price))
        
        # 1-hour change
        change_1h = self.get_price_change(current_price, 1)
        if change_1h is not None and abs(change_1h) >= 5:
            alert_type = "SURGE" if change_1h > 0 else "DUMP"
            alerts.append(("Price1h", alert_type, change_1h, 5))
        
        # 24-hour change
        change_24h = self.get_price_change(current_price, 24)
        if change_24h is not None and abs(change_24h) >= 10:
            alert_type = "SURGE" if change_24h > 0 else "DUMP"
            alerts.append(("Price24h", alert_type, change_24h, 10))
        
        # 7-day change
        change_7d = self.get_price_change(current_price, 168)
        if change_7d is not None and abs(change_7d) >= 20:
            alert_type = "SURGE" if change_7d > 0 else "DUMP"
            alerts.append(("Price7d", alert_type, change_7d, 20))
        
        return alerts
    
    def should_send_smart_alert(self, alert_key: str, condition_met: bool) -> bool:
        """Smart alert logic: only send when state changes"""
        previous_state = self.alert_states.get(alert_key, False)
        self.alert_states[alert_key] = condition_met
        
        # Only alert when crossing threshold (False -> True)
        return condition_met and not previous_state
    
    def check_thresholds(self, metrics: Dict[str, float]) -> List[Tuple[str, str, float, float]]:
        """Check all metrics against raw value thresholds"""
        alerts = []
        
        # Check composite index
        index = self.calculate_simple_index(metrics)
        if index is not None:
            # High threshold
            if self.should_send_smart_alert('INDEX_HIGH', index >= 75) and index >= 75:
                alerts.append(('CompositeIndex', 'HIGH', index, 75))
            
            # Low threshold
            if self.should_send_smart_alert('INDEX_LOW', index <= 25) and index <= 25:
                alerts.append(('CompositeIndex', 'LOW', index, 25))
        
        # Check individual metrics against raw thresholds
        for metric_name, value in metrics.items():
            if metric_name == 'Price' or metric_name == 'TwoYearMA':
                continue
            
            if metric_name not in self.RAW_THRESHOLDS:
                continue
            
            thresholds = self.RAW_THRESHOLDS[metric_name]
            
            # High threshold
            if 'high' in thresholds:
                alert_key = f"{metric_name}_HIGH"
                condition = value >= thresholds['high']
                if self.should_send_smart_alert(alert_key, condition) and condition:
                    alerts.append((metric_name, 'HIGH', value, thresholds['high']))
            
            # Low threshold
            if 'low' in thresholds:
                alert_key = f"{metric_name}_LOW"
                condition = value <= thresholds['low']
                if self.should_send_smart_alert(alert_key, condition) and condition:
                    alerts.append((metric_name, 'LOW', value, thresholds['low']))
            
            # Extreme high
            if 'extreme_high' in thresholds:
                alert_key = f"{metric_name}_EXTREME"
                condition = value >= thresholds['extreme_high']
                if self.should_send_smart_alert(alert_key, condition) and condition:
                    alerts.append((metric_name, 'EXTREME', value, thresholds['extreme_high']))
        
        # Price alerts
        if 'Price' in metrics:
            self.update_price_history(metrics['Price'])
            price_alerts = self.check_price_alerts(metrics['Price'])
            
            for alert in price_alerts:
                metric_name, alert_type, value, threshold = alert
                alert_key = f"{metric_name}_{alert_type}"
                if self.should_send_smart_alert(alert_key, True):
                    alerts.append(alert)
        
        return alerts
    
    def send_telegram_message(self, message: str, parse_mode: str = 'HTML') -> bool:
        """Send a message to Telegram"""
        try:
            bot_token = self.config['telegram']['bot_token']
            chat_id = self.config['telegram']['chat_id']
            
            if bot_token == "YOUR_BOT_TOKEN_HERE" or chat_id == "YOUR_CHAT_ID_HERE":
                self.logger.warning("Telegram credentials not configured")
                return False
            
            url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
            payload = {'chat_id': chat_id, 'text': message, 'parse_mode': parse_mode}
            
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
            f"The tracker will retry.\n"
            f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}"
        )
        self.send_telegram_message(message)
    
    def send_telegram_alert(self, metric_name: str, alert_type: str, 
                          current_value: float, threshold: float) -> bool:
        """Send alert via Telegram"""
        try:
            bot_token = self.config['telegram']['bot_token']
            chat_id = self.config['telegram']['chat_id']
            
            if bot_token == "YOUR_BOT_TOKEN_HERE" or chat_id == "YOUR_CHAT_ID_HERE":
                self.logger.warning("Telegram credentials not configured")
                return False
            
            emoji = "🔴" if alert_type == "HIGH" else "🟢"
            direction = "above" if alert_type == "HIGH" else "below"
            
            # Format message based on metric type
            if metric_name == "CompositeIndex":
                zone, zone_emoji, description = self.get_index_interpretation(current_value)
                message = (
                    f"{zone_emoji} <b>COMPOSITE INDEX ALERT</b> {zone_emoji}\n\n"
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
                    f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}"
                )
            elif metric_name.startswith("Price"):
                timeframe = metric_name.replace("Price", "")
                emoji_alert = "📈" if alert_type == "SURGE" else "📉"
                action = "surged" if alert_type == "SURGE" else "dumped"
                message = (
                    f"{emoji_alert} <b>PRICE {alert_type}!</b> {emoji_alert}\n\n"
                    f"Bitcoin {action} <b>{abs(current_value):.1f}%</b> in {timeframe}\n\n"
                    f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}"
                )
            elif alert_type == "EXTREME":
                message = (
                    f"🚨 <b>EXTREME ALERT: {metric_name}</b> 🚨\n\n"
                    f"Current: <code>{current_value:.4f}</code>\n"
                    f"Extreme Threshold: <code>{threshold:.4f}</code>\n\n"
                    f"⚠️ Market extreme conditions detected\n"
                    f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}"
                )
            else:
                message = (
                    f"{emoji} <b>Alert: {metric_name}</b>\n\n"
                    f"Current: <code>{current_value:.4f}</code>\n"
                    f"Threshold ({alert_type}): <code>{threshold:.4f}</code>\n\n"
                    f"📊 {metric_name} is {direction} threshold\n"
                    f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}"
                )
            
            url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
            payload = {'chat_id': chat_id, 'text': message, 'parse_mode': 'HTML'}
            
            response = requests.post(url, json=payload, timeout=10)
            response.raise_for_status()
            
            self.logger.info(f"Alert sent: {metric_name} {alert_type}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error sending alert: {e}")
            return False
    
    def should_send_alert(self, metric_name: str, alert_type: str) -> bool:
        """Check cooldown period"""
        alert_key = f"{metric_name}_{alert_type}"
        cooldown = self.config['monitoring']['cooldown_period']
        
        if alert_key not in self.last_alerts:
            return True
        
        time_since_last = time.time() - self.last_alerts[alert_key]
        return time_since_last >= cooldown
    
    def process_alerts(self, alerts: List[Tuple[str, str, float, float]]):
        """Process and send alerts"""
        for metric_name, alert_type, current_value, threshold in alerts:
            if self.should_send_alert(metric_name, alert_type):
                if self.send_telegram_alert(metric_name, alert_type, current_value, threshold):
                    alert_key = f"{metric_name}_{alert_type}"
                    self.last_alerts[alert_key] = time.time()
                    self._save_state()
            else:
                self.logger.debug(f"Skipping {metric_name} {alert_type} (cooldown)")
    
    def get_metrics_summary(self, metrics: Dict[str, float]) -> str:
        """Generate summary of current metrics"""
        lines = ["📈 Current BTC Metrics (Raw Values):"]
        
        # Index
        index = self.calculate_simple_index(metrics)
        if index is not None:
            zone, emoji, description = self.get_index_interpretation(index)
            lines.append("")
            lines.append(f"🎯 COMPOSITE INDEX: {index:.1f}/100 {emoji}")
            lines.append(f"   Zone: {zone}")
            lines.append(f"   {description}")
            lines.append("")
        
        # Individual metrics
        lines.append("Individual Metrics (Raw Values):")
        for metric in ['MVRV', 'Puell', 'RUPL', 'RHODL', 'ReserveRisk', 'TwoYearMA']:
            if metric in metrics:
                value = metrics[metric]
                if metric == 'TwoYearMA':
                    lines.append(f"  {metric}: ${value:,.2f}")
                else:
                    lines.append(f"  {metric}: {value:.4f}")
        
        # Price
        if 'Price' in metrics:
            lines.append(f"\n  BTC Price: ${metrics['Price']:,.2f}")
        
        return '\n'.join(lines)
    
    def run_once(self):
        """Run a single check cycle"""
        self.logger.info("Starting metrics check...")
        
        metrics = self.fetch_metrics()
        if not metrics:
            self.logger.error("Failed to fetch metrics")
            return
        
        summary = self.get_metrics_summary(metrics)
        self.logger.info(f"\n{summary}")
        
        alerts = self.check_thresholds(metrics)
        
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
                self.logger.info("Shutting down...")
                break
            except Exception as e:
                self.logger.error(f"Unexpected error: {e}", exc_info=True)
            
            self.logger.info(f"Waiting {interval} seconds...")
            time.sleep(interval)


def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description='BTC Tracker - Direct Scraping')
    parser.add_argument('--config', default='config.yaml', help='Config file path')
    parser.add_argument('--once', action='store_true', help='Run once and exit')
    
    args = parser.parse_args()
    
    try:
        tracker = DirectCBBITracker(config_path=args.config)
        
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

