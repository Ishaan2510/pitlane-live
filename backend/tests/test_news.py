"""GET /api/news: parsing, de-duplication, tagging, the 7 day window and the stale fallback.
Every test reads the saved sample feeds in tests/fixtures/news; none touches the network."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.news_feeds import FEEDS
from app.services import news

FIXTURES = Path(__file__).parent / 'fixtures' / 'news'
FILES = {'The Race': 'therace', 'Autosport': 'autosport', 'Motorsport.com': 'motorsport', 'RaceFans': 'racefans'}
NOW = datetime(2026, 12, 4, 12, tzinfo=timezone.utc)
SEASON = {
    'rounds': [{'round': 21, 'name': 'Las Vegas Grand Prix'}, {'round': 22, 'name': 'Qatar Grand Prix'}],
    'drivers': [
        {'code': 'VER', 'last_name': 'Verstappen'}, {'code': 'HAM', 'last_name': 'Hamilton'},
        {'code': 'LEC', 'last_name': 'Leclerc'}, {'code': 'HUL', 'last_name': 'Hülkenberg'},
        {'code': 'ANT', 'last_name': 'Antonelli'},
    ],
    'constructors': [{'team': 'Ferrari'}, {'team': 'Red Bull Racing'}, {'team': 'Haas F1 Team'}, {'team': 'Cadillac'}],
}
NEXT = {'round': 23, 'name': 'Abu Dhabi Grand Prix', 'location': 'Yas Island', 'country': 'United Arab Emirates'}
CTX = news.make_context(SEASON, NEXT)


def feed(publisher):
    return next(f for f in FEEDS if f['publisher'] == publisher)


def raw(publisher):
    return (FIXTURES / f'{FILES[publisher]}.xml').read_bytes()


def all_items():
    return [i for p in FILES for i in news.parse_feed(raw(p), feed(p))]


def item(title, hours_ago=1, publisher='The Race', url=None):
    return {'title': title, 'publisher': publisher, 'url': url or f'https://example.com/{abs(hash(title))}',
            'published_at': NOW - timedelta(hours=hours_ago)}


def test_parse_keeps_headline_fields_only():
    items = all_items()
    assert items and all(set(i) == {'title', 'url', 'publisher', 'published_at'} for i in items)
    assert {i['publisher'] for i in items} == set(FILES)


def test_racefans_keeps_f1_items_and_drops_the_title_suffix():
    titles = [i['title'] for i in news.parse_feed(raw('RaceFans'), feed('RaceFans'))]
    assert not any(t.startswith('On This Day') for t in titles)          # no F1 category
    assert 'Hamilton says he was stuck in VSC mode after the restart' in titles   # was "... | Formula 1"
    assert not any(' | ' in t for t in titles)


def test_near_identical_headlines_collapse_to_the_first_published():
    kept = news.dedupe(all_items())
    herta = [i for i in kept if 'Herta will not be Cadillac reserve' in i['title']]
    assert len(herta) == 1 and herta[0]['publisher'] == 'Motorsport.com'   # 12:59, before Autosport's 13:03
    # different stories about the same driver stay apart
    assert len([i for i in kept if 'Verstappen' in i['title']]) > 5


def test_same_story():
    assert news.same_story('Herta will not be Cadillac reserve driver in F1 2027',
                           'Colton Herta will not be Cadillac reserve driver in F1 2027')
    assert not news.same_story('Verstappen wins in Qatar', 'Verstappen crashes in Qatar practice')


def test_tagging():
    tagged = news.tag(item("Hulkenberg's Haas and Red Bull's floor upgrade for Abu Dhabi"), CTX)
    assert tagged['drivers'] == ['HUL']                        # accents folded, possessive matched
    assert tagged['teams'] == ['Red Bull Racing', 'Haas F1 Team']
    assert tagged['category'] == 'TECH'
    assert tagged['round'] == 23                               # the next weekend, by its location

    assert news.tag(item('Ferrari’s Qatar team orders – Hamilton'), CTX)['round'] == 22
    assert news.tag(item('Ferrari’s Qatar team orders – Hamilton'), CTX)['teams'] == ['Ferrari']
    assert news.tag(item('Leclerc handed grid penalty'), CTX)['category'] == 'RACE'
    assert news.tag(item('Cadillac signs Herta as reserve'), CTX)['category'] == 'TEAMS'
    plain = news.tag(item('Albon gets married'), CTX)
    assert (plain['category'], plain['drivers'], plain['teams'], plain['round']) == ('OTHER', [], [], None)
    assert news.tag(item('Hamiltonian physics'), CTX)['drivers'] == []    # whole words only


def test_window_order_and_shape():
    items = [item('Leclerc signs new deal', hours_ago=24 * 8), item('Norris tests the 2027 tyres', hours_ago=2),
             item('Verstappen wins in Qatar', hours_ago=1)]
    out = news.build(items, CTX, NOW)
    assert [i['title'] for i in out] == ['Verstappen wins in Qatar', 'Norris tests the 2027 tyres']
    assert set(out[0]) == {'id', 'title', 'url', 'publisher', 'published_at', 'category', 'drivers', 'teams', 'round'}
    assert out[0]['published_at'] == '2026-12-04T11:00:00Z'

    full = news.build(all_items(), CTX, NOW)
    assert len(full) <= news.MAX_ITEMS
    assert [i['published_at'] for i in full] == sorted((i['published_at'] for i in full), reverse=True)


class Clock:
    def __init__(self):
        self.t = NOW.timestamp()

    def __call__(self):
        return self.t


def test_stale_fallback_serves_the_last_good_list():
    clock, up = Clock(), {'ok': True}

    def fetch(url):
        if not up['ok']:
            raise ConnectionError('feed down')
        return raw(next(f['publisher'] for f in FEEDS if f['url'] == url))

    cache = news.NewsCache(fetch=fetch, context=lambda now: CTX, clock=clock, spawn=lambda f: f())
    first = cache.get()
    assert first['stale'] is False and first['items']
    assert first['fetched_at'] == '2026-12-04T12:00:00Z'

    up['ok'] = False
    clock.t += 5 * 60                       # inside the 20 minutes: no refetch, nothing changes
    assert cache.get() == first

    clock.t += news.TTL                     # refresh fails: the same headlines, marked stale
    cache.get()                             # (this request starts the refresh)
    second = cache.get()
    assert second['stale'] is True
    assert second['items'] == first['items']
    assert second['fetched_at'] == first['fetched_at']

    up['ok'] = True
    clock.t += news.TTL
    cache.get()
    assert cache.get()['stale'] is False


def test_no_feed_ever_read_is_a_503(monkeypatch):
    from app import create_app
    from app.config import Config
    from app.routes import news as route
    monkeypatch.setattr(Config, 'SQLALCHEMY_DATABASE_URI', 'sqlite://')
    def down(url):
        raise ConnectionError('feed down')
    monkeypatch.setattr(route, 'cache', news.NewsCache(fetch=down, context=lambda now: CTX))
    assert create_app().test_client().get('/api/news').status_code == 503
