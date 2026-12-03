"""
Season standings, form and teammate head-to-heads for The Grid and Standings pages.

Writes frontend/public/data/{year}/season.json for 2024, 2025 and 2026 from the race,
sprint and qualifying results.json files already on disk. No network source: the only
network call is the Jolpica cross-check in validate.py, which can be turned off.

    python pipeline/season.py                    # every season on disk, with the Jolpica cross-check
    python pipeline/season.py --year 2026        # one season
    python pipeline/season.py --no-network       # skip the cross-check (tests, offline)

build.py calls run() at the end of every build; the ingest workflow runs it again in the
publish job after all the built data is merged. A season that fails validation is not
written: the last good file stays. Every rule is in SCHEMA.md under "season.json".
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

sys.path.insert(0, str(Path(__file__).resolve().parent))

from validate import cross_check_season, finish_position, load_rounds, validate_season  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / 'frontend' / 'public' / 'data'
NAMES_FILE = Path(__file__).resolve().parent / 'drivers.json'
YEARS = (2024, 2025, 2026)
FORM_ROUNDS = 5


def read_json(path):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def write_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(obj, f, separators=(',', ':'), ensure_ascii=False)


def num(v):
    """25.0 -> 25, 0.5 stays: points are whole numbers except after a half-points race."""
    v = round(float(v or 0), 2)
    return int(v) if v == int(v) else v


def avg(values, digits=2):
    return round(mean(values), digits) if values else None


def outcome(r):
    """FIN, DNF, DNS or DSQ for one race or sprint result."""
    status = r.get('status') or ''
    if status == 'Disqualified' or r.get('classified_position') in ('D', 'E'):
        return 'DSQ'
    if status == 'Did not start' or r.get('classified_position') == 'W':
        return 'DNS'
    if status == 'Retired' or finish_position(r) is None:
        return 'DNF'
    return 'FIN'


def countback(finishes, deepest):
    """Tie-break key: more wins first, then more seconds, and so on (race results only)."""
    return tuple(-finishes.count(p) for p in range(1, deepest + 1))


def standings_order(entries, finishes_of):
    """Sort by points, then countback, then name so the order never depends on dict order."""
    deepest = max((max(finishes_of(e), default=0) for e in entries), default=0)
    return sorted(entries, key=lambda e: (-e['points'], countback(finishes_of(e), deepest), e['_key']))


def build_season(year, rounds, rounds_total=None, names=None, built_at=None):
    """season.json from load_rounds() output (oldest round first)."""
    names = names or {}
    drivers, teams = {}, {}

    def driver(code, index):
        if code not in drivers:
            first, last, country = (names.get(code) or [None, code, None])
            drivers[code] = {
                'code': code, 'number': None, 'first_name': first, 'last_name': last, 'country': country,
                'team': None, 'team_color': None, 'points': 0, 'wins': 0, 'podiums': 0, 'poles': 0,
                'sprint_wins': 0, 'dnfs': 0, '_finishes': [], '_grids': [], '_form': [],
                'points_after': [None] * index, '_key': code,
            }
        return drivers[code]

    def team(name):
        return teams.setdefault(name, {'team': name, 'team_color': None, 'points': 0, 'wins': 0,
                                       'podiums': 0, '_finishes': [], '_drivers': {}, '_key': name})

    for i, rnd in enumerate(rounds):
        scored = {}                                        # code -> race + sprint points this round
        for r in rnd['sprint'] or []:
            d, pts = driver(r['driver'], i), r.get('points') or 0
            scored[d['code']] = scored.get(d['code'], 0) + pts
            t = team(r['team'])
            t['points'] += pts
            t['_drivers'][d['code']] = t['_drivers'].get(d['code'], 0) + pts
            if finish_position(r) == 1:
                d['sprint_wins'] += 1
        for r in rnd['race']:
            d, pts = driver(r['driver'], i), r.get('points') or 0
            scored[d['code']] = scored.get(d['code'], 0) + pts
            d.update(number=r.get('number'), team=r['team'], team_color=r.get('team_color'))
            t = team(r['team'])
            t.update(points=t['points'] + pts, team_color=r.get('team_color') or t['team_color'])
            t['_drivers'][d['code']] = t['_drivers'].get(d['code'], 0) + pts
            pos, result = finish_position(r), outcome(r)
            if pos:
                d['_finishes'].append(pos)
                t['_finishes'].append(pos)
                for target in (d, t):
                    target['wins'] += pos == 1
                    target['podiums'] += pos <= 3
            d['dnfs'] += result == 'DNF'
            if result != 'DNS' and r.get('grid_position'):   # 0 = pit lane start: left out
                d['_grids'].append(r['grid_position'])
            d['_form'].append({'round': rnd['round'], 'name': rnd['name'], 'position': pos,
                               'grid': r.get('grid_position'), 'status': result})
        for r in rnd['quali'] or []:
            if r.get('position') == 1:
                driver(r['driver'], i)['poles'] += 1
        for code, d in drivers.items():
            d['points'] += scored.get(code, 0)
            d['points_after'].append(num(d['points']))
            if d['_form'] and d['_form'][-1]['round'] == rnd['round']:
                d['_form'][-1]['points'] = num(scored.get(code, 0))

    ordered = standings_order(list(drivers.values()), lambda d: d['_finishes'])
    for pos, d in enumerate(ordered, 1):
        d['position'] = pos
    rank = {d['code']: d['position'] for d in ordered}
    constructors = standings_order(list(teams.values()), lambda t: t['_finishes'])
    for pos, t in enumerate(constructors, 1):
        t['position'] = pos

    last = rounds[-1] if rounds else None
    return {
        'year': year,
        'through_round': last['round'] if last else None,
        'through_name': last['name'] if last else None,
        'rounds_total': rounds_total or (last['round'] if last else None),
        'built_at': built_at or datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'rounds': [{'round': r['round'], 'name': r['name']} for r in rounds],
        'drivers': [{
            'code': d['code'], 'number': d['number'], 'first_name': d['first_name'],
            'last_name': d['last_name'], 'country': d['country'], 'team': d['team'],
            'team_color': d['team_color'], 'position': d['position'], 'points': num(d['points']),
            'wins': d['wins'], 'podiums': d['podiums'], 'poles': d['poles'],
            'sprint_wins': d['sprint_wins'], 'dnfs': d['dnfs'],
            'best_finish': min(d['_finishes'], default=None),
            'avg_finish': avg(d['_finishes']), 'avg_grid': avg(d['_grids']),
            'form': d['_form'][-FORM_ROUNDS:],
            'points_after': d['points_after'],
        } for d in ordered],
        'constructors': [{
            'team': t['team'], 'team_color': t['team_color'], 'position': t['position'],
            'points': num(t['points']), 'wins': t['wins'], 'podiums': t['podiums'],
            'drivers': sorted(t['_drivers'], key=rank.get),
            'driver_points': {c: num(t['_drivers'][c]) for c in sorted(t['_drivers'], key=rank.get)},
        } for t in constructors],
        'teammates': teammates(rounds, rank, [t['team'] for t in constructors]),
    }


def teammates(rounds, rank, team_order):
    """One head-to-head per team: the two drivers who raced together for it in the most
    rounds (a tie goes to the later pairing), so a late one-race stand-in does not
    replace the season's real pairing."""
    shared = {}                                   # (team, pair) -> [rounds together, last round index]
    for i, rnd in enumerate(rounds):
        cars = {}
        for r in rnd['race']:
            cars.setdefault(r['team'], []).append(r['driver'])
        for name, codes in cars.items():
            if len(codes) == 2:
                seen = shared.setdefault((name, frozenset(codes)), [0, 0])
                seen[0] += 1
                seen[1] = i
    out = []
    for name in team_order:
        pairs = [(n, pair) for (team, pair), n in shared.items() if team == name]
        if not pairs:
            continue
        a, b = sorted(max(pairs, key=lambda p: p[0])[1], key=rank.get)
        h = {'team': name, 'drivers': [a, b], 'rounds_compared': 0, 'points': [0, 0],
             'race_h2h': [0, 0], 'race_compared': 0, 'quali_h2h': [0, 0], 'quali_compared': 0}
        gaps = []
        for rnd in rounds:
            race = {r['driver']: r for r in rnd['race'] if r['team'] == name}
            if a not in race or b not in race:
                continue
            h['rounds_compared'] += 1
            sprint = {r['driver']: r.get('points') or 0 for r in rnd['sprint'] or []}
            for i, code in enumerate((a, b)):
                h['points'][i] += (race[code].get('points') or 0) + sprint.get(code, 0)
            winner = race_winner(race[a], race[b])
            if winner is not None:
                h['race_compared'] += 1
                h['race_h2h'][winner] += 1
            quali = {r['driver']: r for r in rnd['quali'] or []}
            duel = quali_duel(quali.get(a), quali.get(b))
            if duel is not None:
                h['quali_compared'] += 1
                h['quali_h2h'][0 if duel < 0 else 1] += 1
                gaps.append(duel)
        h['points'] = [num(p) for p in h['points']]
        h['avg_quali_gap_s'] = round(mean(gaps), 3) if gaps else None
        out.append(h)
    return out


