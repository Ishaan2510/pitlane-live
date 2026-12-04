import axios from 'axios'
import { API_ROOT } from '@/services/apiBase'

// GET /api/news, shared by the News page and The Grid; a failed request is retried next time.
// quiet: no cold-start overlay (The Grid's headlines are an extra, not the page)
let pending = null
export function getNews({ fresh = false, quiet = false } = {}) {
  if (fresh || !pending) {
    pending = axios.get(`${API_ROOT}/news`, { quiet }).then(r => r.data)
    pending.catch(() => { pending = null })
  }
  return pending
}
