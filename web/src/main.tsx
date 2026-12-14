import { lazy, Suspense, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query'
import * as Dialog from '@radix-ui/react-dialog'
import {
  ArrowLeft,
  BookOpenText,
  Boxes,
  ChartNoAxesCombined,
  ChevronRight,
  CircleHelp,
  CirclePause,
  Clock3,
  Compass,
  FileText,
  FolderOpen,
  GitFork,
  House,
  Languages,
  LayoutDashboard,
  Library,
  Loader2,
  Menu,
  Network,
  Play,
  Plus,
  Quote,
  RefreshCw,
  Settings2,
  ShieldCheck,
  Trash2,
  Waypoints,
  X,
  type LucideIcon,
} from 'lucide-react'
import { api, root, active, defaults, locale, emptySettings, fmt, useText } from './client'
import type { Analysis, Run, Query, Settings, Work, Version } from './types'
import { Configure, Design, Examples, examples } from './Setup'
import { Evidence, Library as Works, Report } from './Library'
import './style.css'
const Explore = lazy(() => import('./explore'))
const client = new QueryClient({ defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } } })
const nav: [string, LucideIcon, string, string][] = [
  ['home', House, '研究首页', 'Home'],
  ['projects', FolderOpen, '我的项目', 'Projects'],
  ['new', Plus, '新建研究', 'New research'],
  ['overview', LayoutDashboard, '研究总览', 'Overview'],
  ['library', Library, '文献库', 'Library'],
  ['quality', ShieldCheck, '数据质量', 'Data quality'],
  ['metrics', ChartNoAxesCombined, '计量分析', 'Bibliometrics'],
  ['collaboration', Network, '合作网络', 'Collaboration'],
  ['citations', Quote, '引文图谱', 'Citations'],
  ['disciplines', Boxes, '学科交叉', 'Disciplines'],
  ['topics', Compass, '主题探索', 'Topics'],
  ['evolution', GitFork, '主题演化', 'Evolution'],
  ['studies', Waypoints, '专题研究', 'Research studies'],
  ['reports', FileText, '文献综述', 'Review'],
]
const route = () => {
  const [page, id] = location.hash.slice(1).split('/')
  if (nav.slice(0, 3).some(([key]) => key === page)) return { page, id: '' }
  if (!id) return { page: 'home', id: '' }
  return { page: nav.some(([key]) => key === page) ? page : 'overview', id }
}

function LoadStatus({ failed, retry }: { failed: boolean; retry: () => void }) {
  const t = useText()
  return failed ? (
    <div role="alert" className="problem">
      {t('数据加载失败，请检查本地服务。', 'Could not load data. Check the local server.')}
      <button className="btn mini" onClick={retry}>
        <RefreshCw /> {t('重试', 'Retry')}
      </button>
    </div>
  ) : (
    <div className="hrow note" role="status">
      <Loader2 className="spin" /> {t('正在加载…', 'Loading…')}
    </div>
  )
}

