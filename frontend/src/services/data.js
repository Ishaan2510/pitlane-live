import { teamName } from '@/data/drivers'
// Static race data built by pipeline/build.py and served from the CDN under /data/.
// File shapes: pipeline/SCHEMA.md.

import { parseLaps } from '@/lib/laps'

const BASE = '/data/'
const SESSION_DIR = { R: 'race', Q: 'quali', S: 'sprint', SQ: 'sprint_quali' }

export function dataUrl(path) {
  return BASE + String(path).replace(/^\/+/, '')
}

// One request per file per page load. Failures are not cached, so a retry refetches.
const cache = new Map()

function getJson(path) {
  if (!cache.has(path)) {
    const request = fetch(dataUrl(path)).then(res => {
      // A missing file falls through to the SPA's index.html, so check the type too.
      const isJson = (res.headers.get('content-type') || '').includes('json')
      if (!res.ok || !isJson) throw new Error(`No static data at ${dataUrl(path)}`)
      return res.json()
    })
    request.catch(() => cache.delete(path))
    cache.set(path, request)
  }
  return cache.get(path)
}

export function getManifest() {
  return getJson('manifest.json')
}

export function getReplay(year, round) {
  return getJson(`${year}/${round}/race/replay.json`)
}

// Circuit and weather are optional extras: null when the file is missing.
export function getCircuit(year, round) {
  return getJson(`${year}/${round}/circuit.json`).catch(() => null)
}

export function getWeather(year, round) {
  return getJson(`${year}/${round}/race/weather.json`).catch(() => null)
}

// laps.json parsed once into typed per-driver arrays (src/lib/laps.js)
const parsedLaps = new Map()
export function getLaps(year, round) {
  const key = `${year}/${round}`
  if (!parsedLaps.has(key)) {
    const request = getJson(`${key}/race/laps.json`).then(parseLaps)
    request.catch(() => parsedLaps.delete(key))
    parsedLaps.set(key, request)
  }
  return parsedLaps.get(key)
}

// Optional extras as well: null when missing
export function getTrackStatus(year, round) {
  return getJson(`${year}/${round}/race/track_status.json`).catch(() => null)
}

export function getPitLoss(year, round) {
  return getJson(`${year}/${round}/race/pit_loss.json`).catch(() => null)
}

// The tyre degradation model (pipeline/model/MODEL.md); null when it has not been built
export function getTyreModel(year, round) {
  return getJson(`${year}/${round}/race/tyre_model.json`).catch(() => null)
}

export function getResults(year, round, session = 'R') {
  return getJson(`${year}/${round}/${SESSION_DIR[session] || session}/results.json`)
}

// Races that have a built Race session, newest first (the manifest's own order).
export function getRaces() {
  return getManifest().then(m => m.events.filter(e => e.sessions.includes('R')))
}

// Session coverage tags shown on race cards and in the Race Room header
const COVERAGE = [['R', 'RACE'], ['Q', 'QUALI'], ['S', 'SPRINT']]
export function coverageTags(event) {
  return COVERAGE.filter(([code]) => event.sessions.includes(code)).map(([, label]) => label)
}

// ── Season and career data (pipeline/season.py, pipeline/career.py) ──────────
// They change after every race. The last good copy is kept in localStorage, so a failed
// request still shows numbers, flagged `cached`, instead of an empty page.
const LOCAL_PREFIX = 'pitlane:data:'

function withLocalCopy(path) {
  return getJson(path).then(data => {
    try { localStorage.setItem(LOCAL_PREFIX + path, JSON.stringify(data)) } catch { /* storage full or blocked */ }
    return { data, cached: false }
  }, err => {
    let copy = null
    try { copy = JSON.parse(localStorage.getItem(LOCAL_PREFIX + path)) } catch { /* unreadable copy */ }
    if (copy) return { data: copy, cached: true }
    throw err
  })
}

// { data: season.json, cached } for one year
export function getSeason(year) {
  return withLocalCopy(`${year}/season.json`)
}

// { data: career.json, cached }
export function getCareer() {
  return withLocalCopy('career.json')
}

// Seasons with race data, newest first (from the manifest; the three we publish if it fails)
export function getSeasonYears() {
  return getManifest()
    .then(m => [...new Set(m.events.map(e => e.year))].sort((a, b) => b - a))
    .catch(() => [2026, 2025, 2024])
}

// The drivers who raced in the latest round of a season: the current line-up
export function currentLineup(season) {
  return season.drivers.filter(d => d.form.at(-1)?.round === season.through_round)
}

// "red-bull-racing": team names in URLs (?team=), from the display name ("haas")
export function teamSlug(team) {
  return String(teamName(team)).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')
}
