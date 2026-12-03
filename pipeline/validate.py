"""
Validation gate for built race and sprint folders.

    python pipeline/validate.py                       # every session under frontend/public/data
    python pipeline/validate.py path/to/2026/19/race  # these folders only

build.py runs validate_session() on every race or sprint before it is published; a session
with a problem is not moved into place. Exit code 1 when any session fails, one line each.

A session fails when:
- a track status period is missing a time, starts before lights out, or ends before it starts
- a compound is not one of SOFT, MEDIUM, HARD, INTERMEDIATE, WET, UNKNOWN
- the green pit loss median is outside 10 to 45 s, or a Safety Car / VSC median is not
  between 0 and the green one
- two drivers have the same position at the end of a lap, or a position is outside 1..cars
- the highest lap in laps.json is not the winner's lap count in results.json

It also checks every {year}/season.json (season.py runs the same checks before writing):
- the points each round adds up to what that round's race and sprint results.json say
- driver and constructor positions are 1..n with no gaps, and both tables hold the same points
- every driver in the latest race results is in the standings
cross_check_season() compares the points with Jolpica's standings for the same round; only
season.py calls it, because it needs the network.
"""
import json
import re
import sys
from pathlib import Path

COMPOUNDS = {'SOFT', 'MEDIUM', 'HARD', 'INTERMEDIATE', 'WET', 'UNKNOWN'}
PIT_LOSS_RANGE_S = (10, 45)


