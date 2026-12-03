"""
Pitlane Live race data pipeline.

Builds compact static JSON for every race weekend into frontend/public/data/
(served by Vercel's CDN). Standalone: imports nothing from backend/.
File shapes are documented in pipeline/SCHEMA.md.

    python pipeline/build.py --year 2026 --round 14      # one event
    python pipeline/build.py --year 2026                 # every completed event not built yet
    python pipeline/build.py --year 2024 --year 2025 --year 2026 --skip-existing   # backfill
    python pipeline/build.py --manifest-only             # rebuild manifest.json from disk

Every build ends with pipeline/season.py, which rebuilds {year}/season.json.

    --force            rebuild sessions that are already on disk
    --sessions R,Q     limit sessions (R Race, Q Qualifying, S Sprint, SQ Sprint Qualifying)
    --source auto      auto (default): FastF1 for sessions already in the local FastF1 cache,
                       OpenF1 for everything else. Or force fastf1 / openf1.

The data comes from a source in pipeline/sources/ (see base.py for the contract).
FastF1's raw cache lives in $FASTF1_CACHE (default .fastf1-cache/), OpenF1 responses in
$OPENF1_CACHE (default .openf1-cache/). FastF1 never downloads in auto mode or in CI.
"""

import argparse
import json
import os
import shutil
import sys
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))   # for `sources`, `validate`

from model.tyre_model import build_tyre_model  # noqa: E402
from validate import validate_session  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / 'frontend' / 'public' / 'data'
SCHEMA_VERSION = 1
COMPLETED_AFTER = timedelta(hours=3)   # session start + 3h = data should be published

# code -> (FastF1 session name, output folder)
SESSIONS = {
    'Q':  ('Qualifying',        'quali'),
    'SQ': ('Sprint Qualifying', 'sprint_quali'),
    'S':  ('Sprint',            'sprint'),
    'R':  ('Race',              'race'),
}
# 2023 called Sprint Qualifying the "Sprint Shootout"
SESSION_ALIASES = {'Sprint Shootout': 'Sprint Qualifying'}

TRACK_STATUS = {
    '1': 'green', '2': 'yellow', '4': 'sc', '5': 'red', '6': 'vsc', '7': 'vsc_ending',
}

LAPS_COLUMNS = [
    'driver', 'team', 'lap', 'lap_time_s', 'sector1_s', 'sector2_s', 'sector3_s',
    'compound', 'tyre_life', 'stint', 'fresh_tyre', 'pit_in', 'pit_out', 'position',
    'track_status', 'is_accurate', 'deleted', 'pit_stop',
]

# The only compound names the output files use
COMPOUNDS = ('SOFT', 'MEDIUM', 'HARD', 'INTERMEDIATE', 'WET', 'UNKNOWN')


def log(msg):
    print(msg, flush=True)


# ── small value helpers ───────────────────────────────────────────────────────

def rnd(v, digits):
    """Rounded float, or None for NaN/None."""
    if v is None or pd.isna(v):
        return None
    return round(float(v), digits)


def secs(v):
    """Timedelta -> seconds (3 decimals), or None."""
    if v is None or pd.isna(v):
        return None
    return round(v.total_seconds(), 3)


def as_int(v):
    return None if v is None or pd.isna(v) else int(v)


def as_bool(v):
    return False if v is None or pd.isna(v) else bool(v)


def as_str(v):
    return None if v is None or pd.isna(v) else str(v)


def utc_iso(v):
    """Naive-UTC or aware timestamp -> '2025-06-01T13:00:00Z', or None."""
    if v is None or pd.isna(v):
        return None
    ts = pd.Timestamp(v)
    ts = ts.tz_localize('UTC') if ts.tzinfo is None else ts.tz_convert('UTC')
    return ts.strftime('%Y-%m-%dT%H:%M:%SZ')


