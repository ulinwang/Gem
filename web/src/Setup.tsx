import { useEffect, useRef, useState } from 'react'
import {
  ArrowRight,
  ArrowUpRight,
  Check,
  ChevronDown,
  ChevronRight,
  Database,
  FlaskConical,
  Loader2,
  Search,
  SlidersHorizontal,
  Sparkles,
  ShieldCheck,
  X,
} from 'lucide-react'
import type { Query, Settings } from './types'
import { api, defaults, fmt, locale, useText } from './client'
import { Art, Atlas } from './Art'
export const examples = [
  ['digital', '数字化转型', 'Digital transformation'],
  ['retrieval', '信息检索', 'Information retrieval'],
  ['mirna', '微小 RNA', 'microRNA'],
]
type Props = {
  initial?: Query
  go: (q: Query) => void
  settings: Settings
  setup: () => void
  pending: boolean
  advanced: boolean
}
export function Design({ initial, go, settings, setup, pending, advanced }: Props) {
  const t = useText(),
    lang = locale((s) => s.lang),
    ready = !!settings.chat.model,
    [q, change] = useState<Query>(() =>
      initial ? { ...initial, example: '' } : { ...defaults(lang), refine: ready },
    ),
    [open, toggle] = useState(advanced),
    [preview, setPreview] = useState<any>(),
    [error, fail] = useState(''),
    [task, wait] = useState('')
  const revision = useRef(0)
  const generated = useRef(!!initial?.search)
  useEffect(() => {
    return () => {
      revision.current++
    }
  }, [])
  useEffect(() => {
    if (!initial && ready) change((current) => ({ ...current, refine: true }))
  }, [ready, initial])
  function patch(d: Partial<Query>) {
    // A preview (or its strategy) only belongs to the inputs it was requested for.
    revision.current++
    wait('')
    change((current) => ({ ...current, ...d }))
    setPreview(null)
    fail('')
  }
  async function call(kind: string) {
    const current = ++revision.current
    try {
      wait(kind)
      setPreview(null)
      fail('')
      let request = q
      if (kind === 'ai' || (ready && q.refine && !q.search && !q.seed_id)) {
        const result = await api('/search/strategy', q)
        if (current !== revision.current) return
        request = { ...q, search: result.search }
        generated.current = true
        change(request)
        toggle(true)
      }
      if (kind !== 'ai') {
        const result = await api('/search', request)
        if (current === revision.current) setPreview(result)
      }
    } catch (e) {
      if (current === revision.current) fail(String(e))
    } finally {
      if (current === revision.current) wait('')
    }
  }
  const sel = (k: keyof Query, title: string, choices: string[][]) => (
    <label>
      {title}
      <select value={String(q[k])} onChange={(e) => patch({ [k]: e.target.value })}>
        {choices.map(([v, a, b]) => (
          <option value={v} key={v}>
            {b ? t(a, b) : a}
          </option>
        ))}
      </select>
    </label>
  )
  const num = (k: keyof Query, title: string, min = 1, max = 10000, step = 1) => (
    <label>
      {title}
      <input
        type="number"
        required
        defaultValue={String(q[k])}
        min={min}
        max={max}
        step={step}
        onChange={(e) => patch({ [k]: Number(e.target.value) })}
      />
    </label>
  )
  const [rules, setRules] = useState(
    Object.entries(q.synonyms)
      .map(([k, v]) => k + '=' + v)
      .join('\n'),
  )
  return (
    <>
      <section className="hero">
        <Atlas />
        <div className="eyebrow">
          <span className="pulse" /> OPENALEX　/　GEM RESEARCH
        </div>
        <h1>
          {advanced
            ? t('设计研究方案', 'Design your research')
            : t('探索文献的脉络', 'Explore the literature')}
        </h1>
        <p>
          {t(
            '输入研究问题，从检索、知识图谱到文献综述，在一个项目中完成。',
            'From a research question to a knowledge map and an evidence-linked review.',
          )}
        </p>
      </section>
      <form
        className="composer"
        onSubmit={(e) => {
          e.preventDefault()
          go(q)
        }}
      >
        {initial?.example && (
          <p className="live-notice" role="status">
            <Database size={16} />
            {t(
              '正在将离线示例转为在线研究。预览和运行将访问 OpenAlex，并可能调用已配置的模型产生费用。',
              'This creates a live study from an offline example. Previewing or running it contacts OpenAlex and may incur configured model fees.',
            )}
          </p>
        )}
        <div className="question">
          <Search size={22} />
          <textarea
            rows={2}
            required
            maxLength={1600}
            value={q.question}
            onChange={(e) => {
              patch({ question: e.target.value, ...(generated.current ? { search: '' } : {}) })
              generated.current = false
            }}
            placeholder={t(
              '输入主题、英文检索式或研究问题…',
              'Enter a topic, a search expression or a research question…',
            )}
          />
        </div>
        {!open && (q.seed_id || q.search) && (
          <button type="button" className="query-summary" onClick={() => toggle(true)}>
            {q.seed_id ? t('种子文献', 'Seed work') : t('检索式', 'Search query')} · {q.seed_id || q.search}
          </button>
        )}
        <div className="inline-form">
          <div className="period">
            {num('start', t('起始年份', 'From'), 1500, 2100)}
            <span>—</span>
            {num('end', t('结束年份', 'Until'), 1500, 2100)}
          </div>
          {num('limit', t('文献上限', 'Max works'))}
          <button
            type="button"
            className={'btn soft ' + (open ? 'picked' : '')}
            onClick={() => toggle(!open)}
          >
            <SlidersHorizontal />
            {t('高级设置', 'Advanced')}
            <ChevronDown />
          </button>
          <div className="spacer" />
          <button
            type="button"
            className="btn"
            disabled={pending || !!task || !q.question.trim()}
            onClick={(e) => e.currentTarget.form?.reportValidity() && call('preview')}
          >
            {task === 'preview' ? <Loader2 className="spin" /> : <Search />}
            {t('预览', 'Preview')}
          </button>
          <button className="btn primary" disabled={pending || !!task || !q.question.trim()}>
            {pending ? <Loader2 className="spin" /> : <Sparkles />}
            {initial?.example ? t('在线运行', 'Run online') : t('开始研究', 'Run research')}
            <ArrowRight />
          </button>
        </div>
        {open && (
          <div className="expand">
            <h3>{t('检索策略', 'Search strategy')}</h3>
            <div className="hrow">
              <label>
                {t('OpenAlex 检索式，留空使用研究问题', 'OpenAlex query, defaults to your question')}
                <input
                  value={q.search}
                  onChange={(e) => {
                    generated.current = false
                    patch({ search: e.target.value })
                  }}
                  placeholder={'"digital transformation" AND (firm OR enterprise)'}
                />
              </label>
              <button
                type="button"
                className="btn"
                disabled={pending || !!task || !q.question.trim()}
                onClick={() => (ready ? call('ai') : setup())}
              >
                {task === 'ai' ? <Loader2 className="spin" /> : <Sparkles />}
                {t('生成检索式', 'Draft query')}
              </button>
            </div>
            <div className="fields">
              {sel('field', t('检索字段', 'Search in'), [
                ['title_and_abstract', '题名和摘要', 'Title and abstract'],
                ['title', '题名', 'Title'],
                ['title_abstract_keywords', '题名、摘要与关键词', 'Title, abstract and keywords'],
                ['all', '含可检索全文', 'Include indexed full text'],
              ])}
              {sel('corpus', t('语料库', 'Corpus'), [
                ['core', '核心库', 'Core'],
                ['all', '全部', 'All'],
                ['expansion', '扩展库', 'Expansion'],
              ])}
              {sel('sample', t('超限选取', 'Sampling'), [
                ['stratified', '分年比例抽样', 'Stratified by year'],
                ['cited', '高被引优先', 'Most cited'],
                ['recent', '最新优先', 'Most recent'],
              ])}
            </div>
            <div className="checks">
              {[
                ['article', '论文'],
                ['review', '综述'],
                ['conference-paper', '会议论文'],
                ['preprint', '预印本'],
                ['book', '图书'],
                ['book-chapter', '章节'],
                ['dataset', '数据集'],
                ['software', '软件'],
                ['data-paper', '数据论文'],
                ['dissertation', '学位论文'],
              ].map(([id, name]) => (
                <label key={id}>
                  <input
                    type="checkbox"
                    checked={q.types.includes(id)}
                    onChange={() =>
                      patch({
                        types: q.types.includes(id) ? q.types.filter((a) => a !== id) : [...q.types, id],
                      })
                    }
                  />
                  {t(name, id)}
                </label>
              ))}
            </div>
            <div className="fields">
              <label>
                {t('附加过滤条件', 'OpenAlex filters')}
                <input
                  value={q.filters}
                  onChange={(e) => patch({ filters: e.target.value })}
                  placeholder="language:en,is_oa:true"
                />
              </label>
              <label>
                {t('从种子文献扩展（替代检索式）', 'Seed work (overrides query)')}
                <input
                  value={q.seed_id}
                  onChange={(e) =>
                    patch({ seed_id: e.target.value.trim().split('/').pop()!.toUpperCase() })
                  }
                  placeholder="W2741809807"
                />
              </label>
              {sel('expansion', t('扩展方向', 'Expansion'), [
                ['citing', '施引文献', 'Citing works'],
                ['cited', '参考文献', 'References'],
                ['related', '相似文献', 'Related works'],
              ])}
            </div>
            <div className="checks">
              <label>
                <input
                  type="checkbox"
                  checked={q.semantic}
                  onChange={(e) => patch({ semantic: e.target.checked })}
                />
                {t('语义补检（最多 50 篇）', 'Semantic supplement (up to 50)')}
              </label>
              <label>
                <input
                  type="checkbox"
                  checked={q.refine}
                  onChange={(e) => patch({ refine: e.target.checked })}
                />
                {t('检索式留空时自动用模型拟定', 'Generate a query if blank')}
              </label>
            </div>
            <h3>{t('分析与模型预算', 'Analysis and model budget')}</h3>
            <div className="fields">
              {num('slice_years', t('时间切片（年）', 'Years per slice'), 1, 100)}
              {sel('selection', t('节点筛选', 'Node selection'), [
                ['top_n', 'Top N'],
                ['top_percent', 'Top N%'],
                ['g_index', 'g-index'],
              ])}
              {num('threshold', 'N / % / k', 1, q.selection === 'top_percent' ? 100 : 1000)}
              {sel('pruning', t('网络剪枝', 'Network pruning'), [
                ['none', '不剪枝', 'None'],
                ['mst', '最小生成树', 'MST'],
                ['pathfinder', 'Pathfinder'],
              ])}
              {sel('normalization', t('权重', 'Weight'), [
                ['raw', '原始权重', 'Raw'],
                ['cosine', '余弦相似度', 'Cosine'],
              ])}
              {sel('counting', t('计数', 'Counting'), [
                ['full', '全计数', 'Full'],
                ['fractional', '分数计数', 'Fractional'],
              ])}
              {num('similarity', t('演化相似度阈值', 'Evolution threshold'), 0, 1, 0.01)}
              {num('reference_limit', t('外部参考文献补全上限', 'External nodes'), 0, 10000)}
              {num('max_fulltext', t('开放全文补读上限', 'Full texts'), 0, 100)}
              {num('budget', t('模型 token 预算', 'Model token budget'), 1000, 50000000)}
              {sel('language', t('报告语言', 'Report language'), [
                ['zh', '简体中文'],
                ['en', 'English'],
              ])}
              <label>
                {t('停用词（逗号分隔）', 'Stopwords (comma-separated)')}
                <input
                  value={q.stopwords.join(',')}
                  onChange={(e) => patch({ stopwords: e.target.value.split(/[,，]/) })}
                />
              </label>
            </div>
            <label>
              {t('关键词归并（每行 原词=标准词）', 'Merge keywords (one alias=term per line)')}
              <textarea
                rows={2}
                value={rules}
                onChange={(e) => {
                  setRules(e.target.value)
                  patch({
                    synonyms: Object.fromEntries(
                      e.target.value
                        .split('\n')
                        .map((l) => l.split('=').map((v) => v.trim()))
                        .filter(([k, v]) => k && v),
                    ),
                  })
                }}
                placeholder="AI=Artificial intelligence"
              />
            </label>
            <p className="note">
              {t('预计嵌入请求最多约', 'Estimated embedding batches')} {Math.ceil(q.limit / 10)} ·{' '}
              {t(
                '命名和综述约 7 次对话，OpenAlex 缓存全文单独计费。',
                'About 7 calls for labels and review. Cached full texts are billed separately.',
              )}
            </p>
          </div>
        )}
        {error && <div className="problem">{error}</div>}
        {preview && (
          <section className="preview">
            <h3>
              {t('命中', 'Matches')} {fmt(preview.total)}　
              <span className="note">
                {t('计划纳入上限', 'Main sample limit')} {fmt(Math.min(q.limit, preview.total))}
              </span>
            </h3>
            <p className="note">{preview.validation.oql}</p>
            {preview.sample.map((w: any) => (
              <a key={w.id} href={'https://openalex.org/' + w.id} target="_blank" rel="noreferrer">
                {w.publication_year}　{w.title}
                <ArrowUpRight size={15} />
              </a>
            ))}
          </section>
        )}
      </form>
      <div className="under">
        <Database size={14} />
        {ready
          ? t(
              '已连接模型配置，运行将发送题摘与证据片段。',
              'Model endpoints configured. Runs send titles, abstracts and selected excerpts.',
            )
          : settings.embed.model
            ? t(
                '运行将向嵌入模型发送题名与摘要，并生成描述性报告。',
                'Runs send titles and abstracts to the embedding model and produce a descriptive report.',
              )
            : t(
                '未配置对话模型，将生成描述性报告。',
                'Without a chat model, Gem prepares a descriptive report.',
              )}
        <button onClick={setup}>
          {t('模型设置', 'Model settings')} <ChevronRight size={14} />
        </button>
      </div>
    </>
  )
}

