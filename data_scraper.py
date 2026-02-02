#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Data Scraper for Bitcoin On-Chain Metrics
Source: BGeometrics API (bitcoin-data.com) — free, no API key
Price: CoinMarketCap

Rate limits: 8 req/hour, 15 req/day.
We fetch 5 metrics twice a day = 10 req/day.
A disk cache prevents wasting requests on process restarts.
"""

import json
import logging
import math
import os
import time
from typing import Dict, Optional

import requests


class MetricDataScraper:
    """Fetches on-chain metrics from BGeometrics"""

    BGEOMETRICS_URL = 'https://bitcoin-data.com'
    CACHE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.metrics_cache.json')
    CACHE_TTL = 10 * 3600  # 10h — prevents re-fetching on restart within the same 12h window

    ENDPOINTS = {
        'MVRV':        ('/v1/mvrv/1',            'mvrv'),
        'Puell':       ('/v1/puell-multiple/1',   'puellMultiple'),
        'RUPL':        ('/v1/nupl/1',             'nupl'),
        'RHODL':       ('/v1/rhodl-ratio/1',      'rhodlRatio'),
        'ReserveRisk': ('/v1/reserve-risk/1',     'reserveRisk'),
    }

    # Raw value → 0-1 normalization ranges
    NORM = {
        'MVRV':        {'min': 0.5,    'max': 7.0,   'scale': 'log'},
        'Puell':       {'min': 0.3,    'max': 4.0,   'scale': 'log'},
        'RUPL':        {'min': -0.5,   'max': 0.75,  'scale': 'linear'},
        'RHODL':       {'min': 0.01,   'max': 100.0, 'scale': 'log'},
        'ReserveRisk': {'min': 0.0001, 'max': 0.05,  'scale': 'log'},
    }

    def __init__(self):
        self.logger = logging.getLogger(__name__)
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        self._onchain = None  # in-memory cache for current cycle

    # ── normalization ──

    def _normalize(self, name: str, raw: float) -> Optional[float]:
        cfg = self.NORM.get(name)
        if cfg is None or raw is None:
            return None
        if cfg['scale'] == 'log':
            v = max(raw, cfg['min'])
            n = (math.log(v) - math.log(cfg['min'])) / (math.log(cfg['max']) - math.log(cfg['min']))
        else:
            n = (raw - cfg['min']) / (cfg['max'] - cfg['min'])
        return max(0.0, min(1.0, n))

    # ── disk cache ──

    def _read_cache(self) -> Optional[Dict]:
        try:
            if not os.path.exists(self.CACHE_FILE):
                return None
            with open(self.CACHE_FILE, 'r') as f:
                cache = json.load(f)
            age = time.time() - cache.get('t', 0)
            if age > self.CACHE_TTL:
                self.logger.info(f"Disk cache expired ({age / 3600:.1f}h old)")
                return None
            self.logger.info(f"Using disk cache ({age / 3600:.1f}h old)")
            return cache['metrics']
        except Exception as e:
            self.logger.warning(f"Cache read error: {e}")
            return None

    def _write_cache(self, metrics: Dict):
        try:
            with open(self.CACHE_FILE, 'w') as f:
                json.dump({'t': time.time(), 'metrics': metrics}, f)
        except Exception as e:
            self.logger.warning(f"Cache write error: {e}")

    # ── BGeometrics fetch ──

    def _fetch_onchain(self) -> Dict[str, Optional[Dict]]:
        """Fetch all on-chain metrics. Uses in-memory → disk cache → API."""
        if self._onchain is not None:
            return self._onchain

        cached = self._read_cache()
        if cached:
            self._onchain = cached
            return cached

        self.logger.info("Fetching on-chain metrics from BGeometrics (5 requests)...")
        metrics = {}
        for name, (path, key) in self.ENDPOINTS.items():
            url = f"{self.BGEOMETRICS_URL}{path}"
            try:
                resp = self.session.get(url, timeout=15)
                resp.raise_for_status()
                entry = resp.json()[0]
                raw = float(entry[key])
                norm = self._normalize(name, raw)
                metrics[name] = {
                    'timestamps': [int(entry['unixTs']) * 1000],
                    'values': [norm],
                    'raw': raw,
                    'date': entry.get('d', '?'),
                }
                self.logger.info(f"  {name}: raw={raw:.6f} -> {norm:.4f} (date={entry.get('d')})")
            except requests.HTTPError as e:
                code = e.response.status_code if e.response is not None else '?'
                if code == 429:
                    self.logger.warning(f"  {name}: rate limited (429)")
                else:
                    self.logger.warning(f"  {name}: HTTP {code}")
                metrics[name] = None
            except Exception as e:
                self.logger.error(f"  {name}: {e}")
                metrics[name] = None
            time.sleep(0.3)

        ok = sum(1 for v in metrics.values() if v)
        self.logger.info(f"Got {ok}/{len(metrics)} on-chain metrics")

        if ok > 0:
            self._write_cache(metrics)

        self._onchain = metrics
        return metrics

    # ── public API ──

    def fetch_mvrv(self)         -> Optional[Dict]: return self._fetch_onchain().get('MVRV')
    def fetch_puell(self)        -> Optional[Dict]: return self._fetch_onchain().get('Puell')
    def fetch_rupl(self)         -> Optional[Dict]: return self._fetch_onchain().get('RUPL')
    def fetch_rhodl(self)        -> Optional[Dict]: return self._fetch_onchain().get('RHODL')
    def fetch_reserve_risk(self) -> Optional[Dict]: return self._fetch_onchain().get('ReserveRisk')

    def fetch_bitcoin_price(self) -> Optional[Dict]:
        """Fetch BTC price from CoinMarketCap (no rate limit issues)."""
        try:
            self.logger.info("Fetching BTC price from CoinMarketCap...")
            resp = self.session.get(
                'https://api.coinmarketcap.com/data-api/v3/cryptocurrency/detail/chart',
                params={'id': 1, 'range': 'ALL'}, timeout=30,
            )
            resp.raise_for_status()
            points = resp.json()['data']['points']
            ts, px = [], []
            for k, v in sorted(points.items(), key=lambda x: int(float(x[0]))):
                ts.append(int(float(k)) * 1000)
                px.append(v['v'][0])
            return {'timestamps': ts, 'values': px}
        except Exception as e:
            self.logger.error(f"Price fetch error: {e}")
            return None

    def fetch_all_metrics(self) -> Dict[str, Optional[Dict]]:
        """Fetch everything. Call this once per cycle."""
        self._onchain = None  # reset for fresh fetch
        onchain = self._fetch_onchain()
        return {**onchain, 'Price': self.fetch_bitcoin_price()}

    # ── helpers ──

    def get_latest_value(self, data: Dict) -> Optional[float]:
        if not data or not data.get('values'):
            return None
        for v in reversed(data['values']):
            if v is not None:
                return float(v)
        return None


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(name)s %(levelname)s %(message)s')
    s = MetricDataScraper()
    metrics = s.fetch_all_metrics()
    print()
    for name, data in metrics.items():
        if data:
            val = s.get_latest_value(data)
            raw = data.get('raw')
            date = data.get('date')
            if name == 'Price':
                print(f"  {name:15s}  ${val:>12,.2f}")
            else:
                print(f"  {name:15s}  {val:.4f}  (raw={raw:.6f}  date={date})")
        else:
            print(f"  {name:15s}  FAILED")
