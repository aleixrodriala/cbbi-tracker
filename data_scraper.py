#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Direct Data Scraper for Bitcoin On-Chain Metrics
Fetches raw data directly from Coinank and other sources
"""

import requests
import logging
from typing import Dict, Optional, List
from datetime import datetime
import time


class MetricDataScraper:
    """Scrapes on-chain metrics directly from source APIs"""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
    
    def _fetch_coinank(self, path: str, data_selector: str = None, timeout: int = 30) -> Optional[Dict]:
        """
        Fetch data from Coinank API
        
        Args:
            path: API endpoint path
            data_selector: Key to extract from response data (if nested)
            timeout: Request timeout in seconds
            
        Returns:
            Dictionary with 'timestamps' and 'values' arrays, or None on error
        """
        try:
            url = f'https://coinank.com/indicatorapi/{path}'
            self.logger.info(f"Fetching from Coinank: {path}")
            
            response = self.session.get(url, timeout=timeout)
            response.raise_for_status()
            data = response.json()['data']
            
            # Handle nested data structure
            if 'timeList' not in data and 'line' in data:
                data = data['line']
            
            timestamps = data.get('timeList', [])
            
            # Extract values based on data_selector
            if data_selector:
                values = data.get(data_selector, [])
            else:
                # Try common keys
                for key in ['value1', 'value', 'data']:
                    if key in data:
                        values = data[key]
                        break
                else:
                    values = []
            
            if not timestamps or not values:
                self.logger.error(f"Empty data from Coinank: {path}")
                return None
            
            if len(timestamps) != len(values):
                self.logger.warning(f"Mismatched data lengths: {len(timestamps)} timestamps, {len(values)} values")
                # Truncate to shorter length
                min_len = min(len(timestamps), len(values))
                timestamps = timestamps[:min_len]
                values = values[:min_len]
            
            return {
                'timestamps': timestamps,  # Unix timestamps in milliseconds
                'values': values
            }
            
        except requests.Timeout:
            self.logger.error(f"Timeout fetching from Coinank: {path}")
            return None
        except requests.RequestException as e:
            self.logger.error(f"Error fetching from Coinank {path}: {e}")
            return None
        except (KeyError, ValueError) as e:
            self.logger.error(f"Error parsing Coinank response for {path}: {e}")
            return None
    
    def fetch_mvrv(self) -> Optional[Dict]:
        """Fetch MVRV Z-Score data"""
        return self._fetch_coinank(
            path='chain/index/charts?type=/charts/mvrv-zscore/',
            data_selector='value4'
        )
    
    def fetch_puell(self) -> Optional[Dict]:
        """Fetch Puell Multiple data"""
        return self._fetch_coinank(
            path='getPuellMultiple',
            data_selector='puellMultiplList'
        )
    
    def fetch_rupl(self) -> Optional[Dict]:
        """Fetch RUPL/NUPL data"""
        return self._fetch_coinank(
            path='chain/index/charts?type=/charts/relative-unrealized-prof/',
            data_selector='value1'
        )
    
    def fetch_rhodl(self) -> Optional[Dict]:
        """Fetch RHODL Ratio data"""
        return self._fetch_coinank(
            path='chain/index/charts?type=/charts/rhodl-ratio/',
            data_selector='value1'
        )
    
    def fetch_reserve_risk(self) -> Optional[Dict]:
        """Fetch Reserve Risk data"""
        return self._fetch_coinank(
            path='chain/index/charts?type=/charts/reserve-risk/',
            data_selector='value4'
        )
    
    def fetch_pi_cycle(self) -> Optional[Dict]:
        """
        Pi Cycle is calculated from price data (111 DMA and 350 DMA x2)
        Not available as a direct API endpoint
        """
        self.logger.info("Pi Cycle requires price data calculation (not a direct API)")
        return None
    
    def fetch_2year_ma(self) -> Optional[Dict]:
        """Fetch 2 Year Moving Average data"""
        return self._fetch_coinank(
            path='getBtcMultiplier',
            data_selector='mA730List'
        )
    
    def fetch_bitcoin_price(self) -> Optional[Dict]:
        """
        Fetch Bitcoin price data from CoinMarketCap
        
        Returns:
            Dictionary with 'timestamps' and 'values' (prices)
        """
        try:
            url = 'https://api.coinmarketcap.com/data-api/v3/cryptocurrency/detail/chart'
            params = {
                'id': 1,  # Bitcoin
                'range': 'ALL'
            }
            
            self.logger.info("Fetching Bitcoin price from CoinMarketCap")
            response = self.session.get(url, params=params, timeout=30)
            response.raise_for_status()
            
            data = response.json()['data']['points']
            
            timestamps = []
            prices = []
            
            for timestamp_str, value in data.items():
                timestamp = int(float(timestamp_str))
                price = value['v'][0]
                timestamps.append(timestamp * 1000)  # Convert to milliseconds
                prices.append(price)
            
            return {
                'timestamps': timestamps,
                'values': prices
            }
            
        except Exception as e:
            self.logger.error(f"Error fetching Bitcoin price: {e}")
            return None
    
    def fetch_all_metrics(self) -> Dict[str, Optional[Dict]]:
        """
        Fetch all available metrics
        
        Returns:
            Dictionary mapping metric names to their data
        """
        metrics = {
            'MVRV': self.fetch_mvrv(),
            'Puell': self.fetch_puell(),
            'RUPL': self.fetch_rupl(),
            'RHODL': self.fetch_rhodl(),
            'ReserveRisk': self.fetch_reserve_risk(),
            'PiCycle': self.fetch_pi_cycle(),
            'TwoYearMA': self.fetch_2year_ma(),
            'Price': self.fetch_bitcoin_price(),
        }
        
        # Log which metrics succeeded/failed
        success_count = sum(1 for v in metrics.values() if v is not None)
        self.logger.info(f"Successfully fetched {success_count}/{len(metrics)} metrics")
        
        for name, data in metrics.items():
            if data is None:
                self.logger.warning(f"Failed to fetch {name}")
        
        return metrics
    
    def get_latest_value(self, metric_data: Dict) -> Optional[float]:
        """
        Extract the most recent value from metric data
        
        Args:
            metric_data: Dict with 'timestamps' and 'values'
            
        Returns:
            Latest value or None
        """
        if not metric_data or not metric_data.get('values'):
            return None
        
        values = metric_data['values']
        # Get last non-null value
        for value in reversed(values):
            if value is not None:
                return float(value)
        
        return None
    
    def get_value_at_timestamp(self, metric_data: Dict, timestamp: int) -> Optional[float]:
        """
        Get metric value at or before specific timestamp
        
        Args:
            metric_data: Dict with 'timestamps' and 'values'
            timestamp: Unix timestamp in milliseconds
            
        Returns:
            Value at timestamp or None
        """
        if not metric_data or not metric_data.get('timestamps'):
            return None
        
        timestamps = metric_data['timestamps']
        values = metric_data['values']
        
        # Find closest timestamp <= target
        for i in range(len(timestamps) - 1, -1, -1):
            if timestamps[i] <= timestamp:
                return values[i]
        
        return None
    
    def create_timeseries_dict(self, metric_data: Dict) -> Dict[str, float]:
        """
        Convert metric data to CBBI-style format (timestamp -> value dict)
        
        Args:
            metric_data: Dict with 'timestamps' and 'values'
            
        Returns:
            Dictionary mapping timestamp strings to values
        """
        if not metric_data:
            return {}
        
        timestamps = metric_data.get('timestamps', [])
        values = metric_data.get('values', [])
        
        result = {}
        for ts, val in zip(timestamps, values):
            # Convert milliseconds to seconds for compatibility
            ts_seconds = str(int(ts / 1000))
            result[ts_seconds] = val
        
        return result


if __name__ == '__main__':
    # Test the scraper
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    scraper = MetricDataScraper()
    
    print("\n" + "="*60)
    print("Testing Direct Data Scraper")
    print("="*60 + "\n")
    
    # Fetch all metrics
    metrics = scraper.fetch_all_metrics()
    
    print("\n" + "="*60)
    print("Latest Values")
    print("="*60 + "\n")
    
    for name, data in metrics.items():
        if data:
            latest = scraper.get_latest_value(data)
            data_points = len(data.get('values', []))
            print(f"{name:15s}: {latest:10.4f} ({data_points:,} data points)")
        else:
            print(f"{name:15s}: FAILED")
    
    print("\n" + "="*60)

