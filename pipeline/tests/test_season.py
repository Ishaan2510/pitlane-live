"""season.py: standings tie-break, both head-to-head rules, a mid-season driver change,
the validation rules and the Jolpica cross-check (with a fake fetch, no network)."""
import json

import season
from validate import cross_check_season, validate_season

PTS = {1: 25, 2: 18, 3: 15, 4: 12, 5: 10}


def race(*rows):
    """rows: (driver, team, classified_position, grid) -> race results.json entries"""
    out = []
    for code, team, cp, grid in rows:
        status = {'R': 'Retired', 'W': 'Did not start', 'D': 'Disqualified'}.get(str(cp), 'Finished')
        out.append({'driver': code, 'number': code, 'team': team, 'team_color': '#123456',
                    'classified_position': str(cp), 'grid_position': grid, 'status': status,
                    'points': PTS.get(cp, 0) if str(cp).isdigit() else 0})
    return out


def quali(*rows):
    """rows: (driver, q1, q2, q3) in quali order"""
    return [{'driver': c, 'position': i, 'q1_s': q1, 'q2_s': q2, 'q3_s': q3}
            for i, (c, q1, q2, q3) in enumerate(rows, 1)]


def rnd(n, race_rows, quali_rows=None, sprint_rows=None):
    return {'round': n, 'name': f'Round {n}', 'race': race_rows, 'quali': quali_rows, 'sprint': sprint_rows}


def by_code(s):
    return {d['code']: d for d in s['drivers']}


def test_tie_on_points_breaks_on_wins_then_seconds():
    # AAA: 25 + 0 + 0 = 25 (one win). BBB: 15 + 10 = 25 (no win). CCC: 18 + 0 + 0... equal points
    # with DDD, both no wins: CCC has a second place, DDD a third and a P5-ish -> CCC ahead.
    rounds = [
        rnd(1, race(('BBB', 'T1', 3, 1), ('AAA', 'T1', 1, 2), ('CCC', 'T2', 2, 3), ('DDD', 'T2', 'R', 4))),
        rnd(2, race(('BBB', 'T1', 5, 1), ('AAA', 'T1', 'R', 2), ('DDD', 'T2', 3, 3), ('CCC', 'T2', 'R', 4))),
        rnd(3, race(('DDD', 'T2', 'R', 1), ('AAA', 'T1', 'R', 2), ('BBB', 'T1', 'R', 3), ('CCC', 'T2', 'R', 4))),
    ]
    s = season.build_season(2026, rounds, 24)
    order = [(d['code'], d['points']) for d in s['drivers']]
    assert order == [('AAA', 25), ('BBB', 25), ('CCC', 18), ('DDD', 15)]
    rounds[2]['race'][0].update(classified_position='4', status='Finished', points=3)   # DDD now 18 too
    s = season.build_season(2026, rounds, 24)
    assert [d['code'] for d in s['drivers']][2:] == ['CCC', 'DDD']   # same points, CCC has a P2
    assert validate_season(s, rounds) == []


def test_race_head_to_head_needs_both_cars_classified():
    rounds = [
        rnd(1, race(('AAA', 'T1', 1, 1), ('BBB', 'T1', 2, 2))),
        rnd(2, race(('AAA', 'T1', 'R', 1), ('BBB', 'T1', 4, 2))),      # AAA retired: not counted
        rnd(3, race(('BBB', 'T1', 3, 1), ('AAA', 'T1', 5, 2))),
        rnd(4, race(('AAA', 'T1', 'D', 1), ('BBB', 'T1', 'W', 2))),    # DSQ and DNS: not counted
    ]
    h = season.build_season(2026, rounds, 24)['teammates'][0]
    assert h['drivers'] == ['BBB', 'AAA']               # championship order
    assert (h['race_h2h'], h['race_compared'], h['rounds_compared']) == ([1, 1], 2, 4)


def test_quali_head_to_head_compares_last_segment_both_reached():
    rounds = [
        # both in Q3: Q3 decides even though AAA was faster in Q1
        rnd(1, race(('AAA', 'T1', 1, 1), ('BBB', 'T1', 2, 2)),
            quali(('BBB', 81.0, 80.5, 80.0), ('AAA', 80.0, 80.4, 80.2))),
        # AAA out in Q1, BBB in Q3: compare Q1 times
        rnd(2, race(('AAA', 'T1', 1, 1), ('BBB', 'T1', 2, 2)),
            quali(('BBB', 81.0, 80.5, 80.0), ('AAA', 81.3, None, None))),
        # AAA set no time at all: not counted
        rnd(3, race(('AAA', 'T1', 1, 1), ('BBB', 'T1', 2, 2)),
            quali(('BBB', 81.0, None, None), ('AAA', None, None, None))),
    ]
    h = season.build_season(2026, rounds, 24)['teammates'][0]
    assert h['drivers'] == ['AAA', 'BBB']
    assert (h['quali_h2h'], h['quali_compared']) == ([0, 2], 2)
    assert h['avg_quali_gap_s'] == 0.25                 # (0.2 + 0.3) / 2, AAA minus BBB


