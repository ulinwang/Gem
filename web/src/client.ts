import { create } from 'zustand'
import type { Lang, Query, Run, Settings } from './types'
export const root = '/api/v1'
export async function api<T = any>(path: string, body?: unknown, method?: string): Promise<T> {
  const r = await fetch(root + path, {
    method: method || (body === undefined ? 'GET' : 'POST'),
    headers: { 'Content-Type': 'application/json', 'X-Gem': '1' },
    body: JSON.stringify(body),
  })
  if (!r.ok) {
    const d = await r.json().catch(() => null)
    throw Error(d?.detail ?? 'HTTP ' + r.status)
  }
  return r.json()
}
export const defaults = (language: Lang): Query => ({
  question: '',
  search: '',
  example: '',
  start: 2015,
  end: new Date().getFullYear(),
  field: 'title_and_abstract',
  types: ['article', 'review', 'conference-paper'],
  filters: '',
  seed_id: '',
  expansion: 'citing',
  sample: 'stratified',
  semantic: false,
  refine: false,
  limit: 1000,
  reference_limit: 600,
  language,
  max_fulltext: 20,
  budget: 2500000,
  slice_years: 1,
  selection: 'top_n',
  threshold: 50,
  pruning: 'none',
  normalization: 'raw',
  counting: 'full',
  similarity: 0.8,
  corpus: 'core',
  exclude: [],
  synonyms: {},
  stopwords: [],
})
export const emptySettings: Settings = {
  chat: { url: '', model: '' },
  embed: { url: '', model: '' },
  openalex_set: false,
}
export const active = (r?: Run) => !!r && ['running', 'queued', 'stopping', 'cancelling'].includes(r.state)
export const locale = create<{ lang: Lang; setLang: (l: Lang) => void }>((set) => ({
  lang: localStorage.gemLang === 'en' ? 'en' : 'zh',
  setLang: (lang) => {
    localStorage.gemLang = lang
    set({ lang })
  },
}))
export function useText() {
  const lang = locale((s) => s.lang)
  return (zh: string, en: string) => (lang === 'zh' ? zh : en)
}
export const fmt = (n: number) => (Number.isFinite(n) ? n.toLocaleString('en-US') : '—')
