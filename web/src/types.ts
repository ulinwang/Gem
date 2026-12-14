export type Lang = 'zh' | 'en'
export type Row = {
  label: string
  value: number
  group?: string
  x?: number
  y?: number
  start?: number
  end?: number
  ids?: string[]
  [key: string]: any
}
export type GraphNode = {
  id: string
  label: string
  value: number
  group?: string
  year?: number
  ids?: string[]
  [key: string]: any
}
export type Edge = { source: string; target: string; value: number; ids?: string[]; [key: string]: any }
export type Panel = {
  id: string
  title: string
  title_en: string
  method: string
  method_en: string
  kind: string
  rows?: Row[]
  nodes?: GraphNode[]
  edges?: Edge[]
  directed?: boolean
  coverage?: number
}
export type Analysis = {
  sections: Record<string, Panel[]>
  metrics: Record<string, number | string | null>
  assignments: Record<string, string>
  query: Record<string, any>
}
export type Work = {
  id: string
  title: string
  publication_year: number
  abstract: string
  doi: string
  cited_by_count: number
  authors: string[]
  source: string
  [key: string]: any
}
export type Query = {
  question: string
  search: string
  example: string
  start: number
  end: number
  field: string
  types: string[]
  filters: string
  seed_id: string
  expansion: string
  sample: string
  semantic: boolean
  refine: boolean
  limit: number
  reference_limit: number
  language: Lang
  max_fulltext: number
  budget: number
  slice_years: number
  selection: string
  threshold: number
  pruning: string
  normalization: string
  counting: string
  similarity: number
  corpus: string
  exclude: string[]
  synonyms: Record<string, string>
  stopwords: string[]
}
export type Run = {
  id: string
  project: string
  created: string
  query: Query
  state: string
  progress: number
  ready: number
  count: number
  cost: string
  tokens: number
  job: string
  message: string
}
export type Version = { id: string; created: string; lang: Lang; markdown: string }
export type Endpoint = { url: string; model: string; configured?: boolean; key?: string; forget?: boolean }
export type Settings = {
  chat: Endpoint
  embed: Endpoint
  openalex_set: boolean
  openalex?: string
  forget_openalex?: boolean
}
export type T = (zh: string, en: string) => string
