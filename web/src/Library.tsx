import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { getCoreRowModel, getPaginationRowModel, useReactTable } from '@tanstack/react-table'
import {
  ArrowUpRight,
  BookOpen,
  ChevronLeft,
  ChevronRight,
  Link,
  Search,
  X,
  Bookmark,
  FileDown,
  Check,
} from 'lucide-react'
import Markdown from 'react-markdown'
import gfm from 'remark-gfm'
import { api, root, fmt, useText } from './client'
import type { Lang, Work, Run, Version } from './types'
type Show = (ids: string[], title: string) => void

export function Library({
  run,
  works,
  show,
  rerun,
}: {
  run: Run
  works: Work[]
  show: Show
  rerun: (ids: string[]) => void
}) {
  const t = useText(),
    [query, search] = useState(''),
    [sort, setSort] = useState('cited_by_count'),
    [fav, setFav] = useState(false)
  const key = 'gemFav' + run.id,
    [saved, save] = useState<string[]>(() => JSON.parse(localStorage.getItem(key) || '[]')),
    [exclude, select] = useState<string[]>([])
  const data = useMemo(
    () =>
      works
        .filter(
          (w) =>
            (!fav || saved.includes(w.id)) &&
            [
              w.title,
              ...(w.alternate_titles ?? []),
              w.id,
              w.doi,
              w.source,
              ...w.authors,
              w.abstract,
              w.topic,
              ...w.institutions,
            ]
              .join(' ')
              .toLowerCase()
              .includes(query.trim().toLowerCase()),
        )
        .sort((a, b) => (b[sort] ?? -1) - (a[sort] ?? -1)),
    [query, sort, works, fav, saved],
  )
  const table = useReactTable({
    data,
    columns: [],
    getCoreRowModel: getCoreRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
    initialState: { pagination: { pageSize: 25, pageIndex: 0 } },
  })
  function toggle(id: string) {
    const next = saved.includes(id) ? saved.filter((v) => v !== id) : [...saved, id]
    localStorage.setItem(key, JSON.stringify(next))
    save(next)
  }
  return (
    <section className="card library">
      <div className="toolbar">
        <div className="searchbar">
          <Search size={17} />
          <input
            value={query}
            onChange={(e) => search(e.target.value)}
            placeholder={t('搜索题名、作者、机构、DOI…', 'Find title, author, affiliation, DOI…')}
          />
        </div>
        <button className={'btn ' + (fav ? 'picked' : '')} onClick={() => setFav(!fav)}>
          <Bookmark />
          {t('收藏', 'Saved')} {saved.length}
        </button>
        <select value={sort} onChange={(e) => setSort(e.target.value)}>
          <option value="cited_by_count">{t('被引量', 'Citations')}</option>
          <option value="publication_year">{t('发表年份', 'Year')}</option>
          <option value="fwci">FWCI</option>
        </select>
      </div>
      <div className="hrow note">
        {fmt(data.length)} {t('篇 · 勾选需要排除的文献', 'works · check works to exclude')}
        <div className="spacer" />
        {exclude.length > 0 && (
          <button
            className="btn mini"
            disabled={exclude.length === works.length}
            onClick={() => rerun(exclude)}
          >
            {t('排除并重新分析', 'Exclude and rerun')} ({exclude.length})
          </button>
        )}
      </div>
      {table.getRowModel().rows.map(({ original: w }) => (
        <div className="entry" key={w.id}>
          <input
            type="checkbox"
            aria-label={t('排除文献', 'Exclude work')}
            checked={exclude.includes(w.id)}
            onChange={(e) =>
              select(e.target.checked ? [...exclude, w.id] : exclude.filter((id) => id !== w.id))
            }
          />
          <button className="entrymain" onClick={() => show([w.id], w.title)}>
            <b>{w.title}</b>
            <p>
              {w.authors.slice(0, 4).join(', ')}
              {w.authors.length > 4 ? ' et al.' : ''}
            </p>
            <small>
              {w.publication_year}　{w.source}　{w.oa ? 'OA' : ''}　
              {w.evidence ? t('已精读', 'Full-text evidence') : ''}
            </small>
          </button>
          <div className="entrynum">
            {w.cited_by_count == null ? '—' : fmt(w.cited_by_count)}
            <small>{t('被引', 'Citations')}</small>
          </div>
          <button className="icon" title={t('收藏', 'Save')} onClick={() => toggle(w.id)}>
            <Bookmark fill={saved.includes(w.id) ? 'currentColor' : 'none'} />
          </button>
        </div>
      ))}
      <div className="pager">
        <button
          className="icon"
          disabled={!table.getCanPreviousPage()}
          onClick={() => table.previousPage()}
        >
          <ChevronLeft />
        </button>{' '}
        {table.getState().pagination.pageIndex + 1} / {Math.max(1, table.getPageCount())}{' '}
        <button className="icon" disabled={!table.getCanNextPage()} onClick={() => table.nextPage()}>
          <ChevronRight />
        </button>
      </div>
    </section>
  )
}
export function Evidence({
  run,
  works,
  ids,
  title,
  close,
}: {
  run: Run
  works: Work[]
  ids: string[]
  title: string
  close: () => void
}) {
  const t = useText(),
    [id, set] = useState(ids.length === 1 ? ids[0] : '')
  const { data: w, isLoading } = useQuery<Work>({
    queryKey: ['detail', run.id, id],
    queryFn: () => api('/works/' + run.id + '/' + id),
    enabled: !!id,
    retry: false,
  })
  const lookup = useMemo(() => new Map(works.map((w) => [w.id, w])), [works])
  return (
    <section className="sheet evidence">
      <div className="sh">
        <h2>
          <BookOpen size={19} /> {t('文献证据', 'Evidence')} · {ids.length}
        </h2>
        <button className="icon" onClick={close}>
          <X />
        </button>
      </div>
      {!id ? (
        <>
          <h3>{title}</h3>
          {ids.map((k) => (
            <button className="evidrow" key={k} onClick={() => set(k)}>
              <span>{lookup.get(k)?.title || k}</span>
              <ChevronRight size={16} />
            </button>
          ))}
        </>
      ) : (
        <>
          {ids.length > 1 && (
            <button className="textact" onClick={() => set('')}>
              ← {t('文献列表', 'Back to list')}
            </button>
          )}
          {w ? (
            <>
              <h2>{w.title}</h2>
              {w.alternate_titles?.map((title: string) => (
                <p key={title}>{title}</p>
              ))}
              <p>{w.authors.join(', ')}</p>
              <p>
                {w.publication_year}　{w.source}　·　{w.cited_by_count ?? '—'} {t('次被引', 'citations')}
              </p>
              <p>{w.institutions.join(' · ')}</p>
              {!!w.parents?.length && (
                <>
                  <h3>{t('上级作品', 'Parent works')}</h3>
                  {w.parents.map((parent: string) => (
                    <p key={parent}>{parent}</p>
                  ))}
                </>
              )}
              <div className="hrow">
                <a
                  className="btn mini"
                  href={'https://openalex.org/' + w.id}
                  target="_blank"
                  rel="noreferrer"
                >
                  OpenAlex <ArrowUpRight />
                </a>
                {w.doi && (
                  <a
                    className="btn mini"
                    href={'https://doi.org/' + w.doi.replace(/^https?:\/\/(dx\.)?doi.org\//i, '')}
                    target="_blank"
                    rel="noreferrer"
                  >
                    DOI <Link />
                  </a>
                )}
              </div>
              <h3>{t('摘要', 'Abstract')}</h3>
              <p>{w.abstract || t('该记录没有可用摘要。', 'No abstract in this snapshot.')}</p>
              <p className="note">{w.keywords?.join(' · ')}</p>
              {w.evidence?.passages?.map((p: any, i: number) => (
                <article key={i}>
                  <h3>{p.location}</h3>
                  <p>{p.text}</p>
                </article>
              ))}
              <h3>
                {t('参考文献', 'References')} · {w.references?.length}
              </h3>
              <div className="refgrid">
                {w.references?.map((v: string) => (
                  <a key={v} href={'https://openalex.org/' + v} rel="noreferrer" target="_blank">
                    {v} ↗
                  </a>
                ))}
              </div>
            </>
          ) : isLoading ? (
            '…'
          ) : (
            <a href={'https://openalex.org/' + id} target="_blank" rel="noreferrer">
              {t('查看外部记录', 'View external work')} {id} ↗
            </a>
          )}
        </>
      )}
    </section>
  )
}
export function Downloads({ run, version = '' }: { run: Run; version?: string }) {
  const t = useText()
  return (
    <div className="files">
      {[
        ['docx', 'Word'],
        ['pdf', 'PDF'],
        ['md', 'Markdown'],
        ['bib', 'BibTeX'],
        ['ris', 'RIS'],
        ['csv', 'CSV'],
        ['parquet', 'Parquet'],
        ['json', t('研究快照', 'Snapshot')],
      ].map(([ext, name]) => (
        <a
          className="btn mini"
          key={ext}
          href={root + '/reports/' + run.id + '/export/' + ext + '?version=' + version}
          download
        >
          <FileDown />
          {name}
        </a>
      ))}
    </div>
  )
}
type ReportProps = {
  run: Run
  versions: Version[]
  show: Show
  submit: (x: string, body?: object) => void
  refresh: () => void
  busy: boolean
}
export function Report({ run, versions, show, submit, refresh, busy }: ReportProps) {
  const t = useText(),
    [draft, edit] = useState<string | null>(null),
    [vid, choose] = useState(''),
    [lang, set] = useState<Lang>(versions[0]?.lang || run.query.language),
    [err, fail] = useState(''),
    [compare, split] = useState(false)
  const current = versions.find((v) => v.id === vid) ?? versions[0],
    previous = versions[versions.indexOf(current) + 1]
  const chapters = current?.markdown.match(/^## .+$/gm)?.map((h) => h.slice(3)) || []
  async function save() {
    try {
      await api('/reports/' + run.id, { markdown: draft, lang: current.lang })
      choose('')
      edit(null)
      fail('')
      refresh()
    } catch (e) {
      fail(String(e))
    }
  }
  function read(text: string) {
    return (
      <Markdown
        skipHtml
        remarkPlugins={[gfm]}
        components={{
          img: () => null,
          a: ({ href, children }) =>
            href?.startsWith('#work-') ? (
              <button className="cite" onClick={() => show([href.slice(6)], String(children))}>
                {children}
              </button>
            ) : (
              <a href={href} target="_blank" rel="noreferrer">
                {children}
              </a>
            ),
        }}
      >
        {text.replace(/\[(W\d+)\]/g, '[$1](#work-$1)')}
      </Markdown>
    )
  }
  return (
    <>
      <div className="card reporttools">
        <div className="toolbar">
          <select
            disabled={!current || draft != null}
            value={current?.id ?? ''}
            onChange={(e) => {
              choose(e.target.value)
              split(false)
            }}
          >
            {versions.map((v, i) => (
              <option value={v.id} key={v.id}>
                v{versions.length - i} · {new Date(v.created).toLocaleString()} · {v.lang}
              </option>
            ))}
          </select>
          {previous && draft == null && (
            <button className="btn" onClick={() => split(!compare)}>
              {compare ? t('结束比较', 'Close comparison') : t('对比上版', 'Compare')}
            </button>
          )}
          <div className="spacer" />
          {draft === null ? (
            <>
              <select value={lang} onChange={(e) => set(e.target.value as Lang)}>
                <option value="zh">中文</option>
                <option value="en">English</option>
              </select>
              <button
                className="btn"
                disabled={busy}
                onClick={() => {
                  choose('')
                  submit('review', { lang })
                }}
              >
                {t('重新生成', 'Regenerate')}
              </button>
              {current && (
                <button
                  className="btn primary"
                  onClick={() => {
                    edit(current.markdown)
                    split(false)
                  }}
                >
                  {t('编辑', 'Edit')}
                </button>
              )}
            </>
          ) : (
            <>
              <button className="btn" onClick={() => edit(null)}>
                {t('放弃修改', 'Discard')}
              </button>
              <button className="btn primary" onClick={save} disabled={busy}>
                <Check />
                {t('保存新版本', 'Save version')}
              </button>
            </>
          )}
        </div>
        <Downloads run={run} version={current?.id} />
        {err && <div className="problem">{err}</div>}
      </div>
      {current && (
        <section className={'reader ' + (previous && compare ? 'compare' : '')}>
          {previous && compare ? (
            <article className="paper">{read(previous.markdown)}</article>
          ) : (
            <aside className="card toc">
              <h3>{t('报告章节', 'Sections')}</h3>
              {chapters.map((name, i) => (
                <div key={i}>
                  <button
                    onClick={() =>
                      document.querySelectorAll('.paper h2')[i]?.scrollIntoView({ behavior: 'smooth' })
                    }
                  >
                    {name}
                  </button>
                  {draft === null && current.id === versions[0].id && (
                    <button
                      disabled={busy}
                      title={t('重写本节', 'Rewrite section')}
                      onClick={() => {
                        choose('')
                        submit('review', { chapter: name, lang: current.lang })
                      }}
                    >
                      ↻
                    </button>
                  )}
                </div>
              ))}
            </aside>
          )}
          {draft === null ? (
            <article className="paper">{read(current.markdown)}</article>
          ) : (
            <textarea className="editing" value={draft} onChange={(e) => edit(e.target.value)} />
          )}
        </section>
      )}
    </>
  )
}
