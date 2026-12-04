"""
Headlines for GET /api/news, from the feeds in app/news_feeds.py.

Only the title, link, publisher and publication time of each item are read; descriptions,
article text and images are never parsed or stored.

build() is pure (feeds in, response out) so tests run on saved sample feeds. NewsCache adds
the network, the 20 minute refresh and the last-good fallback.
"""

import hashlib
import html
import json
import os
import re
import threading
import time
import unicodedata
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from email.utils import parsedate_to_datetime
from pathlib import Path

import requests

from app.news_feeds import CATEGORIES, FEEDS, TEAM_ALIASES

TTL        = 20 * 60
WINDOW     = timedelta(days=7)
MAX_ITEMS  = 60
TIMEOUT    = 8
USER_AGENT = 'Mozilla/5.0 (compatible; PitlaneLive headline reader)'
F1_CATEGORY = re.compile(r'formula 1|\bf1\b|grand prix', re.I)
QUOTES     = str.maketrans('‘’“”–—', "''\"\"--")
LOCAL_DATA = Path(__file__).resolve().parents[3] / 'frontend' / 'public' / 'data'


def fold(text):
    """Lower case, accents removed, curly quotes straightened."""
    text = text.translate(QUOTES)
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode()
    return text.lower()


# ── parsing ─────────────────────────────────────────────────────────────────

def parse_feed(xml_bytes, feed):
    """[{title, url, publisher, published_at}] from one RSS document. Items with no date are skipped."""
    root = ET.fromstring(xml_bytes)
    items = []
    for item in root.iter('item'):
        title = html.unescape(item.findtext('title') or '').strip()
        url = (item.findtext('link') or '').strip()
        try:
            published = parsedate_to_datetime(item.findtext('pubDate') or '').astimezone(timezone.utc)
        except (TypeError, ValueError):
            continue
        if not title or not url.startswith('http'):
            continue
        if feed.get('f1_only') and not any(F1_CATEGORY.search(c.text or '') for c in item.findall('category')):
            continue
        if feed.get('title_suffix'):
            title = re.sub(feed['title_suffix'], '', title)
        items.append({'title': title, 'url': url, 'publisher': feed['publisher'], 'published_at': published})
    return items


# ── de-duplication ──────────────────────────────────────────────────────────

def _words(title):
    return re.findall(r'[a-z0-9]+', fold(title))


def same_story(a, b):
    """
    Near-identical headlines: almost the same characters, the same words, or one headline's words
    nearly all inside the other (a sister site's longer version of the same title).
    """
    wa, wb = _words(a), _words(b)
    sa, sb = set(wa), set(wb)
    if sa and sb and len(sa & sb) / len(sa | sb) >= 0.8:
        return True
    if min(len(sa), len(sb)) >= 6 and len(sa & sb) / min(len(sa), len(sb)) >= 0.85:
        return True
    sm = SequenceMatcher(None, ' '.join(wa), ' '.join(wb))
    return sm.real_quick_ratio() >= 0.85 and sm.quick_ratio() >= 0.85 and sm.ratio() >= 0.85   # cheap bounds first


def dedupe(items):
    """Keep the first-published copy of each story. ponytail: O(n^2), fine for a few hundred headlines."""
    kept = []
    for item in sorted(items, key=lambda i: i['published_at']):
        if not any(item['url'] == k['url'] or same_story(item['title'], k['title']) for k in kept):
            kept.append(item)
    return kept


# ── tagging ─────────────────────────────────────────────────────────────────

def _phrase(text):
    return re.compile(r'\b' + re.escape(fold(text)) + r'\b')


def make_context(season, next_event=None):
    """
    What tagging needs from season.json: driver surnames, team names, and the words that name
    the latest and the next race weekend. next_event: {'round', 'name', 'location', 'country'} or None.
    """
    drivers = [(d['code'], _phrase(d['last_name'])) for d in season.get('drivers', [])]
    teams = []
    for c in season.get('constructors', []):
        names = [c['team']] + TEAM_ALIASES.get(c['team'], [])
        teams.append((c['team'], [_phrase(n) for n in names]))

    weekends = []
    def weekend(rnd, *names):
        words = {re.sub(r'\s*grand prix$', '', fold(n or '')).strip() for n in names} - {''}
        weekends.append((rnd, [_phrase(w) for w in words]))
    if season.get('rounds'):
        last = season['rounds'][-1]
        weekend(last['round'], last['name'])
    if next_event:
        weekend(next_event['round'], next_event.get('name'), next_event.get('location'), next_event.get('country'))
    # the next weekend first: once it is close, its headlines outnumber the last one's
    return {'drivers': drivers, 'teams': teams, 'weekends': weekends[::-1]}


CATEGORY_RULES = [(name, re.compile(r'\b(' + words + r')\b')) for name, words in CATEGORIES]


def category(title):
    t = fold(title)
    return next((name for name, rule in CATEGORY_RULES if rule.search(t)), 'OTHER')


