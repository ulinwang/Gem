import type { Analysis, Panel, Work } from '../types'

export type Language = 'zh' | 'en'
export type Props = {
  page: string
  lang: Language
  analysis: Analysis
  works: Work[]
  onEvidence: (ids: string[], title: string) => void
  onStudy: (key: string) => void
  busy: boolean
  onPage: (page: string) => void
}
export type Row = NonNullable<Panel['rows']>[number]
export type Vertex = NonNullable<Panel['nodes']>[number]
export type Relation = NonNullable<Panel['edges']>[number]
export type Datum = Row | Vertex | Relation
export type ChartProps = {
  lang: Language
  panel: Panel
  select: (datum: Datum) => void
  selected?: Datum
  preview?: boolean
}
export const palette = [
  '#157360', '#d87955', '#668dbe', '#9a83b3', '#cf9f49', '#67afa6', '#3f617c',
  '#b26676', '#92a558', '#8c694c', '#4b8fad', '#b66c9f', '#73a585', '#c8997e',
]
export const ink = '#203634'
export const muted = '#627773'
export const hairline = '#e5ece9'
export const font = 'Inter, "PingFang SC", "Microsoft YaHei", system-ui, sans-serif'
export const t = (lang: Language, zh: string, en: string) => lang === 'zh' ? zh : en
export const titleOf = (p: Panel, lang: Language) => lang === 'en' && p.title_en ? p.title_en : p.title
export const methodOf = (p: Panel, lang: Language) => lang === 'en' && p.method_en ? p.method_en : p.method
export const format = (value: unknown): string => {
  if (value == null || value === '') return '—'
  if (typeof value === 'number') {
    if (!Number.isFinite(value)) return '—'
    if (value !== 0 && Math.abs(value) < 0.001) return value.toPrecision(3)
    return value.toLocaleString('en-US', {maximumFractionDigits: 4})
  }
  if (Array.isArray(value)) return value.join(', ')
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}
export const truncate = (value: string, length: number) => {
  let size = 0
  let str = ''
  for (const c of Array.from(String(value ?? ''))) {
    size += c.charCodeAt(0) > 255 ? 1.72 : 1
    if (size > length) return str + '…'
    str += c
  }
  return str
}
export const ratio = (n: number) => `${Math.round(n * 1000) / 10}%`
export const color = (index: number) => palette[Math.abs(index) % palette.length]
export function colorBy(items: Array<{group?: string}>) {
  const groups = Array.from(new Set(items.map(item => String(item.group ?? ''))))
  return (d: {group?: string}) => color(groups.indexOf(String(d.group ?? '')))
}
export function labelOf(d: Datum, lang: Language) {
  return String((lang === 'en' && 'label_en' in d && d.label_en) || ('label' in d && d.label) || ('source' in d && `${d.source} → ${d.target}`) || '')
}
export function asRows(panel: Panel, lang: Language): Row[] {
  if (!panel.nodes?.length) return panel.rows ?? []
  const labels = new Map(panel.nodes.map(v => [v.id, labelOf(v, lang)]))
  return panel.edges?.length ? panel.edges.map(edge => ({
    ...edge, label: `${labels.get(edge.source) || edge.source} ${panel.directed ? '→' : '↔'} ${labels.get(edge.target) || edge.target}`,
  })) : panel.nodes
}
const labels: Record<string, [string,string]> = {
  name_zh:['中文名称','Chinese name'],name_en:['英文名称','English name'],
  definition_zh:['中文释义','Chinese definition'],definition_en:['英文释义','English definition'],
  absorption:['吸收率','Absorption'],contribution:['贡献率','Contribution'],sensitivity:['敏感性','Sensitivity'],
  outgoing_distance:['后向差异','Outgoing distance'],algorithm:['算法','Algorithm'],links:['关系数','Links'],
  growth_pct:['增长率 (%)','Growth (%)'],added_links:['新增关系','New links'],hits:['命中','Hits'],
  local:['样本被引','Local citations'],noise:['噪声','Noise'],representative:['代表作','Representative work'],
  author_eligible:['可比作者引文','Eligible author citations'],institution_eligible:['可比机构引文','Eligible institutional citations'],
  author_pct:['作者自引率 (%)','Author self-citations (%)'],institution_pct:['机构自引率 (%)','Institutional self-citations (%)'],
  independent_author_links:['作者不重合引文','Independent author citations'],institution_self:['机构自引','Institutional self-citations'],
  degree_centrality:['度中心性','Degree centrality'],clustering:['聚类系数','Clustering'],constraint:['Burt 限制度','Burt constraint'],
  baseline_q:['基准 Q','Baseline Q'],trial_q:['加入后 Q','Trial Q'],delta_q_pct:['Q 变化率 (%)','Change in Q (%)'],betweenness_kl:['中介 KL 散度','Betweenness KL'],
  core_journals:['核心期刊','Core sources'],price_authors:['核心作者','Price core'],price_papers_pct:['核心作者发文占比 (%)','Price core share (%)'],
  single_author_pct:['单作者占比 (%)','Single author (%)'],zipf_top_share_pct:['首位词频占比 (%)','Leading term share (%)'],
  top_10_pct:['前 10% 占比 (%)','Top 10% share (%)'],top_1_pct:['前 1% 占比 (%)','Top 1% share (%)'],
  fwci_n:['FWCI 有效数','FWCI sample'],h:['H 指数','H-index'],g:['G 指数','G-index'],entity:['实体','Entity'],rows:['参考行数','Reference rows'],
  llr:['对数似然比','LLR'],pmi:['点互信息','PMI'],lag_years:['间隔年数','Lag (years)'],project:['项目','Project'],
  label: ['条目','Item'], id: ['标识','ID'], group: ['分组','Group'], value: ['数值','Value'],
  total: ['总数','Total'], count: ['数量','Count'], documents: ['文献','Documents'], works: ['文献','Works'],
  year:['年份','Year'], start:['开始','Start'], end:['结束','End'], citations:['被引','Citations'],
  global_citations:['全库被引','Global citations'], local_citations:['样本内被引','Local citations'],
  fwci:['领域加权影响力','FWCI'], source:['来源','Source'], target:['目标','Target'],
  x:['横坐标','X'],y:['纵坐标','Y'],weight:['权重','Weight'], ids:['文献依据','Evidence'],
  centrality:['中心性','Centrality'], degree:['度','Degree'],betweenness:['中介中心性','Betweenness'],
  closeness:['接近中心性','Closeness'], pagerank:['PageRank','PageRank'], score:['得分','Score'],
  papers:['论文数','Papers'], share:['占比','Share'], cluster:['聚类','Cluster'],
  strength:['强度','Strength'], density:['密度','Density'], frequency:['频次','Frequency'],
  citations_per_paper:['篇均被引','Citations per work'],coverage:['覆盖率','Coverage'], pct:['占比','Percent'],
  terms:['词项','Terms'],topic:['主题','Topic'],keywords:['关键词','Keywords'], doi:['DOI','DOI'],
  top1:['全球前 1%','Top 1%'],top10:['全球前 10%','Top 10%'], countries:['国家或地区','Countries'],
  h_index:['H 指数','H-index'], g_index:['G 指数','G-index'],silhouette:['轮廓系数','Silhouette'],
  zone:['区域','Zone'], full:['全计数','Full count'], fractional:['分数计数','Fractional count'],
  authors:['作者','Authors'], institutions:['机构','Institutions'],name:['名称','Name'],n:['样本量','N'],
  expected:['期望值','Expected'], observed:['观测值','Observed'], rank:['排名','Rank'],
  label_en:['英文名','English name'], years:['年份分布','Annual distribution'], note:['说明','Notes'],
  missing:['缺失','Missing'], valid:['有效','Valid'], present:['有记录','Present'], matched:['已匹配','Matched'],
  status:['状态','Status'],country:['国家或地区','Country'], type:['类型','Type'], citation_count:['引用数','Citation count'],
}
export function field(k: string, lang: Language) {
  return labels[k.toLowerCase()]?.[lang === 'zh' ? 0 : 1] ?? k.replaceAll('_',' ')
}
export function dataColumns(rows: Datum[]) {
  return [...new Set(rows.flatMap(row => Object.keys(row)))].filter(k => !['ids', 'label_en', 'note_en', 'years'].includes(k))
}
export function dateValue(row: Datum, key: string): number | undefined {
  const value = (row as Record<string,unknown>)[key]
  const year = Number(value)
  return Number.isInteger(year) && year >= 1000 && year <= 3000 ? year : undefined
}
export function yearsOf(row: Datum): [number, number] | undefined {
  const start = dateValue(row, 'start') ?? dateValue(row, 'year') ?? dateValue(row,'label')
  if (start == null) return
  return [start, dateValue(row,'end') ?? start]
}
export function subset(panel: Panel, filter: string, interval?: [number, number]): Panel {
  if (!filter && !interval) return panel
  const matches = (row: Row | Vertex) => {
    const years = yearsOf(row)
    if (interval && years && (years[0] > interval[1] || years[1] < interval[0])) return false
    return [row.label, row.label_en, row.group, row.id].some(v => String(v ?? '').toLocaleLowerCase().includes(filter.toLocaleLowerCase()))
  }
  const nodes = panel.nodes?.filter(matches)
  const ids = new Set(nodes?.map(vertex => vertex.id))
  // A searched node keeps its one-hop context so its relationships stay legible.
  const edges = panel.edges?.filter(e => filter
    ? ids.has(e.source) || ids.has(e.target)
    : ids.has(e.source) && ids.has(e.target))
  edges?.forEach(e => { ids.add(e.source); ids.add(e.target) })
  const visible = panel.nodes?.filter(v => {
    const range=yearsOf(v)
    return ids.has(v.id) && (!interval || !range || (range[0]<=interval[1] && range[1]>=interval[0]))
  })
  const retained = new Set(visible?.map(node=>node.id))
  return {
    ...panel, rows: panel.rows?.filter(matches), nodes:visible,
    edges:edges?.filter(e=>retained.has(e.source)&&retained.has(e.target)),
  }
}