def test_mid_season_driver_change():
    # Round 1-2: AAA + OLD at T1. Round 3: OLD replaced by NEW. OLD stays in the standings,
    # the pair is AAA + OLD (two rounds together against one), team points include OLD's.
    rounds = [
        rnd(1, race(('AAA', 'T1', 2, 1), ('OLD', 'T1', 1, 2), ('XXX', 'T2', 3, 3))),
        rnd(2, race(('AAA', 'T1', 3, 1), ('OLD', 'T1', 4, 2), ('XXX', 'T2', 1, 3))),
        rnd(3, race(('AAA', 'T1', 2, 1), ('NEW', 'T1', 5, 2), ('XXX', 'T2', 1, 3))),
    ]
    s = season.build_season(2026, rounds, 24)
    d = by_code(s)
    assert 'OLD' in d and d['OLD']['points'] == 37 and d['OLD']['team'] == 'T1'
    assert d['NEW']['points_after'] == [None, None, 10]
    assert d['OLD']['points_after'] == [25, 37, 37]
    t1 = next(t for t in s['constructors'] if t['team'] == 'T1')
    assert t1['points'] == 18 + 25 + 15 + 12 + 18 + 10
    assert t1['drivers'] == ['AAA', 'OLD', 'NEW']
    assert t1['driver_points'] == {'AAA': 51, 'OLD': 37, 'NEW': 10}
    h = next(t for t in s['teammates'] if t['team'] == 'T1')
    assert h['drivers'] == ['AAA', 'OLD'] and h['rounds_compared'] == 2 and h['points'] == [33, 37]
    assert validate_season(s, rounds) == []
    # once NEW has as many rounds alongside AAA, the later pairing wins the tie
    rounds.append(rnd(4, race(('AAA', 'T1', 2, 1), ('NEW', 'T1', 5, 2), ('XXX', 'T2', 1, 3))))
    h = next(t for t in season.build_season(2026, rounds, 24)['teammates'] if t['team'] == 'T1')
    assert h['drivers'] == ['AAA', 'NEW'] and h['rounds_compared'] == 2


def test_sprint_points_count_and_form_has_five_rounds():
    rounds = [rnd(n, race(('AAA', 'T1', 1, 1), ('BBB', 'T1', 2, 2))) for n in range(1, 8)]
    rounds[6]['sprint'] = race(('BBB', 'T1', 1, 1), ('AAA', 'T1', 2, 2))
    rounds[6]['sprint'][0]['points'], rounds[6]['sprint'][1]['points'] = 8, 7
    s = season.build_season(2026, rounds, 24)
    d = by_code(s)
    assert d['AAA']['points'] == 7 * 25 + 7 and d['BBB']['sprint_wins'] == 1
    assert [f['round'] for f in d['AAA']['form']] == [3, 4, 5, 6, 7]
    assert d['AAA']['form'][-1]['points'] == 32
    assert validate_season(s, rounds) == []


def test_validation_catches_bad_points_gaps_and_missing_drivers():
    rounds = [rnd(1, race(('AAA', 'T1', 1, 1), ('BBB', 'T1', 2, 2)))]
    s = season.build_season(2026, rounds, 24)
    s['drivers'][0]['points_after'][0] = 30
    s['drivers'][1]['position'] = 3
    s['drivers'] = s['drivers'][:2]
    rounds[0]['race'].append(race(('CCC', 'T2', 3, 3))[0])
    problems = ' | '.join(validate_season(s, rounds))
    assert 'standings add' in problems and 'driver positions' in problems and 'CCC' in problems


def jolpica(drivers, teams, rnd=1):
    def fetch(url):
        if 'driverStandings' in url:
            rows = [{'points': str(p), 'Driver': {'code': c, 'driverId': c.lower()}} for c, p in drivers.items()]
            return {'MRData': {'StandingsTable': {'StandingsLists': [{'round': str(rnd), 'DriverStandings': rows}]}}}
        rows = [{'points': str(p), 'Constructor': {'constructorId': i, 'name': n}} for (i, n), p in teams.items()]
        return {'MRData': {'StandingsTable': {'StandingsLists': [{'round': str(rnd), 'ConstructorStandings': rows}]}}}
    return fetch


def test_cross_check():
    rounds = [rnd(1, race(('AAA', 'Red Bull Racing', 1, 1), ('BBB', 'Red Bull Racing', 2, 2)))]
    s = season.build_season(2026, rounds, 24)
    same = jolpica({'AAA': 25, 'BBB': 18}, {('red_bull', 'Red Bull'): 43})
    assert cross_check_season(s, fetch=same) == ([], [])
    off = jolpica({'AAA': 25, 'BBB': 17}, {('red_bull', 'Red Bull'): 42})
    mismatches, _ = cross_check_season(s, fetch=off)
    assert len(mismatches) == 2 and 'BBB: ours 18, Jolpica 17.0' in mismatches[0]
    behind = jolpica({}, {}, rnd=0)
    assert cross_check_season(s, fetch=behind)[0] == [] and len(cross_check_season(s, fetch=behind)[1]) == 2

    def down(url):
        raise OSError('offline')
    assert cross_check_season(s, fetch=down)[0] == []


def test_run_keeps_last_good_file_on_mismatch(tmp_path):
    year_dir = tmp_path / '2026' / '1'
    (year_dir / 'race').mkdir(parents=True)
    (year_dir / 'event.json').write_text(json.dumps({'name': 'Round 1'}), encoding='utf-8')
    (year_dir / 'race' / 'results.json').write_text(json.dumps(race(('AAA', 'T1', 1, 1))), encoding='utf-8')
    assert season.run([2026], rounds_total={2026: 24}, network=False, out_dir=tmp_path, log=lambda m: None)
    good = (tmp_path / '2026' / 'season.json').read_text(encoding='utf-8')
    (year_dir / 'race' / 'results.json').write_text(json.dumps(race(('AAA', 'T1', 2, 1))), encoding='utf-8')
    bad = jolpica({'AAA': 25}, {('t1', 'T1'): 25})
    assert not season.run([2026], rounds_total={2026: 24}, out_dir=tmp_path, log=lambda m: None, fetch=bad)
    assert (tmp_path / '2026' / 'season.json').read_text(encoding='utf-8') == good
