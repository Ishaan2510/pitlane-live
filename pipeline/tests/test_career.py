"""career.py with a fake Jolpica: counting rules, and a failed driver keeps old values."""
import json

import career


class FakeApi:
    requests = 0

    def __init__(self, fail=(), throttle=()):
        self.fail, self.throttle, self.paths = set(fail), set(throttle), []

    def get(self, path, fixed=False):
        self.paths.append(path)
        if any(f in path for f in self.throttle):
            raise career.Throttled('429')
        if any(f in path for f in self.fail):
            raise OSError('down')
        if path.startswith('2026/drivers.json'):
            return {'DriverTable': {'Drivers': [{'code': 'AAA', 'driverId': 'aaa'}, {'code': 'BBB', 'driverId': 'bbb'}]}}
        if path.endswith('driverStandings/1.json'):
            champ = 'aaa' if path.startswith('2024') else 'zzz'
            return {'StandingsTable': {'StandingsLists': [{'DriverStandings': [{'Driver': {'driverId': champ}}]}]}}
        if 'status.json' in path:
            return {'StatusTable': {'Status': [{'status': 'Finished', 'count': '40'}, {'status': 'Did not start', 'count': '2'},
                                               {'status': 'Withdrew', 'count': '1'}]}}
        if 'seasons.json' in path:
            return {'SeasonTable': {'Seasons': [{'season': s} for s in ('2023', '2024', '2025', '2026')]}}
        if 'qualifying/1.json' in path:
            q = lambda pos, who: {'QualifyingResults': [{'position': pos, 'Driver': {'driverId': who}}]}  # noqa: E731
            return {'total': '3', 'RaceTable': {'Races': [q('1', 'aaa'), q('5', 'aaa'), q('1', 'aaa')]}}
        raise AssertionError(path)

    def total(self, path, fixed=False):
        if path.startswith('2023/'):
            return 0                     # practice only in 2023
        return {'results/1.json': 3, 'results/2.json': 2, 'results/3.json': 1}.get(path.split('/', 2)[-1], 5)

    def races(self, path):
        return self.get(path)['RaceTable']['Races']


def season(tmp_path, complete=False):
    (tmp_path / '2026').mkdir()
    (tmp_path / '2026' / 'season.json').write_text(json.dumps({
        'through_round': 24 if complete else 20, 'rounds_total': 24,
        'drivers': [{'code': 'AAA'}, {'code': 'BBB'}]}), encoding='utf-8')
    return tmp_path


def test_counting_rules(tmp_path):
    assert career.run(2026, out_dir=season(tmp_path), api=FakeApi(), log=lambda m: None)
    a = json.loads((tmp_path / 'career.json').read_text(encoding='utf-8'))['drivers']['AAA']
    assert a == {'driver_id': 'aaa', 'starts': 40, 'wins': 3, 'podiums': 6, 'poles': 2, 'championships': 1,
                 'first_season': 2024, 'seasons': 3, 'stale': False}


def test_failed_driver_keeps_previous_values_never_zero(tmp_path):
    out = season(tmp_path)
    previous = {'driver_id': 'bbb', 'starts': 99, 'wins': 9, 'podiums': 19, 'poles': 4, 'championships': 0,
                'first_season': 2020, 'seasons': 6, 'stale': False}
    (out / 'career.json').write_text(json.dumps({'drivers': {'BBB': previous}}), encoding='utf-8')
    assert not career.run(2026, out_dir=out, api=FakeApi(fail={'drivers/bbb'}), log=lambda m: None)
    drivers = json.loads((out / 'career.json').read_text(encoding='utf-8'))['drivers']
    assert drivers['BBB'] == {**previous, 'stale': True}
    assert drivers['AAA']['stale'] is False
    # a driver with no previous values is published as unknown, not as zeros
    (out / 'career.json').unlink()
    career.run(2026, out_dir=out, api=FakeApi(fail={'drivers/bbb'}), log=lambda m: None)
    b = json.loads((out / 'career.json').read_text(encoding='utf-8'))['drivers']['BBB']
    assert b['stale'] is True and b['wins'] is None and b['starts'] is None


def test_everything_down_leaves_the_file_alone(tmp_path):
    out = season(tmp_path)
    (out / 'career.json').write_text('{"drivers": {}}', encoding='utf-8')
    assert not career.run(2026, out_dir=out, api=FakeApi(fail={'2026/drivers', 'drivers/'}), log=lambda m: None)
    assert (out / 'career.json').read_text(encoding='utf-8') == '{"drivers": {}}'


def test_throttling_stops_asking(tmp_path):
    api = FakeApi(throttle={'drivers/aaa'})
    career.run(2026, out_dir=season(tmp_path), api=api, log=lambda m: None)
    drivers = json.loads((tmp_path / 'career.json').read_text(encoding='utf-8'))['drivers']
    assert drivers['AAA']['stale'] and drivers['BBB']['stale']
    assert not any('drivers/bbb' in p for p in api.paths)