def tag(item, ctx):
    t = fold(item['title'])
    return {
        **item,
        'category': category(item['title']),
        'drivers':  [code for code, rx in ctx['drivers'] if rx.search(t)],
        'teams':    [team for team, rxs in ctx['teams'] if any(rx.search(t) for rx in rxs)],
        'round':    next((rnd for rnd, rxs in ctx['weekends'] if any(rx.search(t) for rx in rxs)), None),
    }


# ── the response ────────────────────────────────────────────────────────────

def build(items, ctx, now):
    """Window, de-duplicate, tag and order the merged items of every feed."""
    recent = [i for i in items if now - WINDOW <= i['published_at'] <= now + timedelta(minutes=10)]
    out = sorted(dedupe(recent), key=lambda i: i['published_at'], reverse=True)[:MAX_ITEMS]
    return [{
        'id': hashlib.sha1(i['url'].encode()).hexdigest()[:12],
        **{k: v for k, v in tag(i, ctx).items() if k != 'published_at'},
        'published_at': i['published_at'].isoformat().replace('+00:00', 'Z'),
    } for i in out]


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')


# ── fetching and the cache ──────────────────────────────────────────────────

def fetch_url(url):
    resp = requests.get(url, timeout=TIMEOUT, headers={'User-Agent': USER_AGENT})
    resp.raise_for_status()
    return resp.content


def load_season(year):
    """season.json from the CDN the pipeline publishes to, else the copy in the repo."""
    base = (os.getenv('PUBLIC_DATA_BASE_URL') or '').rstrip('/')
    if base:
        try:
            return requests.get(f'{base}/{year}/season.json', timeout=TIMEOUT).json()
        except (requests.RequestException, ValueError):
            pass
    path = LOCAL_DATA / str(year) / 'season.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}


def load_next_event(year, after_round):
    """The weekend after the latest one, from the FastF1 calendar; None when unknown."""
    try:
        from app.services.fastf1_service import get_event_schedule
        schedule = get_event_schedule(year)
        row = schedule[schedule['RoundNumber'] == after_round + 1]
        if row.empty:
            return None
        e = row.iloc[0]
        return {'round': after_round + 1, 'name': e.get('EventName'), 'location': e.get('Location'),
                'country': e.get('Country')}
    except Exception:
        return None


def load_context(now):
    season = load_season(now.year)
    if not season.get('drivers'):            # a new year before its first race
        season = load_season(now.year - 1)
    through = season.get('through_round') or 0
    nxt = load_next_event(season.get('year', now.year), through) if through < (season.get('rounds_total') or 0) else None
    return make_context(season, nxt)


class NewsCache:
    """
    Each feed keeps its last good items. A refresh runs at most every TTL seconds, one at a time,
    in the background once there is a list to serve (only the very first request waits for the
    feeds). stale: the last attempt at some feed failed.
    """

    def __init__(self, feeds=FEEDS, fetch=fetch_url, context=load_context, clock=time.time,
                 spawn=lambda f: threading.Thread(target=f, daemon=True).start()):
        self.feeds, self.fetch, self.context, self.clock, self.spawn = feeds, fetch, context, clock, spawn
        self.good = {}          # publisher -> (items, fetched_at)
        self.failed = set()     # publishers whose last attempt failed
        self.checked_at = 0
        self.ctx = None
        self.body = None        # the response, rebuilt by each refresh
        self.lock = threading.Lock()

    def _refresh_and_release(self):
        try:
            self.refresh()
        finally:
            self.lock.release()

    def refresh(self):
        for feed in self.feeds:
            try:
                self.good[feed['publisher']] = (parse_feed(self.fetch(feed['url']), feed), self.clock())
                self.failed.discard(feed['publisher'])
            except Exception as e:  # network, HTTP or XML: keep what we had
                print(f"[news] {feed['publisher']}: {e}")
                self.failed.add(feed['publisher'])
        try:
            self.ctx = self.context(datetime.fromtimestamp(self.clock(), timezone.utc))
        except Exception as e:
            print(f'[news] tagging context: {e}')
        self.checked_at = self.clock()
        if self.good:   # built once per refresh: de-duplicating takes a second or two
            now = datetime.fromtimestamp(self.clock(), timezone.utc)
            items = [i for its, _ in self.good.values() for i in its]
            self.body = {
                'items':      build(items, self.ctx or make_context({}), now),
                'fetched_at': iso(min(at for _, at in self.good.values())),
                'stale':      bool(self.failed),
            }

    def get(self):
        """The response body, or None when no feed has ever been read."""
        if self.clock() - self.checked_at >= TTL:
            if not self.good:                    # nothing to serve yet: this request waits
                with self.lock:
                    if not self.good:
                        self.refresh()
            elif self.lock.acquire(blocking=False):  # serve the last list, refresh behind it
                self.spawn(self._refresh_and_release)
        return self.body
