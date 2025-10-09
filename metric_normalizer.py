#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Metric Normalizer for Bitcoin On-Chain Metrics
Converts raw metric values to 0-1 normalized scale
"""

import logging
import math
from typing import Dict, Optional


class MetricNormalizer:
    """Normalizes raw on-chain metrics to 0-1 scale"""
    
    # Historical ranges for each metric based on CBBI analysis
    # Format: (min_value, max_value) or (low_threshold, high_threshold)
    METRIC_RANGES = {
        'MVRV': {
            'min': 0.5,      # Extreme low (bear market bottom)
            'max': 7.0,      # Extreme high (bull market top)
            'type': 'log'    # Use logarithmic scaling
        },
        'Puell': {
            'min': 0.3,      # Extreme low
            'max': 4.0,      # Extreme high
            'type': 'log'
        },
        'RUPL': {
            'min': 0.0,      # Already 0-1 normalized
            'max': 1.0,
            'type': 'linear'
        },
        'RHODL': {
            'min': 1000,     # Low value
            'max': 100000,   # High value  
            'type': 'log'
        },
        'ReserveRisk': {
            'min': 0.0001,   # Low risk (bear market)
            'max': 0.05,     # High risk (bull market)
            'type': 'log'
        },
        'TwoYearMA': {
            # This is a price level, needs special handling
            # We'll use price/2YMA ratio instead
            'type': 'ratio'
        }
    }
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    def normalize_mvrv(self, raw_value: float) -> float:
        """
        Normalize MVRV Z-Score to 0-1 scale
        
        MVRV Z-Score measures market value vs realized value
        - Low values (<1): Undervalued
        - High values (>3): Overvalued
        """
        if raw_value is None:
            return None
        
        config = self.METRIC_RANGES['MVRV']
        
        # Apply log transform
        log_val = math.log(raw_value)
        log_min = math.log(config['min'])
        log_max = math.log(config['max'])
        
        # Normalize to 0-1
        normalized = (log_val - log_min) / (log_max - log_min)
        
        # Clip to 0-1 range
        return max(0.0, min(1.0, normalized))
    
    def normalize_puell(self, raw_value: float) -> float:
        """
        Normalize Puell Multiple to 0-1 scale
        
        Puell Multiple = Daily coin issuance / 365-day MA
        - Low values (<0.5): Miner capitulation, accumulation zone
        - High values (>3): High miner profitability, distribution zone
        """
        if raw_value is None:
            return None
        
        config = self.METRIC_RANGES['Puell']
        
        # Apply log transform
        log_val = math.log(raw_value)
        log_min = math.log(config['min'])
        log_max = math.log(config['max'])
        
        # Normalize to 0-1
        normalized = (log_val - log_min) / (log_max - log_min)
        
        return max(0.0, min(1.0, normalized))
    
    def normalize_rupl(self, raw_value: float) -> float:
        """
        Normalize RUPL (Relative Unrealized Profit/Loss)
        
        RUPL is already in 0-1 range
        Also known as NUPL (Net Unrealized Profit/Loss)
        """
        if raw_value is None:
            return None
        
        # Already normalized
        return max(0.0, min(1.0, raw_value))
    
    def normalize_rhodl(self, raw_value: float) -> float:
        """
        Normalize RHODL Ratio to 0-1 scale
        
        RHODL = Realized HODL Ratio
        Measures long-term holder behavior
        """
        if raw_value is None:
            return None
        
        config = self.METRIC_RANGES['RHODL']
        
        # Apply log transform
        log_val = math.log(raw_value)
        log_min = math.log(config['min'])
        log_max = math.log(config['max'])
        
        # Normalize to 0-1
        normalized = (log_val - log_min) / (log_max - log_min)
        
        return max(0.0, min(1.0, normalized))
    
    def normalize_reserve_risk(self, raw_value: float) -> float:
        """
        Normalize Reserve Risk to 0-1 scale
        
        Reserve Risk = Price / (HODL Bank * Confidence)
        - Low: Long-term holders confident, low risk
        - High: Long-term holders selling, high risk
        """
        if raw_value is None:
            return None
        
        config = self.METRIC_RANGES['ReserveRisk']
        
        # Apply log transform
        log_val = math.log(max(raw_value, config['min']))
        log_min = math.log(config['min'])
        log_max = math.log(config['max'])
        
        # Normalize to 0-1
        normalized = (log_val - log_min) / (log_max - log_min)
        
        return max(0.0, min(1.0, normalized))
    
    def normalize_2year_ma(self, ma_value: float, current_price: float) -> float:
        """
        Normalize 2 Year Moving Average indicator
        
        Uses price/MA ratio to determine position
        """
        if ma_value is None or current_price is None:
            return None
        
        # Calculate price / 2YMA ratio
        ratio = current_price / ma_value
        
        # Historical ranges:
        # ratio < 1.0: Below 2YMA (accumulation)
        # ratio > 2.5: Well above 2YMA (distribution)
        min_ratio = 0.5
        max_ratio = 3.0
        
        log_ratio = math.log(ratio)
        log_min = math.log(min_ratio)
        log_max = math.log(max_ratio)
        
        normalized = (log_ratio - log_min) / (log_max - log_min)
        
        return max(0.0, min(1.0, normalized))
    
    def normalize_metric(self, metric_name: str, raw_value: float, 
                        current_price: float = None) -> Optional[float]:
        """
        Normalize any metric by name
        
        Args:
            metric_name: Name of the metric
            raw_value: Raw metric value
            current_price: Current Bitcoin price (needed for some metrics)
            
        Returns:
            Normalized value (0-1) or None
        """
        if raw_value is None:
            return None
        
        normalizers = {
            'MVRV': self.normalize_mvrv,
            'Puell': self.normalize_puell,
            'RUPL': self.normalize_rupl,
            'RHODL': self.normalize_rhodl,
            'ReserveRisk': self.normalize_reserve_risk,
        }
        
        if metric_name == 'TwoYearMA' or metric_name == '2YMA':
            if current_price is None:
                self.logger.warning("Current price required for 2YMA normalization")
                return None
            return self.normalize_2year_ma(raw_value, current_price)
        
        normalizer = normalizers.get(metric_name)
        if normalizer:
            return normalizer(raw_value)
        else:
            self.logger.warning(f"No normalizer found for metric: {metric_name}")
            return None
    
    def normalize_all_metrics(self, raw_metrics: Dict[str, float], 
                             current_price: float = None) -> Dict[str, float]:
        """
        Normalize all metrics in a dictionary
        
        Args:
            raw_metrics: Dict of metric_name -> raw_value
            current_price: Current Bitcoin price
            
        Returns:
            Dict of metric_name -> normalized_value (0-1)
        """
        normalized = {}
        
        for metric_name, raw_value in raw_metrics.items():
            if metric_name == 'Price':
                normalized['Price'] = raw_value
                continue
            
            norm_value = self.normalize_metric(metric_name, raw_value, current_price)
            if norm_value is not None:
                normalized[metric_name] = norm_value
                self.logger.debug(f"{metric_name}: {raw_value:.4f} -> {norm_value:.4f}")
        
        return normalized


if __name__ == '__main__':
    # Test the normalizer
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    normalizer = MetricNormalizer()
    
    print("\n" + "="*60)
    print("Testing Metric Normalizer")
    print("="*60 + "\n")
    
    # Test with sample values
    test_metrics = {
        'MVRV': 2.46,
        'Puell': 1.26,
        'RUPL': 0.56,
        'RHODL': 3478.06,
        'ReserveRisk': 0.0025,
        'TwoYearMA': 76762.26,
        'Price': 121421.34
    }
    
    print("Raw Metrics:")
    for name, value in test_metrics.items():
        if name != 'Price':
            print(f"  {name:15s}: {value:12.4f}")
    
    print("\n" + "-"*60 + "\n")
    
    normalized = normalizer.normalize_all_metrics(
        test_metrics, 
        current_price=test_metrics['Price']
    )
    
    print("Normalized Metrics (0-1 scale):")
    for name, value in normalized.items():
        if name != 'Price':
            percentage = value * 100
            print(f"  {name:15s}: {value:6.4f} ({percentage:5.1f}%)")
    
    print("\n" + "="*60)

