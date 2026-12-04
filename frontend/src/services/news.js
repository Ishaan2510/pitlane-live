import axios from 'axios'
import { API_ROOT } from '@/services/apiBase'

// GET /api/news, shared by the News page and The Grid; a failed request is retried next time
let pending = null
export function getNews({ fresh = false } = {}) {
  if (fresh || !pending) {
    pending = axios.get(`${API_ROOT}/news`).then(r => r.data)
    pending.catch(() => { pending = null })
  }
  return pending
}