def _read(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def validate_session(session_dir):
    """Problems found in one race or sprint folder, as short strings. [] = valid."""
    d = Path(session_dir)
    problems = []
    try:
        table = _read(d / 'laps.json')
        status = _read(d / 'track_status.json')
        pit_loss = _read(d / 'pit_loss.json')
        results = _read(d / 'results.json')
    except (OSError, ValueError) as e:
        return [f'unreadable file ({e})']
    col = {name: i for i, name in enumerate(table['columns'])}
    rows = table['rows']

    for i, p in enumerate(status['periods']):
        start, end = p.get('start_time_s'), p.get('end_time_s')
        if start is None or end is None or start < 0 or end < start:
            problems.append(f'track status period {i} runs {start} to {end}')
            break

    bad = sorted({str(r[col['compound']]) for r in rows} - COMPOUNDS)
    if bad:
        problems.append(f'compound outside the canonical set: {", ".join(bad)}')

    low, high = PIT_LOSS_RANGE_S
    green = pit_loss.get('median_loss_s')
    if green is not None and not low <= green <= high:
        problems.append(f'pit loss {green} s is outside {low} to {high} s')
    for key in ('median_loss_sc_s', 'median_loss_vsc_s'):
        value = pit_loss.get(key)
        if value is not None and (value <= 0 or (green is not None and value > green)):
            problems.append(f'{key} {value} s is not between 0 and the green loss')

    cars = max(len(results), len({r[col['driver']] for r in rows}))   # entries: a car that never started still has a place
    by_lap = {}
    for r in rows:
        if r[col['position']] is not None:
            by_lap.setdefault(r[col['lap']], []).append(r[col['position']])
    for lap, places in sorted(by_lap.items()):
        if len(set(places)) < len(places) or min(places) < 1 or max(places) > cars:
            problems.append(f'positions on lap {lap} are not a permutation')
            break

    laps_run = max((r[col['lap']] for r in rows), default=0)
    classified = max((r.get('laps') or 0 for r in results), default=0)
    if laps_run != classified:
        problems.append(f'laps.json has {laps_run} laps, results.json says {classified}')
    return problems


# ── season.json ───────────────────────────────────────────────────────────────

JOLPICA_STANDINGS = 'https://api.jolpi.ca/ergast/f1/{year}/{round}/{kind}.json'
# Jolpica constructorId -> the team names results.json uses for it
JOLPICA_TEAMS = {
    'red_bull': {'redbullracing'}, 'rb': {'rb', 'racingbulls'}, 'sauber': {'kicksauber', 'sauber'},
    'haas': {'haasf1team', 'haas'}, 'alpine': {'alpine'}, 'aston_martin': {'astonmartin'}, 'cadillac': {'cadillac'},
}


def finish_position(r):
    """Classified finishing position as an int; None for DNF, DNS, DSQ and not classified."""
    cp = str(r.get('classified_position') or '')
    return int(cp) if cp.isdigit() and r.get('status') != 'Disqualified' else None


def load_rounds(year_dir):
    """Every round of a season with a built race, oldest first: race, sprint and quali results."""
    rounds = []
    for event in Path(year_dir).glob('*/event.json'):
        d = event.parent
        if not (d / 'race' / 'results.json').exists():
            continue
        opt = lambda folder: _read(d / folder / 'results.json') if (d / folder / 'results.json').exists() else None  # noqa: E731
        rounds.append({'round': int(d.name), 'name': _read(event)['name'], 'race': _read(d / 'race' / 'results.json'),
                       'sprint': opt('sprint'), 'quali': opt('quali')})
    return sorted(rounds, key=lambda r: r['round'])


def validate_season(season, rounds):
    """Problems with a season.json against the results it was built from. [] = valid."""
    problems = []
    drivers, teams = season['drivers'], season['constructors']
    if [r['round'] for r in season.get('rounds', [])] != [r['round'] for r in rounds]:
        return ['rounds in season.json do not match the races on disk']
    for i, rnd in enumerate(rounds):
        expected = sum(r.get('points') or 0 for kind in ('race', 'sprint') for r in rnd[kind] or [])
        got = sum((d['points_after'][i] or 0) - ((d['points_after'][i - 1] or 0) if i else 0) for d in drivers)
        if abs(expected - got) > 0.01:
            problems.append(f'round {rnd["round"]}: standings add {got} points, results.json says {expected}')
    for label, rows in (('driver', drivers), ('constructor', teams)):
        if [r['position'] for r in rows] != list(range(1, len(rows) + 1)):
            problems.append(f'{label} positions are not 1..{len(rows)}')
    if abs(sum(d['points'] for d in drivers) - sum(t['points'] for t in teams)) > 0.01:
        problems.append('driver and constructor points do not add up to the same total')
    codes = {d['code'] for d in drivers}
    missing = sorted({r['driver'] for r in (rounds[-1]['race'] if rounds else [])} - codes)
    if missing:
        problems.append(f'drivers in the latest race missing from the standings: {", ".join(missing)}')
    return problems


def _jolpica(url):
    import requests
    resp = requests.get(url, timeout=20, headers={'User-Agent': 'pitlane-live-pipeline'})
    resp.raise_for_status()
    return resp.json()


def _norm(name):
    return re.sub('[^a-z]', '', str(name).lower())


def cross_check_season(season, fetch=None):
    """
    Compare driver and constructor points with Jolpica's standings after the same round.
    Returns (mismatches, warnings): a mismatch fails the season; Jolpica being behind us
    or unreachable is only a warning.
    """
    fetch = fetch or _jolpica
    year, rnd = season['year'], season['through_round']
    mismatches, warnings = [], []
    ours = {
        'driverStandings': {d['code']: d['points'] for d in season['drivers']},
        'constructorStandings': {_norm(t['team']): (t['team'], t['points']) for t in season['constructors']},
    }
    for kind in ('driverStandings', 'constructorStandings'):
        url = JOLPICA_STANDINGS.format(year=year, round=rnd, kind=kind)
        try:
            lists = fetch(url)['MRData']['StandingsTable']['StandingsLists']
        except Exception as e:
            warnings.append(f'Jolpica unreachable ({type(e).__name__}: {e}); {kind} not cross-checked')
            continue
        if not lists or int(lists[0].get('round', 0)) != rnd:
            warnings.append(f'Jolpica has no {kind} after round {rnd} yet; not cross-checked')
            continue
        if kind == 'driverStandings':
            theirs = {e['Driver'].get('code') or e['Driver']['driverId']: float(e['points'])
                      for e in lists[0]['DriverStandings']}
            mine = ours[kind]
        else:
            theirs, mine = {}, {}
            for e in lists[0]['ConstructorStandings']:
                c = e['Constructor']
                names = JOLPICA_TEAMS.get(c['constructorId'], {_norm(c['name'])})
                match = next((ours[kind][n] for n in names if n in ours[kind]), None)
                theirs[match[0] if match else c['name']] = float(e['points'])
            mine = {name: pts for name, pts in ours[kind].values()}
        for key in sorted(set(mine) | set(theirs)):
            a, b = mine.get(key), theirs.get(key)
            if a is None or b is None or abs(a - b) > 0.01:
                mismatches.append(f'{year} R{rnd} {kind[:-9]} {key}: ours {a}, Jolpica {b}')
    return mismatches, warnings


def main(argv=None):
    args = (argv if argv is not None else sys.argv[1:])
    root = Path(__file__).resolve().parent.parent / 'frontend' / 'public' / 'data'
    folders = [Path(a) for a in args] or sorted(p.parent for p in root.glob('*/*/*/laps.json'))
    failed = 0
    for folder in folders:
        problems = validate_session(folder)
        if problems:
            failed += 1
            print(f'INVALID {folder.as_posix()}: {"; ".join(problems)}')
    print(f'validate: {len(folders) - failed} of {len(folders)} session(s) valid')
    if not args:
        for path in sorted(root.glob('*/season.json')):
            season = _read(path)   # a season kept from an earlier run is checked against its own rounds
            rounds = [r for r in load_rounds(path.parent) if r['round'] <= season['through_round']]
            problems = validate_season(season, rounds)
            if problems:
                failed += 1
                print(f'INVALID {path.as_posix()}: {"; ".join(problems)}')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