function App() {
  const t = useText(),
    { lang, setLang } = locale(),
    [{ page, id }, routeTo] = useState(route),
    [drawer, open] = useState(''),
    [mobile, menu] = useState(false)
  const [template, setTemplate] = useState<Run>(),
    [err, setErr] = useState(''),
    [pending, setPending] = useState(false),
    [formKey, renew] = useState(0)
  const [evid, select] = useState({ ids: [] as string[], title: '' })
  const {
    data: runs = [],
    refetch: refresh,
    isError,
    isPending: loadingRuns,
  } = useQuery<Run[]>({
    queryKey: ['runs'],
    queryFn: () => api('/projects'),
    refetchInterval: (q) => (q.state.data?.some(active) ? 2400 : false),
  })
  const settings = useQuery<Settings>({
    queryKey: ['settings'],
    queryFn: () => api('/settings'),
  })
  const prefs = settings.data ?? emptySettings
  const run = runs.find((r) => r.id === id),
    busy = active(run)
  const charts = useQuery<Analysis>({
    queryKey: ['analysis', id],
    queryFn: () => api('/analyses/' + id),
    enabled: !!run?.ready,
  })
  const library = useQuery<Work[]>({
    queryKey: ['works', id],
    queryFn: () => api('/works/' + id),
    enabled: !!run?.ready,
  })
  const reports = useQuery<Version[]>({
    queryKey: ['versions', id],
    queryFn: () => api('/reports/' + id),
    enabled: !!run?.ready,
  })
  const { data: analysis, refetch: fetchCharts } = charts
  const { data: works = [], refetch: fetchWorks } = library
  const { data: versions = [], refetch: fetchVersions } = reports
  const result = page === 'reports' ? reports : page === 'library' ? library : charts
  useEffect(() => {
    document.documentElement.lang = lang === 'en' ? 'en' : 'zh-CN'
    document.title = (run ? run.query.question + ' · ' : '') + 'Gem Research'
  }, [run?.id, lang])
  useEffect(() => {
    const fn = () => {
      const next = route()
      routeTo(next)
      if (next.page !== 'new') setTemplate(undefined)
      menu(false)
      open('')
      setErr('')
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', fn)
    return () => window.removeEventListener('hashchange', fn)
  }, [])
  useEffect(() => {
    if (!run || !busy) {
      if (run?.ready) {
        fetchCharts()
        fetchVersions()
        fetchWorks()
      }
      return
    }
    const stream = new EventSource(root + '/runs/' + run.id + '/events')
    stream.onmessage = (e) => {
      const r: Run = JSON.parse(e.data)
      client.setQueryData<Run[]>(['runs'], (rows) => rows?.map((item) => (item.id === r.id ? r : item)))
      if (!active(r)) stream.close()
    }
    stream.onerror = () => {
      stream.close()
      refresh()
    }
    return () => stream.close()
  }, [busy, id])
  function go(p: string, k = id) {
    location.hash = p + (k ? '/' + k : '')
    menu(false)
  }
  function begin(source?: Run) {
    setTemplate(source)
    setErr('')
    renew((v) => v + 1)
    go('new', '')
  }
  function show(ids: string[], title: string) {
    select({ ids, title })
    open('evidence')
  }
  function openFromMenu(panel: string) {
    menu(false)
    open(panel)
  }
  async function doIt(fn: () => Promise<any>) {
    if (pending) return
    try {
      setPending(true)
      setErr('')
      await fn()
      await refresh()
    } catch (e) {
      setErr(String(e))
    } finally {
      setPending(false)
    }
  }
  function start(q: Query, from = '') {
    doIt(async () => {
      const body = {
        ...q,
        refine: !!prefs.chat.model && !q.seed_id && !q.example && q.refine,
      }
      const r: Run = await api('/runs' + (from ? '?previous=' + from : ''), body)
      client.setQueryData<Run[]>(['runs'], (rows) => [r, ...(rows || [])])
      setTemplate(undefined)
      go('overview', r.id)
    })
  }
  const submit = (action: string, body: object = {}) =>
    doIt(async () => {
      const r: Run = await api('/runs/' + id + '/' + action, body)
      client.setQueryData<Run[]>(['runs'], (rows) => rows?.map((a) => (a.id === r.id ? r : a)))
      if (!active(r)) {
        fetchCharts()
        fetchVersions()
      }
    })
  function sample(i: number) {
    const [key, z, e] = examples[i]
    start({ ...defaults(lang), question: t(z, e), example: key, similarity: 0.2 })
  }
  function remove(r: Run) {
    if (confirm(t('删除此版本及其本地报告？', 'Delete this run and its reports?')))
      doIt(async () => {
        await api('/runs/' + r.id, undefined, 'DELETE')
        if (id === r.id) go('projects', '')
      })
  }
  function resume(r: Run) {
    if (!r.message.toLowerCase().includes('budget')) return submit('resume')
    const input = prompt(
      t('新的 token 预算', 'New token budget'),
      String(Math.min(50_000_000, r.query.budget * 2)),
    )
    if (input === null) return
    const budget = Number(input)
    if (!Number.isInteger(budget) || budget < 1000 || budget > 50_000_000) {
      setErr(t('预算须为 1,000 至 50,000,000 的整数。', 'Enter a whole number from 1,000 to 50,000,000.'))
      return
    }
    return submit('resume', { budget })
  }
  function navItem([p, Icon, z, e]: (typeof nav)[number]) {
    return (
      <button className={'nav ' + (p === page ? 'selected' : '')} key={p} onClick={() => go(p, run?.id ?? '')}>
        <Icon />
        {t(z, e)}
      </button>
    )
  }
  const current = nav.find((v) => v[0] === page) ?? nav[0]
  const status = (r: Run) =>
    r.state === 'complete'
      ? t('已完成', 'Complete')
      : r.state === 'cancelled'
        ? t('已取消', 'Cancelled')
        : r.state === 'failed'
          ? t('需检查', 'Failed')
          : r.state === 'paused'
            ? t('已暂停', 'Paused')
            : r.progress + '%'
  const projectList = (n: number) => (
    <div className="projects">
      {runs.slice(0, n).map((r) => (
        <div key={r.id} className="project">
          <button onClick={() => go('overview', r.id)}>
            <BookOpenText size={20} />
            <span>
              <b>{r.query.question}</b>
              <small>
                {new Date(r.created).toLocaleString(lang === 'zh' ? 'zh-CN' : 'en-US')} · {r.query.start}–
                {r.query.end} · {fmt(r.count)} {t('篇', 'works')}
              </small>
            </span>
            <span className={'state ' + r.state}>{status(r)}</span>
            <ChevronRight size={16} />
          </button>
          <button
            className="icon"
            aria-label={t('删除', 'Delete')}
            onClick={() => remove(r)}
            disabled={active(r)}
          >
            <Trash2 />
          </button>
        </div>
      ))}
    </div>
  )
  const inRun = !!id && !!run
  const previous = page === 'new' ? template : undefined
  return (
    <div className="shell">
      {mobile && <button className="shade" aria-label="Close" onClick={() => menu(false)} />}
      <aside className={'rail ' + (mobile ? 'reveal' : '')}>
        <button onClick={() => go('home', '')} className="brand">
          <img width="34" src="/gem.svg" alt="" />
          Gem<span>Research</span>
        </button>
        <button className="new" onClick={() => begin()}>
          <Plus size={18} />
          {t('新建研究', 'New research')}
        </button>
        <div className="navs">
          {!inRun ? (
            <>
              {nav.slice(0, 2).map(navItem)}
              <div className="navhead">{t('最近项目', 'RECENT PROJECTS')}</div>
              {!runs.length && (
                <p className="navhint">
                  {t('完成首次检索后，项目会保存在这里。', 'Your studies will appear here.')}
                </p>
              )}
              {runs.slice(0, 6).map((r) => (
                <button className="nav" key={r.id} onClick={() => go('overview', r.id)}>
                  <Clock3 />
                  <span>{r.query.question}</span>
                </button>
              ))}
            </>
          ) : (
            <>
              <button className="nav" onClick={() => go('projects', '')}>
                <ArrowLeft />
                {t('所有项目', 'All projects')}
              </button>
              <div className="navhead">{t('研究空间', 'WORKSPACE')}</div>
              {nav.slice(3, 6).map(navItem)}
              <div className="navhead">{t('分析与写作', 'ANALYSIS')}</div>
              {nav.slice(6).map(navItem)}
            </>
          )}
        </div>
        <div className="navfoot">
          <button className="nav" onClick={() => openFromMenu('settings')}>
            <Settings2 />
            {t('模型设置', 'Settings')}
            <i className={prefs.chat.model ? 'dot on' : 'dot'} />
          </button>
          <button className="nav" onClick={() => openFromMenu('help')}>
            <CircleHelp />
            {t('使用说明', 'Guide')}
            <small>v1.0</small>
          </button>
        </div>
      </aside>
      <main>
        <header className="top">
          <button className="icon hamburger" onClick={() => menu(true)}>
            <Menu />
          </button>
          <span>{inRun ? run.query.question : t('我的工作台', 'My workspace')}</span>
          <ChevronRight size={14} />
          <strong>{t(current[2], current[3])}</strong>
          <div className="spacer" />
          {inRun && (
            <button className="btn mini" onClick={() => begin(run)} aria-label={t('调整参数', 'Adjust')}>
              <RefreshCw />
              {t('调整参数', 'Adjust')}
            </button>
          )}
          <button className="btn soft" onClick={() => setLang(lang === 'zh' ? 'en' : 'zh')}>
            <Languages />
            {t('EN', '中文')}
          </button>
        </header>
        <div className={'workspace ' + (!inRun ? 'landing' : '')}>
          {isError && <LoadStatus failed retry={refresh} />}
          {err && (
            <div className="problem">
              {err}
              <button className="icon" onClick={() => setErr('')}>
                <X />
              </button>
            </div>
          )}
          {!id && page !== 'projects' && (
            <>
              <Design
                key={page + formKey}
                advanced={page === 'new'}
                initial={previous?.query}
                go={(q) => start(q, previous?.id)}
                settings={prefs}
                setup={() => open('settings')}
                pending={pending || settings.isPending}
              />
              {page === 'home' && (
                <>
                  <Examples choose={sample} />
                  {runs.length > 0 && (
                    <>
                      <div className="blockhead">
                        <h2>{t('最近研究', 'Recent research')}</h2>
                        <button className="textact" onClick={() => go('projects', '')}>
                          {t('全部项目', 'All projects')} →
                        </button>
                      </div>
                      {projectList(4)}
                    </>
                  )}
                </>
              )}
            </>
          )}
          {page === 'projects' && (
            <>
              <div className="blockhead">
                <h2>
                  {t('我的项目', 'Projects')} · {runs.length}
                </h2>
                <button className="btn primary" onClick={() => begin()}>
                  <Plus />
                  {t('新建研究', 'New research')}
                </button>
              </div>
              {runs.length ? (
                projectList(runs.length)
              ) : (
                <>
                  <p>
                    {t(
                      '暂无研究。从示例开始探索，或新建研究。',
                      'Start with an example, or create your own study.',
                    )}
                  </p>
                  <Examples choose={sample} />
                </>
              )}
            </>
          )}
          {id && loadingRuns && <LoadStatus failed={false} retry={refresh} />}
          {id && !run && !loadingRuns && (
            <button className="btn" onClick={() => go('projects', '')}>
              {t('返回项目', 'Back to projects')}
            </button>
          )}
          {inRun && (
            <>
              {(busy || run.state !== 'complete') && (
                <div className="card progressbox">
                  <div className="hrow">
                    {busy && <Loader2 className="spin" />}
                    <b>{status(run)}</b>
                    <span>{run.message}</span>
                    <div className="spacer" />
                    {busy ? (
                      <>
                        <button
                          className="btn mini"
                          disabled={run.state !== 'running' && run.state !== 'queued'}
                          onClick={() => submit('cancel')}
                        >
                          {t('取消', 'Cancel')}
                        </button>
                        <button
                          className="btn mini"
                          disabled={run.state !== 'running' && run.state !== 'queued'}
                          onClick={() => submit('pause')}
                        >
                          <CirclePause />
                          {t('暂停', 'Pause')}
                        </button>
                      </>
                    ) : run.state === 'cancelled' ? (
                      <button className="btn mini" onClick={() => begin(run)}>
                        {t('重新开始', 'Start over')}
                      </button>
                    ) : (
                      <button className="btn mini" disabled={pending} onClick={() => resume(run)}>
                        <Play />
                        {t('继续', 'Resume')}
                      </button>
                    )}
                  </div>
                  <progress max={100} value={run.progress} />
                  <p className="note">
                    {fmt(run.tokens)} tokens ·{' '}
                    {t('已完成步骤保存在本机，可稍后继续。', 'Completed stages are saved locally.')}
                  </p>
                </div>
              )}
              {run.ready === 1 && (result.isError || result.isPending) && (
                <LoadStatus failed={result.isError} retry={result.refetch} />
              )}
              {run.ready === 1 && result.data && (
                <>
                  {page === 'overview' && analysis && (
                    <div className="projectTitle">
                      <div>
                        <h2>{run.query.question}</h2>
                        <small>
                          {run.query.start} – {run.query.end}　/　
                          {run.query.example
                            ? t('离线示例 · 高被引样本', 'Offline · highly cited sample')
                            : 'OpenAlex'}
                          　/　{analysis.query.embedding_model}　/　{fmt(run.tokens)} tokens
                        </small>
                      </div>
                      <button className="btn primary" onClick={() => go('reports')}>
                        <FileText />
                        {t('查看综述', 'Open review')}
                      </button>
                    </div>
                  )}
                  {page === 'reports' ? (
                    <Report
                      key={id}
                      run={run}
                      versions={versions}
                      show={show}
                      submit={submit}
                      busy={busy}
                      refresh={fetchVersions}
                    />
                  ) : page === 'library' ? (
                    <Works
                      key={id}
                      run={run}
                      works={works}
                      show={show}
                      rerun={(ids) => start({ ...run.query, exclude: [...run.query.exclude, ...ids] }, id)}
                    />
                  ) : analysis && (
                    <Suspense fallback={<Loader2 className="spin" />}>
                      <Explore
                        key={id}
                        page={page}
                        lang={lang}
                        analysis={analysis}
                        works={works}
                        onEvidence={show}
                        onStudy={submit}
                        busy={busy || pending}
                        onPage={(p) => go(p)}
                      />
                    </Suspense>
                  )}
                </>
              )}
            </>
          )}
        </div>
      </main>
      <Dialog.Root open={!!drawer} onOpenChange={(v) => !v && open('')}>
        <Dialog.Portal>
          <Dialog.Overlay className="overlay" />
          <Dialog.Content aria-describedby={undefined} className="dock">
            <Dialog.Title className="sr-only">Gem Research</Dialog.Title>
            {drawer === 'settings' && !settings.data ? (
              <section className="sheet">
                <button className="icon" onClick={() => open('')}><X /></button>
                <LoadStatus failed={settings.isError} retry={settings.refetch} />
              </section>
            ) : drawer === 'settings' ? (
              <Configure
                settings={prefs}
                close={() => open('')}
                done={(updated) => {
                  client.setQueryData(['settings'], updated)
                  open('')
                }}
              />
            ) : drawer === 'evidence' && run ? (
              <Evidence {...evid} run={run} works={works} close={() => open('')} />
            ) : (
              <section className="sheet">
                <div className="sh">
                  <h2>Gem Research</h2>
                  <button className="icon" onClick={() => open('')}>
                    <X />
                  </button>
                </div>
                <h3>{t('从检索开始', 'Start with a query')}</h3>
                <p>
                  {t(
                    '可直接使用英文检索式，也可以配置兼容接口后由模型拟定。预览命中结果，确认检索范围后运行。默认按年份分层抽样。',
                    'Use an English query or let a configured model draft one. Preview the results. The default sample is stratified by publication year.',
                  )}
                </p>
                <h3>{t('回到原始证据', 'Trace the evidence')}</h3>
                <p>
                  {t(
                    '点击图中节点或综述引文，核对关联论文。网络只显示经过筛选的子图。完整统计以纳入样本为准，缺失记录请查看数据质量。',
                    'Open chart nodes or citations to verify the underlying papers. Graphs show selected subsets. Check coverage in Data quality.',
                  )}
                </p>
                <h3>{t('模型与隐私', 'Models and privacy')}</h3>
                <p>
                  {t(
                    '示例只使用公开题录，不调用模型。在线研究会按设置调用服务商。OpenAlex 全文下载独立计费。接口用量估算不代表最终账单。',
                    'Offline examples use metadata only. Live runs use configured model providers. OpenAlex full-text downloads are metered separately. Usage estimates are not invoices.',
                  )}
                </p>
                <a href="https://help.openalex.org/data/" target="_blank" rel="noreferrer">
                  OpenAlex ↗
                </a>
                　
                <a href="https://github.com/ulinwang/Gem" target="_blank" rel="noreferrer">
                  GitHub ↗
                </a>
              </section>
            )}
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
    </div>
  )
}
createRoot(document.getElementById('root')!).render(
  <QueryClientProvider client={client}>
    <App />
  </QueryClientProvider>,
)
