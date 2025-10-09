#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BTC On-Chain Metrics Tracker - Simplified Version
Monitors 4 key metrics with specific thresholds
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
from typing import Dict, Optional
from pathlib import Path
from data_scraper import MetricDataScraper

# Fix Windows console encoding issues
if sys.platform == 'win32':
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')
    except:
        pass


class SimpleMetricsTracker:
    """Simplified tracker for 4 key on-chain metrics"""
    
    # Threshold ranges for alerts
    # Alert when metric enters or exceeds these ranges
    THRESHOLDS = {
        'Puell': {
            'warning': 1.8,    # Alert when >= 1.8
            'extreme': 3.0,    # Alert when >= 3.0
        },
        'MVRV': {
            'warning': 2.8,    # Alert when >= 2.8
            'extreme': 3.5,    # Alert when >= 3.5
        },
        'RUPL': {
            'warning': 0.6,    # Alert when >= 0.6
            'extreme': 0.7,    # Alert when >= 0.7
        },
        'RHODL': {
            'warning': 10000,  # Alert when >= 10,000
            'extreme': 15000,  # Alert when >= 15,000
        },
    }
    
    def __init__(self, config_path: str = "config.yaml"):
        """Initialize tracker"""
        self.config = self._load_config(config_path)
        self._apply_env_overrides()
        self._setup_logging()
        self.scraper = MetricDataScraper()
        self.alert_states: Dict[str, bool] = {}
        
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
    
    def _apply_env_overrides(self):
        """Apply environment variable overrides"""
        if os.environ.get('TELEGRAM_BOT_TOKEN'):
            self.config['telegram']['bot_token'] = os.environ['TELEGRAM_BOT_TOKEN']
        if os.environ.get('TELEGRAM_CHAT_ID'):
            self.config['telegram']['chat_id'] = os.environ['TELEGRAM_CHAT_ID']
        if os.environ.get('CHECK_INTERVAL'):
            self.config['monitoring']['check_interval'] = int(os.environ['CHECK_INTERVAL'])
    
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
        """Load previous alert states"""
        if self.state_file.exists():
            try:
                with open(self.state_file, 'r') as f:
                    state = json.load(f)
                    self.alert_states = state.get('alert_states', {})
                self.logger.info("Loaded previous state")
            except Exception as e:
                self.logger.warning(f"Could not load state: {e}")
    
    def _save_state(self):
        """Save current alert states"""
        try:
            state = {
                'alert_states': self.alert_states,
                'last_updated': datetime.now().isoformat()
            }
            with open(self.state_file, 'w') as f:
                json.dump(state, f, indent=2)
        except Exception as e:
            self.logger.error(f"Could not save state: {e}")
    
    def fetch_metrics(self) -> Optional[Dict[str, float]]:
        """Fetch only the 4 metrics we care about"""
        try:
            self.logger.info("Fetching metrics from source APIs...")
            
            # Fetch only what we need
            metrics = {}
            failed_metrics = []
            
            # Puell
            try:
                puell_data = self.scraper.fetch_puell()
                if puell_data:
                    metrics['Puell'] = self.scraper.get_latest_value(puell_data)
                else:
                    failed_metrics.append('Puell')
            except Exception as e:
                self.logger.error(f"Error fetching Puell: {e}")
                failed_metrics.append('Puell')
            
            # MVRV
            try:
                mvrv_data = self.scraper.fetch_mvrv()
                if mvrv_data:
                    metrics['MVRV'] = self.scraper.get_latest_value(mvrv_data)
                else:
                    failed_metrics.append('MVRV')
            except Exception as e:
                self.logger.error(f"Error fetching MVRV: {e}")
                failed_metrics.append('MVRV')
            
            # RUPL
            try:
                rupl_data = self.scraper.fetch_rupl()
                if rupl_data:
                    metrics['RUPL'] = self.scraper.get_latest_value(rupl_data)
                else:
                    failed_metrics.append('RUPL')
            except Exception as e:
                self.logger.error(f"Error fetching RUPL: {e}")
                failed_metrics.append('RUPL')
            
            # RHODL
            try:
                rhodl_data = self.scraper.fetch_rhodl()
                if rhodl_data:
                    metrics['RHODL'] = self.scraper.get_latest_value(rhodl_data)
                else:
                    failed_metrics.append('RHODL')
            except Exception as e:
                self.logger.error(f"Error fetching RHODL: {e}")
                failed_metrics.append('RHODL')
            
            # Price (for display)
            try:
                price_data = self.scraper.fetch_bitcoin_price()
                if price_data:
                    metrics['Price'] = self.scraper.get_latest_value(price_data)
            except Exception as e:
                self.logger.warning(f"Error fetching price: {e}")
            
            # Remove any None values
            metrics = {k: v for k, v in metrics.items() if v is not None}
            
            # Alert if any metrics failed
            if failed_metrics:
                error_msg = f"Failed to fetch: {', '.join(failed_metrics)}"
                self.logger.error(error_msg)
                self.send_error_alert("Metric Fetch Failure", error_msg)
            
            # Need at least the 4 main metrics
            if len([m for m in metrics.keys() if m in ['Puell', 'MVRV', 'RUPL', 'RHODL']]) < 4:
                error_msg = f"Only fetched {len(metrics)} of 4 required metrics"
                self.send_error_alert("Insufficient Metrics", error_msg)
                return None
            
            self.logger.info(f"Successfully fetched {len(metrics)} metrics")
            return metrics
            
        except Exception as e:
            error_msg = f"Critical error in fetch_metrics: {str(e)}"
            self.logger.error(error_msg, exc_info=True)
            self.send_error_alert("Critical Fetch Error", error_msg)
            return None
    
    def should_alert(self, metric_name: str, level: str, condition_met: bool) -> bool:
        """
        Smart alert logic: only send when crossing threshold
        Returns True if alert should be sent
        """
        alert_key = f"{metric_name}_{level}"
        previous_state = self.alert_states.get(alert_key, False)
        self.alert_states[alert_key] = condition_met
        
        # Only alert when crossing threshold (False -> True)
        return condition_met and not previous_state
    
    def check_thresholds(self, metrics: Dict[str, float]) -> list:
        """Check metrics against thresholds and return alerts"""
        try:
            alerts = []
            
            for metric_name in ['Puell', 'MVRV', 'RUPL', 'RHODL']:
                if metric_name not in metrics:
                    continue
                
                try:
                    value = metrics[metric_name]
                    thresholds = self.THRESHOLDS[metric_name]
                    
                    # Check extreme threshold first (higher priority)
                    if 'extreme' in thresholds:
                        condition = value >= thresholds['extreme']
                        if self.should_alert(metric_name, 'EXTREME', condition):
                            alerts.append((metric_name, 'EXTREME', value, thresholds['extreme']))
                    
                    # Check warning threshold
                    if 'warning' in thresholds:
                        # Only alert on warning if not already in extreme
                        in_extreme = value >= thresholds.get('extreme', float('inf'))
                        condition = value >= thresholds['warning'] and not in_extreme
                        if self.should_alert(metric_name, 'WARNING', condition):
                            alerts.append((metric_name, 'WARNING', value, thresholds['warning']))
                
                except Exception as e:
                    self.logger.error(f"Error checking threshold for {metric_name}: {e}")
                    continue
            
            return alerts
        
        except Exception as e:
            error_msg = f"Critical error in check_thresholds: {str(e)}"
            self.logger.error(error_msg, exc_info=True)
            self.send_error_alert("Threshold Check Error", error_msg)
            return []
    
    def send_telegram_message(self, message: str) -> bool:
        """Send message to Telegram"""
        try:
            bot_token = self.config['telegram']['bot_token']
            chat_id = self.config['telegram']['chat_id']
            
            if not bot_token or not chat_id:
                self.logger.warning("Telegram not configured")
                return False
            
            url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
            payload = {'chat_id': chat_id, 'text': message, 'parse_mode': 'HTML'}
            
            response = requests.post(url, json=payload, timeout=10)
            response.raise_for_status()
            return True
            
        except Exception as e:
            self.logger.error(f"Error sending Telegram: {e}")
            return False
    
    def send_error_alert(self, error_type: str, error_message: str):
        """Send error notification"""
        message = (
            f"⚠️ <b>TRACKER ERROR</b> ⚠️\n\n"
            f"<b>Type:</b> {error_type}\n"
            f"<b>Error:</b> {error_message}\n\n"
            f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}"
        )
        self.send_telegram_message(message)
    
    def send_alert(self, metric_name: str, level: str, value: float, threshold: float) -> bool:
        """Send metric threshold alert"""
        try:
            # Choose emoji and description based on level
            if level == 'EXTREME':
                emoji = "🔴🔴"
                level_text = "EXTREME LEVEL"
                description = f"has reached extreme levels (≥{threshold})"
            else:
                emoji = "🟠"
                level_text = "WARNING LEVEL"
                description = f"has entered warning zone (≥{threshold})"
            
            # Format value based on metric type
            if metric_name == 'RHODL':
                value_str = f"{value:,.0f}"
                threshold_str = f"{threshold:,.0f}"
            else:
                value_str = f"{value:.4f}"
                threshold_str = f"{threshold:.4f}"
            
            message = (
                f"{emoji} <b>{metric_name} {level_text}</b> {emoji}\n\n"
                f"<b>Current Value:</b> <code>{value_str}</code>\n"
                f"<b>Threshold:</b> <code>{threshold_str}</code>\n\n"
                f"📊 {metric_name} {description}\n\n"
                f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}"
            )
            
            if self.send_telegram_message(message):
                self.logger.info(f"Alert sent: {metric_name} {level}")
                return True
            else:
                self.logger.error(f"Failed to send alert for {metric_name} {level}")
            return False
            
        except Exception as e:
            error_msg = f"Error sending alert for {metric_name}: {str(e)}"
            self.logger.error(error_msg, exc_info=True)
            # Try to send error notification about the alert failure
            try:
                self.send_error_alert("Alert Send Failure", error_msg)
            except:
                pass  # Don't fail if error alert also fails
            return False
    
    def get_status_summary(self, metrics: Dict[str, float]) -> str:
        """Generate status summary"""
        lines = ["📊 BTC On-Chain Metrics Status\n"]
        
        # Price
        if 'Price' in metrics:
            lines.append(f"💰 BTC Price: ${metrics['Price']:,.2f}\n")
        
        # Check each metric against thresholds
        for metric_name in ['Puell', 'MVRV', 'RUPL', 'RHODL']:
            if metric_name not in metrics:
                lines.append(f"❌ {metric_name}: Not available")
                continue
            
            value = metrics[metric_name]
            thresholds = self.THRESHOLDS[metric_name]
            
            # Format value
            if metric_name == 'RHODL':
                value_str = f"{value:,.0f}"
            else:
                value_str = f"{value:.4f}"
            
            # Determine status
            if value >= thresholds.get('extreme', float('inf')):
                status = "🔴🔴 EXTREME"
                range_str = f"≥{thresholds['extreme']}"
            elif value >= thresholds.get('warning', float('inf')):
                status = "🟠 WARNING"
                range_str = f"≥{thresholds['warning']}"
            else:
                status = "🟢 Normal"
                range_str = f"<{thresholds['warning']}"
            
            lines.append(f"{status} {metric_name}: {value_str} ({range_str})")
        
        return '\n'.join(lines)
    
    def run_once(self):
        """Run a single check cycle"""
        try:
            self.logger.info("Starting metrics check...")
            
            # Fetch metrics
            try:
                metrics = self.fetch_metrics()
                if not metrics:
                    self.logger.error("Failed to fetch metrics")
                    return
            except Exception as e:
                error_msg = f"Critical error fetching metrics: {str(e)}"
                self.logger.error(error_msg, exc_info=True)
                self.send_error_alert("Metrics Fetch Failed", error_msg)
                return
            
            # Display status
            try:
                status = self.get_status_summary(metrics)
                self.logger.info(f"\n{status}")
            except Exception as e:
                self.logger.error(f"Error generating status summary: {e}", exc_info=True)
                # Continue even if summary fails
            
            # Check for alerts
            try:
                alerts = self.check_thresholds(metrics)
                
                if alerts:
                    self.logger.info(f"Found {len(alerts)} alert(s)")
                    for metric_name, level, value, threshold in alerts:
                        try:
                            if self.send_alert(metric_name, level, value, threshold):
                                self._save_state()
                        except Exception as e:
                            self.logger.error(f"Error processing alert for {metric_name}: {e}", exc_info=True)
                            continue
                else:
                    self.logger.info("No alerts triggered")
            except Exception as e:
                error_msg = f"Error checking thresholds: {str(e)}"
                self.logger.error(error_msg, exc_info=True)
                self.send_error_alert("Threshold Check Failed", error_msg)
        
        except Exception as e:
            error_msg = f"Critical error in run_once: {str(e)}"
            self.logger.error(error_msg, exc_info=True)
            self.send_error_alert("Critical Tracker Error", error_msg)
    
    def run_continuous(self):
        """Run tracker continuously"""
        try:
            interval = self.config['monitoring']['check_interval']
            self.logger.info(f"Starting continuous monitoring (checking every {interval}s)")
            self.logger.info("Tracking 4 metrics: Puell, MVRV, RUPL, RHODL")
            
            # Send startup notification
            try:
                startup_msg = (
                    "✅ <b>Tracker Started</b>\n\n"
                    f"Monitoring: Puell, MVRV, RUPL, RHODL\n"
                    f"Check interval: {interval}s ({interval//3600}h)\n\n"
                    f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}"
                )
                self.send_telegram_message(startup_msg)
            except:
                pass  # Don't fail on startup message
            
            error_count = 0
            max_consecutive_errors = 5
            
            while True:
                try:
                    self.run_once()
                    error_count = 0  # Reset on success
                    
                except KeyboardInterrupt:
                    self.logger.info("Shutting down...")
                    try:
                        shutdown_msg = (
                            "⚠️ <b>Tracker Stopped</b>\n\n"
                            f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}"
                        )
                        self.send_telegram_message(shutdown_msg)
                    except:
                        pass
                    break
                    
                except Exception as e:
                    error_count += 1
                    error_msg = f"Unexpected error in monitoring loop (#{error_count}): {str(e)}"
                    self.logger.error(error_msg, exc_info=True)
                    
                    # Send alert for errors
                    try:
                        self.send_error_alert("Monitoring Loop Error", error_msg)
                    except:
                        pass
                    
                    # If too many consecutive errors, send critical alert and stop
                    if error_count >= max_consecutive_errors:
                        critical_msg = (
                            "🚨 <b>CRITICAL: Tracker Stopping</b> 🚨\n\n"
                            f"Too many consecutive errors ({error_count})\n"
                            f"Last error: {str(e)}\n\n"
                            "Please check logs and restart.\n"
                            f"⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}"
                        )
                        try:
                            self.send_telegram_message(critical_msg)
                        except:
                            pass
                        self.logger.critical("Too many consecutive errors, stopping tracker")
                        break
                
                self.logger.info(f"Next check in {interval} seconds...\n")
                time.sleep(interval)
        
        except Exception as e:
            critical_msg = f"Critical error in run_continuous: {str(e)}"
            self.logger.critical(critical_msg, exc_info=True)
            try:
                self.send_error_alert("Critical Continuous Run Error", critical_msg)
            except:
                pass


def main():
    """Main entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(
        description='BTC On-Chain Metrics Tracker (Simplified)'
    )
    parser.add_argument('--config', default='config.yaml', help='Config file')
    parser.add_argument('--once', action='store_true', help='Run once and exit')
    
    args = parser.parse_args()
    
    try:
        tracker = SimpleMetricsTracker(config_path=args.config)
        
        if args.once:
            tracker.run_once()
        else:
            tracker.run_continuous()
            
    except KeyboardInterrupt:
        print("\nTracker stopped")
    except Exception as e:
        logging.error(f"Fatal error: {e}", exc_info=True)
        return 1
    
    return 0


if __name__ == '__main__':
    exit(main())