def now_iso():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def write_json(path, obj):
    """Compact JSON, written to .tmp then atomically moved into place."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(obj, f, separators=(',', ':'), allow_nan=False)
    os.replace(tmp, path)


def read_json(path):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return None


# ── lap <-> session time ──────────────────────────────────────────────────────

def leader_lap_ends(laps):
    """Session time (s) at which the first car completed each lap, in lap order."""
    ends = laps.dropna(subset=['Time', 'LapNumber']).groupby('LapNumber')['Time'].min()
    return ends.sort_index().dt.total_seconds().to_numpy()


def lap_at(t, lap_ends):
    """Lap the leader was on at session time t (seconds). Clamped to the race distance."""
    if len(lap_ends) == 0:
        return 1
    return min(int(np.searchsorted(lap_ends, t)) + 1, len(lap_ends))


# ── lap preparation (both sources) ────────────────────────────────────────────

def canon_compound(value):
    """One of COMPOUNDS. Anything else ('nan', 'None', None, 'TEST_UNKNOWN') is 'UNKNOWN'."""
    name = '' if value is None or (not isinstance(value, str) and pd.isna(value)) else str(value).upper()
    return name if name in COMPOUNDS else 'UNKNOWN'


def mark_pit_stops(laps):
    """
    THE definition of a pit stop, for both sources: True on the lap a driver pitted at the
    end of. That is an in-lap followed by an out-lap or by a new stint, or an out-lap on a
    new stint whose in-lap flag is missing. An in-lap with no lap after it is a retirement
    in the pits, and a new stint with neither flag is a data glitch: neither is a stop.
    """
    laps = laps.sort_values(['Driver', 'LapNumber'])
    by_driver = laps.groupby('Driver', sort=False)
    follows = by_driver['LapNumber'].shift(-1) == laps['LapNumber'] + 1
    next_out = follows & by_driver['PitOutTime'].shift(-1).notna()
    next_stint = by_driver['Stint'].shift(-1)
    new_stint = follows & next_stint.notna() & laps['Stint'].notna() & (next_stint != laps['Stint'])
    is_in = laps['PitInTime'].notna()
    return ((is_in & (next_out | new_stint)) | (next_out & new_stint)).reindex(laps.index)


def prepare_laps(laps, start=None, extra_compounds=None):
    """
    The source's lap frame, cleaned the same way for both sources:
    - a lap 1 pit entry from before lights out (`start`, a Timedelta) is dropped: the car
      was on its way to the grid, it did not go through the pit lane in the race;
    - compounds are one of COMPOUNDS; an unknown one is taken from `extra_compounds`
      ({(driver, lap): compound}) when given, then from the other laps of the same stint;
    - PitStop is added (see mark_pit_stops).
    """
    laps = pd.DataFrame(laps).copy()
    if start is not None:
        early = (laps['LapNumber'] == 1) & laps['PitInTime'].notna() & (laps['PitInTime'] < start)
        laps.loc[early, 'PitInTime'] = pd.NaT
    if 'Compound' not in laps.columns:
        laps['Compound'] = None
    compound = laps['Compound'].map(canon_compound)
    if extra_compounds:
        extra = pd.Series([canon_compound(extra_compounds.get((d, int(n)))) if pd.notna(n) else 'UNKNOWN'
                           for d, n in zip(laps['Driver'], laps['LapNumber'])], index=laps.index)
        compound = compound.where(compound != 'UNKNOWN', extra)
    known = compound.where(compound != 'UNKNOWN')
    in_stint = laps['Stint'].notna()
    if in_stint.any():
        stint_compound = known[in_stint].groupby([laps['Driver'][in_stint], laps['Stint'][in_stint]]) \
                                        .transform(lambda c: c.mode().iloc[0] if c.notna().any() else None)
        known = known.where(known.notna(), stint_compound)
    laps['Compound'] = known.fillna('UNKNOWN')
    laps['PitStop'] = mark_pit_stops(laps)
    return laps


# ── replay.json ───────────────────────────────────────────────────────────────

SPEED_COLS = ['SpeedI1', 'SpeedI2', 'SpeedFL', 'SpeedST']


def build_replay_laps(laps, total_laps):
    """Lap-by-lap leaderboard, same shape the old process_race_telemetry produced
    (lap_time is seconds as a number here, not a pandas timedelta string)."""
    by_lap = {int(n): g for n, g in laps.dropna(subset=['LapNumber']).groupby('LapNumber')}
    out = []
    for n in range(1, total_laps + 1):
        rows = []
        for lap in (by_lap[n].to_dict('records') if n in by_lap else []):
            # LapTime is NaN on lap 1 and on SC/red-flag laps; the driver still has a position.
            if pd.isna(lap['Position']) and pd.isna(lap['Time']):
                continue
            speeds = [float(lap[c]) for c in SPEED_COLS if pd.notna(lap.get(c)) and float(lap[c]) > 0]
            rows.append({
                'driver':    lap['Driver'],
                'team':      lap['Team'],
                'position':  as_int(lap['Position']),
                'lap_time':  secs(lap['LapTime']),
                'compound':  canon_compound(lap['Compound']),
                'tire_life': as_int(lap['TyreLife']) or 0,
                'pit_out':   pd.notna(lap.get('PitOutTime')),
                'pit_in':    pd.notna(lap.get('PitInTime')),
                'avg_speed': round(sum(speeds) / len(speeds), 1) if speeds else None,
                'max_speed': round(max(speeds), 1) if speeds else None,
                '_end':      lap['Time'] if pd.notna(lap['Time']) else None,
            })
        rows.sort(key=lambda d: d['position'] or 999)
        leader_end = rows[0]['_end'] if rows else None
        for i, d in enumerate(rows):
            end = d.pop('_end')
            gap = (end - leader_end).total_seconds() if i and end is not None and leader_end is not None else -1
            d['gap'] = f'+{gap:.3f}s' if gap >= 0 else 'LEADER'
        out.append({'lap_number': n, 'drivers': rows})
    return out


# ── laps.json ─────────────────────────────────────────────────────────────────

def build_laps_table(laps):
    """One row per driver per lap, columnar: {"columns": [...], "rows": [[...], ...]}."""
    rows = []
    if 'PitStop' not in laps.columns:
        laps = laps.assign(PitStop=mark_pit_stops(laps))
    for lap in laps.sort_values(['LapNumber', 'Position']).to_dict('records'):
        if pd.isna(lap['LapNumber']):
            continue
        rows.append([
            lap['Driver'],
            lap['Team'],
            int(lap['LapNumber']),
            secs(lap['LapTime']),
            secs(lap.get('Sector1Time')),
            secs(lap.get('Sector2Time')),
            secs(lap.get('Sector3Time')),
            canon_compound(lap.get('Compound')),
            as_int(lap.get('TyreLife')),
            as_int(lap.get('Stint')),
            as_bool(lap.get('FreshTyre')),
            pd.notna(lap.get('PitInTime')),
            pd.notna(lap.get('PitOutTime')),
            as_int(lap.get('Position')),
            as_str(lap.get('TrackStatus')),
            as_bool(lap.get('IsAccurate')),
            as_bool(lap.get('Deleted')),
            as_bool(lap.get('PitStop')),
        ])
    return {'columns': LAPS_COLUMNS, 'rows': rows}


# ── results.json ──────────────────────────────────────────────────────────────

def build_results(results, quali=False):
    out = []
    for r in results.to_dict('records'):
        color = as_str(r.get('TeamColor'))
        row = {
            'driver':              r['Abbreviation'],
            'number':              as_str(r.get('DriverNumber')),
            'team':                as_str(r.get('TeamName')),
            'team_color':          f'#{color}' if color else None,
            'position':            as_int(r.get('Position')),
            'classified_position': as_str(r.get('ClassifiedPosition')),
            'grid_position':       as_int(r.get('GridPosition')),
            'status':              as_str(r.get('Status')),
            'points':              rnd(r.get('Points'), 1),
            'laps':                as_int(r.get('Laps')),
            'time_s':              secs(r.get('Time')),
        }
        if quali:
            row.update(q1_s=secs(r.get('Q1')), q2_s=secs(r.get('Q2')), q3_s=secs(r.get('Q3')))
        out.append(row)
    return out


# ── track_status.json ─────────────────────────────────────────────────────────

def build_track_status(track_status, lap_ends, start_s=0.0, end_s=None):
    """
    Consecutive track status periods; each runs until the next status change.
    `start_s` is lights out and `end_s` the moment the last car finished, both in the
    source's session time. The output times are seconds from lights out: what happened
    before the start is dropped (the status at lights out starts at 0), and the last
    period ends when the race does. So every period has 0 <= start <= end.
    """
    times = [t.total_seconds() for t in track_status['Time']]
    if end_s is None:
        end_s = max([*times, *lap_ends, start_s])
    periods = []
    for i, (t, status, message) in enumerate(zip(times, track_status['Status'], track_status['Message'])):
        end = min(times[i + 1], end_s) if i + 1 < len(times) else end_s
        if end <= start_s and i + 1 < len(times):
            continue                                  # over before lights out
        if t > end_s and periods:
            continue                                  # after the last car finished
        t = min(max(t, start_s), end_s)
        end = max(end, t)
        periods.append({
            'status':       TRACK_STATUS.get(str(status), 'unknown'),
            'message':      as_str(message),
            'start_lap':    lap_at(t, lap_ends),
            'end_lap':      lap_at(end, lap_ends),
            'start_time_s': round(t - start_s, 3),
            'end_time_s':   round(end - start_s, 3),
        })
    return periods


def build_sc_periods(messages, last_lap):
    """Safety Car / VSC deployments from race control messages, with start and end lap."""
    periods, current = [], None
    for m in messages.to_dict('records'):
        text = str(m.get('Message', '')).upper()
        lap = as_int(m.get('Lap'))
        if text.startswith('RED FLAG') and current:   # a red flag ends the Safety Car period
            current['end_lap'] = lap
            current = None
        if 'SAFETY CAR' not in text and 'VSC' not in text:
            continue
        virtual = 'VIRTUAL' in text or 'VSC' in text  # 2026 messages say "VSC DEPLOYED"
        if 'DEPLOYED' in text:
            if current is None:
                current = {'type': 'vsc' if virtual else 'sc', 'start_lap': lap, 'end_lap': None}
                periods.append(current)
            elif not virtual:
                current['type'] = 'sc'          # VSC upgraded to a full Safety Car
        elif current and ('IN THIS LAP' in text or 'ENDING' in text):
            current['end_lap'] = lap
            current = None
    for p in periods:
        if p['end_lap'] is None:                # still out at the flag
            p['end_lap'] = last_lap
    return periods


# ── weather.json ──────────────────────────────────────────────────────────────

def weather_summary(weather):
    """The block the old processed JSON carried: conditions at the end of the session."""
    if weather is None or weather.empty:
        return None
    w = weather.iloc[-1]
    return {
        'track_temp':     rnd(w['TrackTemp'], 1),
        'air_temp':       rnd(w['AirTemp'], 1),
        'humidity':       rnd(w['Humidity'], 1),
        'wind_speed':     rnd(w['WindSpeed'], 1),
        'wind_direction': as_int(w['WindDirection']),
        'rainfall':       as_bool(w['Rainfall']),
    }


def build_weather(weather, lap_ends):
    """Per-lap weather: the sample nearest to the moment the leader finished each lap."""
    rows = []
    if weather is not None and not weather.empty:
        times = weather['Time'].dt.total_seconds().to_numpy()
        for i, end in enumerate(lap_ends):
            w = weather.iloc[int(np.abs(times - end).argmin())]
            rows.append([i + 1, rnd(w['TrackTemp'], 1), rnd(w['AirTemp'], 1),
                         rnd(w['Humidity'], 1), as_bool(w['Rainfall'])])
    return {
        'summary': weather_summary(weather),
        'laps': {'columns': ['lap', 'track_temp', 'air_temp', 'humidity', 'rainfall'], 'rows': rows},
    }


# ── pit_loss.json ─────────────────────────────────────────────────────────────

MIN_STINT_GREEN_LAPS = 3
MAX_NORMAL_STOP_S = 60        # a green stop that cost more was a repair or a penalty, not a tyre stop
MAX_STATIONARY_S = 10         # longer in the box = a repair or a served penalty, not a tyre stop


def stop_condition(in_status, out_status):
    """'green', 'sc', 'vsc' or None from the track status strings of the in-lap and out-lap.
    SC and VSC only count when BOTH laps saw it (and no red flag): a stop that starts under
    green and ends under the Safety Car is neither a green stop nor a Safety Car stop."""
    both = in_status + out_status
    if '5' in both:
        return None
    if in_status == '1' and out_status == '1':
        return 'green'
    if '4' in in_status and '4' in out_status:
        return 'sc'
    if '4' not in both and any(c in in_status for c in '67') and any(c in out_status for c in '67'):
        return 'vsc'
    return None


def build_pit_loss(laps, prior=None):
    """
    Measured cost of a pit stop (a stop is whatever mark_pit_stops says).
    Green: (in-lap + out-lap) - 2 x the driver's median green lap of the stint that ended
    with the stop. "Green" = TrackStatus is exactly '1' for the whole lap.
    Safety Car and VSC, separately: (in-lap + out-lap) minus the same two laps of the cars
    that stayed out under the same conditions, i.e. how much further behind them the stop
    left the car. Only stops with both laps under the SC (or both under the VSC) count.
    A median needs 2 stops and must be positive and no more than the green loss; otherwise
    it is null (too few cars to compare with, or the field was still bunching up).
    A stop that cost more than MAX_NORMAL_STOP_S under green, or sat in the box longer than
    MAX_STATIONARY_S (when the source has stop times), was a repair or a penalty: 'slow',
    left out of every median.
    prior: (seconds, 'YYYY Rn') used as the green median when no clean green stop was
    measured, e.g. the last race at the same circuit (see circuit_pit_loss).
    """
    laps = laps.dropna(subset=['LapNumber']).copy()
    if 'PitStop' not in laps.columns:
        laps['PitStop'] = mark_pit_stops(laps)
    laps['_s'] = laps['LapTime'].dt.total_seconds()
    laps['_status'] = laps['TrackStatus'].fillna('').astype(str)
    on_track = laps['PitInTime'].isna() & laps['PitOutTime'].isna() & laps['_s'].notna()
    clean = laps[(laps['_status'] == '1') & on_track]

    # Cars that stayed out: (driver, lap N) -> (lap N + lap N+1 time, condition of the pair)
    by_key = {(l['Driver'], int(l['LapNumber'])): l for l in laps[on_track].to_dict('records')}
    stayed_out = {}
    for (driver, n), first in by_key.items():
        second = by_key.get((driver, n + 1))
        if second is not None:
            cond = stop_condition(first['_status'], second['_status'])
            stayed_out.setdefault((n, cond), []).append(first['_s'] + second['_s'])

    stops = []
    for driver, dl in laps.groupby('Driver'):
        by_lap = {int(l['LapNumber']): l for l in dl.to_dict('records')}
        driver_clean = clean[clean['Driver'] == driver]
        for n, in_lap in sorted(by_lap.items()):
            out_lap = by_lap.get(n + 1)
            if not in_lap['PitStop'] or out_lap is None:
                continue
            if n == 1 or pd.isna(in_lap['_s']) or pd.isna(out_lap['_s']):
                continue                             # lap 1 = standing start + damage stops
            condition = stop_condition(in_lap['_status'], out_lap['_status'])
            if condition is None:
                continue
            if condition == 'green':
                ref = driver_clean[driver_clean['Stint'] == in_lap['Stint']]['_s']
                if len(ref) < MIN_STINT_GREEN_LAPS:  # stint too short/neutralised: use the whole race
                    ref = driver_clean['_s']
                if ref.empty:
                    continue
                ref_s = float(ref.median())
            else:
                pairs = stayed_out.get((n, condition))
                if not pairs:
                    continue
                ref_s = float(np.median(pairs)) / 2
            loss = in_lap['_s'] + out_lap['_s'] - 2 * ref_s
            stationary = in_lap.get('StopDuration')
            if ((condition == 'green' and loss > MAX_NORMAL_STOP_S)
                    or (stationary is not None and pd.notna(stationary) and stationary > MAX_STATIONARY_S)):
                condition = 'slow'
            stops.append({
                'driver':     driver,
                'lap':        n,
                'in_lap_s':   round(in_lap['_s'], 3),
                'out_lap_s':  round(out_lap['_s'], 3),
                'ref_lap_s':  round(ref_s, 3),
                'loss_s':     round(loss, 3),
                'condition':  condition,
            })

    stops.sort(key=lambda s: (s['lap'], s['driver']))
    losses = {c: [s['loss_s'] for s in stops if s['condition'] == c] for c in ('green', 'sc', 'vsc')}
    green = round(float(np.median(losses['green'])), 3) if losses['green'] else None
    green_from = None
    if green is None and prior:
        green, green_from = prior

    def neutralised(values):
        if len(values) < 2:
            return None
        median = round(float(np.median(values)), 3)
        return median if median > 0 and (green is None or median <= green) else None

    return {
        'median_loss_s':     green,
        'median_loss_from':  green_from,
        'median_loss_sc_s':  neutralised(losses['sc']),
        'median_loss_vsc_s': neutralised(losses['vsc']),
        'green_stops':       len(losses['green']),
        'sc_stops':          len(losses['sc']),
        'vsc_stops':         len(losses['vsc']),
        'stops':             stops,
    }


def circuit_pit_loss(circuit, year, round_num, out_dir=None):
    """(green median, 'YYYY Rn') of the latest earlier race at this circuit that measured
    one, or None. For a race where no stop was made under clean green laps."""
    best = None
    for path in (out_dir or OUT_DIR).glob('*/*/event.json'):
        ev = read_json(path) or {}
        if not circuit or ev.get('circuit') != circuit or (ev['year'], ev['round']) >= (year, round_num):
            continue
        pl = read_json(path.parent / 'race' / 'pit_loss.json') or {}
        if pl.get('green_stops') and pl.get('median_loss_s') is not None and (best is None or (ev['year'], ev['round']) > best[0]):
            best = ((ev['year'], ev['round']), pl['median_loss_s'])
    return (best[1], f'{best[0][0]} R{best[0][1]}') if best else None


# ── telemetry resampling (circuit.json, quali/fastest) ────────────────────────

def resample_by_distance(tel, step, linear=(), nearest=()):
    """
    Resample telemetry onto a fixed distance grid (0, step, 2*step, ... metres).
    `linear` columns are interpolated; `nearest` columns (gear, DRS, brake) take the
    value of the closest original sample. Returns {'distance': [...], col: [...]}.
    """
    tel = tel.dropna(subset=['Distance']).drop_duplicates(subset='Distance').sort_values('Distance')
    dist = tel['Distance'].to_numpy(dtype=float)
    if len(dist) < 2:
        return {'distance': [], **{c: [] for c in (*linear, *nearest)}}
    grid = np.arange(0, dist[-1], step)
    out = {'distance': grid}
    for col in linear:
        out[col] = np.interp(grid, dist, tel[col].to_numpy(dtype=float))
    if nearest:
        right = np.clip(np.searchsorted(dist, grid), 1, len(dist) - 1)
        idx = np.where(grid - dist[right - 1] <= dist[right] - grid, right - 1, right)
        for col in nearest:
            out[col] = tel[col].to_numpy()[idx]
    return out


def build_circuit(source, name):
    """Track outline from the fastest race lap (one point per ~10 m) plus corner markers."""
    tel = source.circuit_outline()
    rs = resample_by_distance(tel, 10, linear=('X', 'Y', 'Speed'))
    if len(rs['distance']) < 100:
        raise ValueError('no lap with position telemetry')
    points = [
        {'x': round(float(x), 1), 'y': round(float(y), 1), 'distance': int(d), 'speed': round(float(s), 1)}
        for d, x, y, s in zip(rs['distance'], rs['X'], rs['Y'], rs['Speed'])
    ]
    corners, rotation = [], None
    try:
        corner_rows, rotation = source.circuit_info()
        rotation = rnd(rotation, 1)
        corners = [{
            'number':   as_int(c['Number']),
            'letter':   as_str(c['Letter']) or '',
            'x':        rnd(c['X'], 1),
            'y':        rnd(c['Y'], 1),
            'distance': rnd(c['Distance'], 1),
            'angle':    rnd(c['Angle'], 1),
        } for c in corner_rows.to_dict('records')]
        for c in corners:
            if c['distance'] is None and c['x'] is not None:     # source gave no distance: nearest outline point
                nearest = min(points, key=lambda p: (p['x'] - c['x']) ** 2 + (p['y'] - c['y']) ** 2)
                c['distance'] = float(nearest['distance'])
    except Exception as e:
        # MultiViewer is sometimes down: the same circuit's last outline has the same frame
        rotation, corners = earlier_circuit(source.event()['circuit'])
        log(f'    WARNING circuit_info unavailable ({e}); '
            + (f'rotation and corners from an earlier race here' if rotation is not None else 'no rotation or corners'))
    return {
        'name':           name,
        'driver':         tel.attrs.get('driver'),
        'lap_time_s':     secs(tel.attrs.get('lap_time')),
        'total_distance': points[-1]['distance'] if points else 0,
        'rotation':       rotation,
        'corners':        corners,
        'points':         points,
    }


def earlier_circuit(circuit, out_dir=None):
    """(rotation, corners) of the latest circuit.json at this circuit that has a rotation,
    or (None, [])."""
    found = []
    for path in (out_dir or OUT_DIR).glob('*/*/event.json'):
        ev = read_json(path) or {}
        c = read_json(path.parent / 'circuit.json') or {}
        if circuit and ev.get('circuit') == circuit and c.get('rotation') is not None:
            found.append(((ev['year'], ev['round']), c['rotation'], c.get('corners') or []))
    return max(found)[1:] if found else (None, [])


def build_quali_fastest(source):
    """{driver: fastest-lap telemetry on a 5 m grid} for every driver with a timed lap."""
    out = {}
    for driver in source.drivers()['Driver']:
        try:
            got = source.fastest_lap_telemetry(driver)
            if got is None:
                continue
            info, tel = got
            rs = resample_by_distance(tel, 5, linear=('Speed', 'Throttle'),
                                      nearest=('Brake', 'nGear', 'DRS'))
        except Exception as e:
            log(f'    {driver}: no fastest-lap telemetry ({e})')
            continue
        if not len(rs['distance']):
            continue
        out[driver] = {
            'driver':     driver,
            'team':       info['team'],
            'lap_time_s': secs(info['lap_time']),
            'segment':    info['segment'],
            'compound':   as_str(info['compound']),
            'step_m':     5,               # point i is at i * step_m metres; no distance array
            'speed':      [round(float(v), 1) for v in rs['Speed']],
            'throttle':   [int(round(v)) for v in rs['Throttle']],
            'brake':      [int(v) for v in rs['Brake']],
            'n_gear':     [int(v) for v in rs['nGear']],
            'drs':        [int(v) for v in rs['DRS']],
        }
    return out


# ── schedule / event ──────────────────────────────────────────────────────────

def event_sessions(event):
    """{code: start time (aware UTC)} for the sessions of this weekend we know how to build."""
    by_name = {name: code for code, (name, _) in SESSIONS.items()}
    found = {}
    for i in range(1, 6):
        name = event.get(f'Session{i}')
        start = event.get(f'Session{i}DateUtc')
        code = by_name.get(SESSION_ALIASES.get(name, name))
        if code and start is not None and pd.notna(start):
            ts = pd.Timestamp(start)
            found[code] = (ts.tz_localize('UTC') if ts.tzinfo is None else ts.tz_convert('UTC')).to_pydatetime()
    return found


def completed_sessions(event, now=None):
    """Session codes whose start + 3h is in the past, in build order (Q, SQ, S, R)."""
    now = now or datetime.now(timezone.utc)
    starts = event_sessions(event)
    return [c for c in SESSIONS if c in starts and starts[c] + COMPLETED_AFTER < now]


def built_sessions(event_dir):
    """Session codes already on disk. results.json is written last, so it marks a full build."""
    return [c for c, (_, folder) in SESSIONS.items() if (event_dir / folder / 'results.json').exists()]


def write_event(event_dir, year, event, total_laps=None, circuit=None, source=None):
    prev = read_json(event_dir / 'event.json') or {}
    write_json(event_dir / 'event.json', {
        'year':       year,
        'round':      int(event['RoundNumber']),
        'name':       event['EventName'],
        'country':    event['Country'],
        'location':   event['Location'],
        'circuit':    circuit or prev.get('circuit'),
        'date':       pd.Timestamp(event['EventDate']).strftime('%Y-%m-%d'),
        'format':     event['EventFormat'],
        'total_laps': total_laps or prev.get('total_laps'),
        'sessions':   {c: utc_iso(t) for c, t in event_sessions(event).items()},
        'source':     {**prev.get('source', {}), **(source or {})},   # session code -> fastf1 | openf1
        'built_at':   now_iso(),
    })


def rebuild_manifest(out_dir=None):
    """manifest.json from the event folders on disk, newest first."""
    out_dir = out_dir or OUT_DIR
    events = []
    for path in out_dir.glob('*/*/event.json'):
        ev = read_json(path)
        sessions = built_sessions(path.parent)
        if not ev or not sessions:
            continue
        events.append({
            'year': ev['year'], 'round': ev['round'], 'name': ev['name'],
            'country': ev['country'], 'location': ev['location'], 'date': ev['date'],
            'format': ev['format'], 'sessions': sessions,
            'source': {c: ev.get('source', {}).get(c) for c in sessions},
            'built_at': ev['built_at'],
        })
    events.sort(key=lambda e: (e['year'], e['round']), reverse=True)
    from model.validate_model import sessions as model_sessions, summary as model_summary
    tyre_model = model_summary(model_sessions(out_dir))   # headline validation numbers across all races
    prev = read_json(out_dir / 'manifest.json') or {}
    if (prev.get('events') == events and prev.get('schema_version') == SCHEMA_VERSION
            and prev.get('tyre_model') == tyre_model):
        return prev                              # nothing changed: keep generated_at, no git diff
    manifest = {'generated_at': now_iso(), 'schema_version': SCHEMA_VERSION, 'events': events,
                'tyre_model': tyre_model}
    write_json(out_dir / 'manifest.json', manifest)
    return manifest


# ── building one session ──────────────────────────────────────────────────────

def pick_source(choice, year, round_num, code):
    """'auto' = FastF1 when the session is already in the local FastF1 cache, else OpenF1."""
    if choice != 'auto':
        return choice
    from sources.fastf1_source import session_is_cached
    return 'fastf1' if session_is_cached(year, round_num, code) else 'openf1'


def make_source(kind, choice, year, event, code):
    round_num = int(event['RoundNumber'])
    if kind == 'fastf1':
        from sources.fastf1_source import FastF1Source
        # Only an explicit --source fastf1 outside CI may download; F1's archive needs a login anyway.
        offline = choice != 'fastf1' or bool(os.getenv('CI'))
        return FastF1Source(year, round_num, code, log=log, offline=offline)
    from sources.openf1_source import OpenF1Source
    return OpenF1Source(year, round_num, code, event_sessions(event)[code], log=log)


def build_race_like(source, year, event, out, code):
    """Write every file of a race or sprint into the folder `out` (circuit.json included)."""
    start = source.race_start()
    laps = prepare_laps(source.laps(), start)
    if (laps['Compound'] == 'UNKNOWN').any() and source.name != 'openf1':
        # FastF1 lost the tyre data of some cars: OpenF1's stints may still have it
        from sources.openf1_source import stint_compounds
        extra = stint_compounds(year, int(event['RoundNumber']), code, event_sessions(event)[code], log=log)
        if extra:
            laps = prepare_laps(source.laps(), start, extra)
    unknown = int((laps['Compound'] == 'UNKNOWN').sum())
    if unknown:
        log(f'    {unknown} lap(s) with an unknown compound')
    total_laps = int(source.event()['total_laps'])
    lap_ends = leader_lap_ends(laps)
    weather = source.weather()

    write_json(out / 'replay.json', {
        'year':       year,
        'round':      int(event['RoundNumber']),
        'name':       event['EventName'],
        'circuit':    event['Location'],
        'date':       event['EventDate'].isoformat(),
        'total_laps': total_laps,
        'weather':    weather_summary(weather),
        'laps':       build_replay_laps(laps, total_laps),
    })
    laps_table = build_laps_table(laps)
    write_json(out / 'laps.json', laps_table)
    write_json(out / 'track_status.json', {
        'periods':    build_track_status(source.track_status(), lap_ends, start.total_seconds(),
                                         laps['Time'].max().total_seconds()),
        'sc_periods': build_sc_periods(source.race_control(), total_laps),
    })
    write_json(out / 'weather.json', build_weather(weather, lap_ends))
    prior = circuit_pit_loss(source.event()['circuit'], year, int(event['RoundNumber']))
    write_json(out / 'pit_loss.json', build_pit_loss(laps, prior))
    if code == 'R':
        try:
            write_json(out / 'circuit.json', build_circuit(source, event['EventName']))
        except Exception as e:
            log(f'    WARNING circuit.json skipped: {e}')
    results = build_results(source.results())
    write_json(out / 'tyre_model.json', build_tyre_model(laps_table, results))   # pipeline/model/MODEL.md
    write_json(out / 'results.json', results)     # last: marks the build complete
    return total_laps


def build_quali_like(source, out):
    for driver, data in build_quali_fastest(source).items():
        path = out / 'fastest' / f'{driver}.json'
        write_json(path, data)
        if path.stat().st_size > 60_000:
            log(f'    WARNING {path.name} is {path.stat().st_size // 1024} KB (budget 60 KB)')
    write_json(out / 'results.json', build_results(source.results(), quali=True))


def publish(tmp, final, event_dir):
    """Move a finished build into place. results.json goes last: it marks a complete build."""
    files = sorted((f for f in tmp.rglob('*') if f.is_file()), key=lambda f: f.name == 'results.json')
    for f in files:
        target = event_dir / f.name if f.name == 'circuit.json' else final / f.relative_to(tmp)
        target.parent.mkdir(parents=True, exist_ok=True)
        os.replace(f, target)
    shutil.rmtree(tmp, ignore_errors=True)


# ── quarantine ────────────────────────────────────────────────────────────────
# A race or sprint that fails validation is not published and is recorded here instead,
# so one bad session never fails the run. After MAX_ATTEMPTS it is no longer retried until
# its entry is deleted or the build runs with --force. The workflow commits this file and
# keeps one GitHub issue per entry (see .github/workflows/ingest.yml).

QUARANTINE_FILE = Path(__file__).resolve().parent / 'quarantine.json'
EVENTS_FILE = QUARANTINE_FILE.with_name('quarantine-events.json')   # this run's changes, for the workflow; not committed
MAX_ATTEMPTS = 10


def quarantine_key(year, round_num, code):
    return f'{year} R{round_num} {code}'


def quarantine_failed(q, events, year, round_num, code, reason):
    key, now = quarantine_key(year, round_num, code), now_iso()
    entry = q.get(key)
    if entry is None:
        q[key] = {'year': year, 'round': round_num, 'session': code, 'reason': reason,
                  'first_seen': now, 'last_seen': now, 'attempts': 1}
        events.append({'event': 'opened', 'session': key, 'reason': reason})
        return
    if entry['reason'] != reason:
        events.append({'event': 'changed', 'session': key, 'reason': reason, 'previous': entry['reason']})
    entry.update(reason=reason, last_seen=now, attempts=entry['attempts'] + 1)


def quarantine_released(q, events, year, round_num, code):
    if q.pop(quarantine_key(year, round_num, code), None) is not None:
        events.append({'event': 'released', 'session': quarantine_key(year, round_num, code)})


def merge_quarantine(artifacts_dir, path=QUARANTINE_FILE, events_path=EVENTS_FILE):
    """Publish job: fold each build job's quarantine-<year> artifact into the committed file.
    A job owns the entries of its own year only."""
    q, events = read_json(path) or {}, []
    for d in sorted(Path(artifacts_dir).glob('quarantine-*')):
        year = int(d.name.split('-')[1])
        q = {k: v for k, v in q.items() if v['year'] != year}
        q.update({k: v for k, v in (read_json(d / 'quarantine.json') or {}).items() if v['year'] == year})
        events += read_json(d / 'quarantine-events.json') or []
    write_json(path, dict(sorted(q.items())))
    write_json(events_path, events)
    return q, events


def build_event(year, event, codes, force=False, source='auto', quarantine=None, events=None, outcomes=None):
    """
    Build the given session codes for one event. Returns (built codes, failed codes), where
    failed means the build crashed. A race or sprint that fails validation goes into
    `quarantine` (a dict like quarantine.json; changes are appended to `events`).
    `outcomes` collects (session, status, reason) for the run summary; status is one of
    built, quarantined, held, not ready, network, failed.
    """
    quarantine = {} if quarantine is None else quarantine
    events = [] if events is None else events
    outcomes = [] if outcomes is None else outcomes
    round_num = int(event['RoundNumber'])
    event_dir = OUT_DIR / str(year) / str(round_num)
    done = built_sessions(event_dir)
    built, failed = [], []
    for code in codes:
        key = quarantine_key(year, round_num, code)
        if code in done and not force:
            quarantine_released(quarantine, events, year, round_num, code)   # published by hand
            continue
        held = quarantine.get(key)
        if held and held['attempts'] >= MAX_ATTEMPTS and not force:
            outcomes.append((key, 'held', f'{held["attempts"]} failed attempts, not retried: {held["reason"]}'))
            continue
        kind = pick_source(source, year, round_num, code)
        log(f'  {key}: loading from {kind}...')
        try:
            src = make_source(kind, source, year, event, code)
            if not src.load():
                error = getattr(src, 'error', None)
                outcomes.append((key, 'network', error) if error else (key, 'not ready', 'source has no complete data yet'))
                continue
            folder = SESSIONS[code][1]
            total_laps = None
            # Built next to its final place, checked, and only then moved in: a session
            # that fails validation never replaces what is published.
            tmp = event_dir / f'.{folder}.building'
            shutil.rmtree(tmp, ignore_errors=True)
            if code in ('R', 'S'):
                laps_run = build_race_like(src, year, event, tmp, code)
                total_laps = laps_run if code == 'R' else None
                problems = validate_session(tmp)
                if problems:
                    shutil.rmtree(tmp, ignore_errors=True)
                    reason = '; '.join(problems)
                    quarantine_failed(quarantine, events, year, round_num, code, reason)
                    outcomes.append((key, 'quarantined', reason))
                    log(f'  {key}: INVALID, quarantined (attempt {quarantine[key]["attempts"]}): {reason}')
                    continue
            else:
                build_quali_like(src, tmp)
            publish(tmp, event_dir / folder, event_dir)
            write_event(event_dir, year, event, total_laps=total_laps,
                        circuit=src.event()['circuit'], source={code: src.name})
            built.append(code)
            quarantine_released(quarantine, events, year, round_num, code)
            outcomes.append((key, 'built', src.name))
            log(f'  {key}: built from {src.name}')
        except Exception as e:
            failed.append(code)
            outcomes.append((key, 'failed', f'{type(e).__name__}: {e}'))
            log(f'  {key}: FAILED\n{traceback.format_exc()}')
    return built, failed


def run_summary(outcomes, quarantine):
    """Markdown for $GITHUB_STEP_SUMMARY."""
    count = {s: sum(1 for _, st, _ in outcomes if st == s)
             for s in ('built', 'quarantined', 'held', 'not ready', 'network', 'failed')}
    lines = ['### Ingest', '', ', '.join(f'{n} {s}' for s, n in count.items()), '']
    if outcomes:
        lines += ['| Session | Result | Detail |', '|---|---|---|']
        lines += [f'| {k} | {st} | {str(why).replace("|", "/")} |' for k, st, why in outcomes]
    if quarantine:
        lines += ['', '**In quarantine** (pipeline/quarantine.json)', '',
                  '| Session | Attempts | First seen | Reason |', '|---|---|---|---|']
        lines += [f'| {k} | {v["attempts"]} | {v["first_seen"]} | {v["reason"]} |' for k, v in sorted(quarantine.items())]
    return '\n'.join(lines) + '\n'


# ── git change summary (used by the GitHub workflow) ──────────────────────────

def describe_changes(name_status_lines):
    """
    From `git diff --cached --name-status` lines, return (commit message, new races).
    New races are 'year/round' strings whose race/results.json was added.
    """
    folders = {folder: code for code, (_, folder) in SESSIONS.items()}
    events, new_races = {}, []
    for line in name_status_lines:
        parts = line.split()
        if len(parts) < 2:
            continue
        bits = parts[-1].replace('\\', '/').split('frontend/public/data/')[-1].split('/')
        if len(bits) < 3 or not (bits[0].isdigit() and bits[1].isdigit()):
            continue
        key = (int(bits[0]), int(bits[1]))
        events.setdefault(key, set())
        if bits[2] in folders:
            events[key].add(folders[bits[2]])
            if parts[0] == 'A' and bits[2:] == ['race', 'results.json']:
                new_races.append(f'{key[0]}/{key[1]}')
    labels = [
        f'{y} R{r} {",".join(c for c in SESSIONS if c in codes)}'.strip()
        for (y, r), codes in sorted(events.items())
    ]
    if not labels:
        quarantine = any(line.replace('\\', '/').endswith('pipeline/quarantine.json') for line in name_status_lines)
        standings = any(line.rstrip().endswith(('season.json', 'career.json')) for line in name_status_lines)
        message = ('data: update quarantine' if quarantine else
                   'data: refresh standings' if standings else 'data: refresh manifest')
    elif len(labels) <= 3:
        message = 'data: ' + '; '.join(labels)
    else:
        message = f'data: {len(labels)} events ({labels[0]} to {labels[-1]})'
    return message, new_races


# ── CLI ───────────────────────────────────────────────────────────────────────

def main(argv=None):
    p = argparse.ArgumentParser(description='Build static race data for Pitlane Live')
    p.add_argument('--year', type=int, action='append', dest='years',
                   help='Season to build (repeatable). Defaults to the current year.')
    p.add_argument('--round', type=int, dest='round_num', help='Only this round (needs one --year).')
    p.add_argument('--force', action='store_true', help='Rebuild sessions that already exist.')
    p.add_argument('--skip-existing', action='store_true',
                   help='Skip sessions already on disk. This is the default; the flag exists for backfill scripts.')
    p.add_argument('--sessions', help='Comma list of R,Q,S,SQ. Default: every session of the weekend.')
    p.add_argument('--source', choices=['auto', 'fastf1', 'openf1'], default='auto',
                   help='auto = FastF1 for sessions already in the local FastF1 cache, OpenF1 for the rest.')
    p.add_argument('--manifest-only', action='store_true', help='Only rebuild manifest.json from disk.')
    p.add_argument('--merge-quarantine', metavar='DIR',
                   help='Merge the quarantine-<year> artifacts in DIR into pipeline/quarantine.json.')
    p.add_argument('--describe-changes', action='store_true',
                   help='Read `git diff --cached --name-status` on stdin, print the commit message.')
    args = p.parse_args(argv)

    if args.describe_changes:
        message, new_races = describe_changes(sys.stdin.read().splitlines())
        print(message)
        if os.getenv('GITHUB_OUTPUT'):
            with open(os.environ['GITHUB_OUTPUT'], 'a') as f:
                f.write(f'message={message}\nnew_races={" ".join(new_races)}\n')
        return 0

    if args.merge_quarantine:
        q, events = merge_quarantine(args.merge_quarantine)
        log(f'quarantine: {len(q)} session(s), {len(events)} change(s) this run')
        return 0

    if args.manifest_only:
        log(f'manifest: {len(rebuild_manifest()["events"])} events')
        return 0

    years = args.years or [datetime.now(timezone.utc).year]
    if args.round_num and len(years) != 1:
        p.error('--round needs exactly one --year')
    wanted = [s.strip().upper() for s in args.sessions.split(',')] if args.sessions else list(SESSIONS)
    unknown = [s for s in wanted if s not in SESSIONS]
    if unknown:
        p.error(f'unknown session(s): {",".join(unknown)}')

    import fastf1
    from sources.fastf1_source import enable_cache
    enable_cache()

    quarantine, events, outcomes = read_json(QUARANTINE_FILE) or {}, [], []
    rounds_total = {}
    for year in years:
        log(f'== {year} ==')
        schedule = fastf1.get_event_schedule(year, include_testing=False)
        rounds_total[year] = len(schedule)
        for _, event in schedule.iterrows():
            round_num = int(event['RoundNumber'])
            if args.round_num and round_num != args.round_num:
                continue
            codes = [c for c in completed_sessions(event) if c in wanted]
            if not codes:
                if args.round_num:
                    log(f'  {year} R{round_num}: no completed sessions yet')
                continue
            build_event(year, event, codes, force=args.force, source=args.source,
                        quarantine=quarantine, events=events, outcomes=outcomes)

    write_json(QUARANTINE_FILE, dict(sorted(quarantine.items())))
    write_json(EVENTS_FILE, events)
    manifest = rebuild_manifest()
    import season   # standings, form and head-to-heads from the results now on disk (SCHEMA.md)
    season.run(rounds_total=rounds_total, log=log)
    status = [st for _, st, _ in outcomes]
    log(f'done: {status.count("built")} built, {status.count("quarantined")} quarantined, '
        f'{status.count("held")} held, {status.count("not ready")} not ready, {status.count("network")} '
        f'network errors, {status.count("failed")} crashed; manifest has {len(manifest["events"])} events')
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as f:
            f.write(run_summary(outcomes, quarantine))
    # Real errors only: a crash, or every session we tried could not be downloaded.
    # A quarantined session is not one: it is recorded and the rest is published.
    network_down = status and all(st == 'network' for st in status)
    return 1 if 'failed' in status or network_down else 0


if __name__ == '__main__':
    sys.exit(main())
