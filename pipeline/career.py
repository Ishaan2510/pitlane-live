"""
Career totals for every driver of the current season, from the Jolpica F1 API.

Writes frontend/public/data/career.json (shape and counting rules: SCHEMA.md). Run after
season.py, because the roster is the current season.json's drivers[].

    python pipeline/career.py
    python pipeline/career.py --year 2026

Jolpica's limits for unauthenticated use are 4 requests a second and 500 an hour
(docs/rate_limits.md in jolpica/jolpica-f1). This makes about 7 filtered requests per driver,
reads each query's `total` where Jolpica's total is right, and never pages a full results
history. Every response is cached
on disk in $JOLPICA_CACHE (default .jolpica-cache/): past seasons' champions for good, the
rest per latest round, so a rerun in the same race week makes no requests at all. A 429 is
retried with backoff. A driver whose requests fail keeps their previous numbers, marked
`stale: true`; nothing is ever published as zero because a request failed.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / 'frontend' / 'public' / 'data'
API = 'https://api.jolpi.ca/ergast/f1/'
SOURCE = 'Jolpica F1 API (api.jolpi.ca), the Ergast-compatible F1 results database'
MIN_INTERVAL_S = 0.5              # well under the 4 requests/second burst limit
RETRIES = 5
NOT_STARTED = {'Did not start', 'Withdrew'}   # results rows that are not a start


def cache_dir():
    return Path(os.getenv('JOLPICA_CACHE') or ROOT / '.jolpica-cache')


def read_json(path):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


class Throttled(RuntimeError):
    """Jolpica kept answering 429 (or 5xx) through every retry."""


class Jolpica:
    """GET with a disk cache, a request spacing and backoff on 429 / 5xx."""

    def __init__(self, stamp, session=None, sleep=time.sleep, log=print):
        import requests
        self.http = session or requests.Session()
        self.http.headers['User-Agent'] = 'pitlane-live-pipeline'
        self.stamp, self.sleep, self.log = stamp, sleep, log
        self.last = 0.0
        self.requests = 0
        base = cache_dir()
        if base.exists():               # cached answers of earlier rounds are out of date
            for old in base.iterdir():
                if old.is_dir() and old.name not in ('fixed', stamp):
                    shutil.rmtree(old, ignore_errors=True)

    def get(self, path, fixed=False):
        folder = cache_dir() / ('fixed' if fixed else self.stamp)
        file = folder / (hashlib.sha1(path.encode()).hexdigest()[:16] + '.json')
        hit = read_json(file)
        if hit is not None:
            return hit
        for attempt in range(RETRIES):
            wait = self.last + MIN_INTERVAL_S - time.monotonic()
            if wait > 0:
                self.sleep(wait)
            self.last = time.monotonic()
            self.requests += 1
            resp = self.http.get(API + path, timeout=30)
            if resp.status_code == 429 or resp.status_code >= 500:
                delay = float(resp.headers.get('Retry-After') or 2 ** (attempt + 1))
                self.log(f'  jolpica {resp.status_code} on {path}, retrying in {delay:.0f} s')
                self.sleep(delay)
                continue
            resp.raise_for_status()
            data = resp.json()['MRData']
            folder.mkdir(parents=True, exist_ok=True)
            file.write_text(json.dumps(data), encoding='utf-8')
            return data
        raise Throttled(f'Jolpica still throttling after {RETRIES} tries: {path}')

    def total(self, path, fixed=False):
        return int(self.get(path + ('&' if '?' in path else '?') + 'limit=1', fixed)['total'])

    def races(self, path):
        """Every race of a filtered query (two pages at most for a pole count)."""
        out, offset = [], 0
        while True:
            page = self.get(f'{path}?limit=100&offset={offset}')
            out += page['RaceTable']['Races']
            offset += 100
            if offset >= int(page['total']):
                return out


def driver_career(api, driver_id, champion, current_year):
    status = api.get(f'drivers/{driver_id}/status.json?limit=200')['StatusTable']['Status']
    entries = sum(int(s['count']) for s in status)
    listed = sorted(int(s['season']) for s in
                    api.get(f'drivers/{driver_id}/seasons.json?limit=100')['SeasonTable']['Seasons'])
    # Jolpica lists seasons where the driver only ran in practice (Antonelli 2024): keep the
    # ones with a race entry. Past seasons never change, so that answer is cached for good.
    seasons = [y for y in listed if y == current_year
               or api.total(f'{y}/drivers/{driver_id}/results.json', fixed=True) > 0]
    wins = api.total(f'drivers/{driver_id}/results/1.json')
    # The qualifying/1 filter also returns some rows where the driver was not first
    # (Hamilton, Spain 2023: P5), so its total over-counts: count the rows that really are P1.
    poles = sum(1 for race in api.races(f'drivers/{driver_id}/qualifying/1.json')
                for q in race['QualifyingResults']
                if q['position'] == '1' and q['Driver']['driverId'] == driver_id)
    return {
        'starts': entries - sum(int(s['count']) for s in status if s['status'] in NOT_STARTED),
        'wins': wins,
        'podiums': wins + api.total(f'drivers/{driver_id}/results/2.json')
                   + api.total(f'drivers/{driver_id}/results/3.json'),
        'poles': poles,
        'championships': sum(1 for y in seasons if champion(y) == driver_id),
        'first_season': seasons[0] if seasons else None,
        'seasons': len(seasons),
    }


def champion_lookup(api, complete_through):
    """year -> champion's driverId (None for a season still running). Each season is asked
    once, only for seasons a current driver raced in, and cached for good."""
    known = {}

    def champion(year):
        if year > complete_through:
            return None
        if year not in known:
            lists = api.get(f'{year}/driverStandings/1.json', fixed=True)['StandingsTable']['StandingsLists']
            known[year] = lists[0]['DriverStandings'][0]['Driver']['driverId'] if lists else None
        return known[year]
    return champion


def run(year=None, out_dir=None, api=None, log=print):
    out_dir = Path(out_dir or OUT_DIR)
    year = year or max(int(p.parent.name) for p in out_dir.glob('*/season.json'))
    season = read_json(out_dir / str(year) / 'season.json')
    if not season:
        log(f'career: no {year}/season.json, nothing to do')
        return False
    path = out_dir / 'career.json'
    prev = (read_json(path) or {}).get('drivers', {})
    stamp = f'{year}R{season["through_round"]}'
    api = api or Jolpica(stamp, log=log)
    complete = season['through_round'] >= season['rounds_total']
    started = time.monotonic()

    try:
        roster = api.get(f'{year}/drivers.json?limit=100')['DriverTable']['Drivers']
        ids = {d.get('code'): d['driverId'] for d in roster}
    except Exception as e:
        log(f'career: Jolpica unavailable ({type(e).__name__}: {e}); every driver kept as stale')
        ids = None
    champion = champion_lookup(api, year if complete else year - 1)

    drivers, stale = {}, []
    throttled = False
    for d in season['drivers']:
        code = d['code']
        try:
            if throttled:
                raise Throttled('skipped: Jolpica throttled an earlier driver')
            if ids is None or code not in ids:
                raise LookupError(f'{code} not in Jolpica {year} drivers')
            drivers[code] = {'driver_id': ids[code], **driver_career(api, ids[code], champion, year), 'stale': False}
        except Exception as e:
            log(f'  career {code}: {type(e).__name__}: {e}')
            # ponytail: once the hourly quota is gone, more retries only burn CI minutes
            throttled = throttled or isinstance(e, Throttled)
            stale.append(code)
            keep = {k: v for k, v in (prev.get(code) or {}).items() if k != 'stale'}
            drivers[code] = {**{k: None for k in ('starts', 'wins', 'podiums', 'poles', 'championships',
                                                  'first_season', 'seasons')}, **keep, 'stale': True}
    if len(stale) == len(drivers) and path.exists():
        log('career: every driver failed, career.json left as it was')
        return False
    out = {
        'built_at': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'source': SOURCE,
        'season': year,
        'through_round': season['through_round'],
        'drivers': drivers,
    }
    if read_json(path) and {**read_json(path), 'built_at': None} == {**out, 'built_at': None}:
        log('career: unchanged')
    else:
        path.write_text(json.dumps(out, separators=(',', ':'), ensure_ascii=False), encoding='utf-8')
        log(f'career: {len(drivers) - len(stale)} of {len(drivers)} drivers updated'
            + (f', stale: {", ".join(stale)}' if stale else ''))
    log(f'career: {api.requests} request(s) to Jolpica in {time.monotonic() - started:.0f} s')
    return not stale


def main(argv=None):
    p = argparse.ArgumentParser(description='Build career.json from the Jolpica F1 API')
    p.add_argument('--year', type=int, help='Season whose drivers to include (default: newest season.json)')
    args = p.parse_args(argv)
    run(args.year)
    return 0   # stale drivers keep their last values; that must not stop the data commit


if __name__ == '__main__':
    sys.exit(main())