export function Examples({ choose }: { choose: (i: number) => void }) {
  const t = useText()
  return (
    <>
      <div className="blockhead">
        <h2>{t('示例研究', 'Example studies')}</h2>
        <span>{t('离线可用 · 无需密钥', 'Offline · no keys needed')}</span>
      </div>
      <div className="examples">
        {examples.map(([key, zh, en], i) => (
          <button key={key} className={'example eg' + i} onClick={() => choose(i)}>
            <div>
              <Art type={i} />
            </div>
            <article>
              <b>{t(zh, en)}</b>
              <ArrowUpRight size={17} />
              <p>2015 – 2025　·　72 {t('篇高被引文献', 'highly cited works')}</p>
            </article>
          </button>
        ))}
      </div>
    </>
  )
}

export function Configure({
  settings,
  done,
  close,
}: {
  settings: Settings
  done: (updated: Settings) => void
  close: () => void
}) {
  const t = useText(),
    [s, edit] = useState(settings),
    [msg, set] = useState(''),
    [busy, wait] = useState(false)
  async function save(kind = '') {
    try {
      wait(true)
      set('')
      if (kind) {
        const r = await api('/settings/test/' + kind, s)
        set(t('连接成功', 'Connected') + (r.dimensions ? ' · ' + r.dimensions + ' D' : ''))
      } else {
        done(await api<Settings>('/settings', s, 'PUT'))
      }
    } catch (e) {
      set(String(e))
    } finally {
      wait(false)
    }
  }
  return (
    <section className="sheet">
      <div className="sh">
        <h2>{t('模型与数据设置', 'Models & data')}</h2>
        <button className="icon" onClick={close}>
          <X />
        </button>
      </div>
      <p className="note">
        <ShieldCheck size={15} />{' '}
        {t(
          '密钥保存在本机。运行时，模型服务商将收到题录、摘要或选中的证据片段。',
          'Keys stay on this machine. Models receive selected metadata, abstracts and evidence.',
        )}
      </p>
      {(['chat', 'embed', 'openalex'] as const).map((k, i) => {
        const e = k === 'openalex' ? null : s[k]
        const configured = e ? e.configured : s.openalex_set
        function setE(d: any) {
          if (e) edit({ ...s, [k]: { ...e, ...d } })
          else edit({ ...s, openalex: d.key, forget_openalex: d.forget })
        }
        return (
          <div className="provider" key={k}>
            <div className="hrow">
              <h3>
                {
                  [
                    t('对话模型', 'Chat model'),
                    t('嵌入模型', 'Embeddings'),
                    t('OpenAlex（选填）', 'OpenAlex (optional)'),
                  ][i]
                }
              </h3>
              <div className="spacer" />
              <button disabled={busy} className="btn mini" onClick={() => save(k)}>
                <FlaskConical />
                {t('测试连接', 'Test')}
              </button>
            </div>
            {e && (
              <>
                <label>
                  Base URL
                  <input
                    type="url"
                    value={e.url}
                    onChange={(ev) => setE({ url: ev.target.value.trim() })}
                    placeholder="https://api.openai.com/v1"
                  />
                </label>
                <label>
                  {t('模型名称', 'Model')}
                  <input
                    value={e.model}
                    onChange={(ev) => setE({ model: ev.target.value.trim() })}
                    placeholder={i ? 'text-embedding-3-small' : 'gpt-4.1-mini'}
                  />
                </label>
              </>
            )}
            <label>
              API Key
              <input
                type="password"
                autoComplete="new-password"
                value={(e ? e.key : s.openalex) || ''}
                onChange={(ev) => setE({ key: ev.target.value, forget: false })}
                placeholder={
                  configured
                    ? t('已保存 · 更换地址请重填', 'Saved · re-enter when URL changes')
                    : t('支持无需密钥的本地服务', 'Optional for local models')
                }
              />
            </label>
            {configured && (
              <button className="textact" onClick={() => setE({ key: '', forget: true })}>
                {(e ? e.forget : s.forget_openalex)
                  ? t('保存后移除', 'Will clear on save')
                  : t('清除已存密钥', 'Forget key')}
              </button>
            )}
            {!e && (
              <p className="note">
                {t(
                  '用于增加额度和读取 OpenAlex 缓存的开放全文。',
                  'Raises quotas and enables cached open full texts.',
                )}{' '}
                <a href="https://openalex.org/settings/api" target="_blank" rel="noreferrer">
                  {t('获取密钥', 'Get a key')} ↗
                </a>
              </p>
            )}
          </div>
        )
      })}
      <footer>
        {msg && <div role="status">{msg}</div>}
        <button className="btn primary" disabled={busy} onClick={() => save()}>
          {busy ? <Loader2 className="spin" /> : <Check />}
          {t('保存设置', 'Save settings')}
        </button>
      </footer>
    </section>
  )
}