def race_winner(ra, rb):
    """0 if a beat b, 1 if b beat a, None unless both cars were classified."""
    pa, pb = finish_position(ra), finish_position(rb)
    if pa is None or pb is None:
        return None
    return 0 if pa < pb else 1


def quali_duel(qa, qb):
    """a's time minus b's in the last segment both reached; None unless both set a time."""
    if not qa or not qb:
        return None
    for seg in ('q3_s', 'q2_s', 'q1_s'):
        if qa.get(seg) and qb.get(seg):
            return round(qa[seg] - qb[seg], 3)
    return None


def schedule_rounds(year):
    """Rounds on the calendar, from the FastF1 schedule build.py already uses; None offline."""
    try:
        import fastf1
        from sources.fastf1_source import enable_cache
        enable_cache()
        return int(len(fastf1.get_event_schedule(year, include_testing=False)))
    except Exception:
        return None


def run(years=None, rounds_total=None, network=True, out_dir=None, log=print, fetch=None):
    """Build, validate and write season.json for each year. True when every year passed."""
    out_dir = Path(out_dir or OUT_DIR)
    names = {k: v for k, v in (read_json(NAMES_FILE) or {}).items() if not k.startswith('_')}
    ok = True
    for year in years or YEARS:
        rounds = load_rounds(out_dir / str(year))
        if not rounds:
            log(f'season {year}: no races on disk, skipped')
            continue
        path = out_dir / str(year) / 'season.json'
        prev = read_json(path)
        total = ((rounds_total or {}).get(year) or schedule_rounds(year)
                 or (prev or {}).get('rounds_total') or rounds[-1]['round'])
        season = build_season(year, rounds, total, names)
        unknown = sorted(d['code'] for d in season['drivers'] if d['code'] not in names)
        if unknown:
            log(f'season {year}: WARNING no name in pipeline/drivers.json for {", ".join(unknown)}')
        problems = validate_season(season, rounds)
        if not problems and network:
            mismatches, warnings = cross_check_season(season, fetch=fetch)
            problems += mismatches
            for w in warnings:
                log(f'season {year}: WARNING {w}')
        if problems:
            ok = False
            log(f'season {year}: FAILED, kept the previous file')
            for p in problems:
                log(f'  {p}')
            continue
        if prev and {**prev, 'built_at': None} == {**season, 'built_at': None}:
            log(f'season {year}: unchanged (through round {season["through_round"]})')
            continue
        write_json(path, season)
        log(f'season {year}: written, through round {season["through_round"]} of {season["rounds_total"]}')
    return ok


def main(argv=None):
    p = argparse.ArgumentParser(description='Build season.json from the results on disk')
    p.add_argument('--year', type=int, action='append', dest='years')
    p.add_argument('--no-network', action='store_true', help='Skip the Jolpica standings cross-check.')
    args = p.parse_args(argv)
    run(args.years, network=not args.no_network)
    return 0   # a failed season keeps its last good file; it must not stop the data commit


if __name__ == '__main__':
    sys.exit(main())
