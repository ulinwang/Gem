import { useMemo, useState } from 'react'
import { ArrowDownNarrowWide, ArrowUpNarrowWide, ChevronLeft, ChevronRight } from 'lucide-react'
import { asRows, dataColumns, field, format, labelOf, t, type ChartProps } from './common'

type TableProps = ChartProps & {
  nodesTab?: boolean
  onTabChange?: (nodes: boolean) => void
}
export default function Table({panel, lang, select, selected, nodesTab, onTabChange}: TableProps) {
  const [sort,setSort] = useState('')
  const [desc,setDesc] = useState(true)
  const [page,setPage] = useState(0)
  const [localTab,setLocalTab] = useState(false)
  const nodesActive = nodesTab ?? localTab
  const rows = useMemo(() => nodesActive && panel.nodes ? panel.nodes : asRows(panel,lang), [panel,lang,nodesActive])
  const columns = ['label', 'value', ...dataColumns(rows).filter(key => key !== 'label' && key !== 'value')]
  const ordered = !sort ? rows : rows.slice().sort((a,b) => {
    const x = a[sort], y = b[sort]
    if (x == null || y == null) return x == null ? (y == null ? 0 : 1) : -1
    const cmp = typeof x === 'number' && typeof y === 'number' ? x-y : String(x).localeCompare(String(y), lang, {numeric:true})
    return desc ? -cmp : cmp
  })
  const limit = 12, pages = Math.ceil(rows.length / limit), current = Math.max(0,Math.min(page,pages-1))
  return <div className="gx-table">
    {!!panel.edges?.length && <div className="gx-segments">
      {[false,true].map(nodes => <button key={String(nodes)} aria-pressed={nodesActive === nodes} onClick={() => {
        (onTabChange ?? setLocalTab)(nodes); setPage(0); setSort('')
      }}>{nodes ? t(lang,'节点','Nodes') : t(lang,'关系','Edges')}</button>)}
    </div>}
    <div className="gx-scroll">
      <table>
        <thead><tr><th>#</th>{columns.map(key => <th key={key} aria-sort={key === sort ? desc ? 'descending' : 'ascending' : undefined}>
          <button onClick={() => { setDesc(sort !== key || !desc); setSort(key); setPage(0) }}>
            {field(key,lang)}{key === sort && (desc ? <ArrowDownNarrowWide size={14}/> : <ArrowUpNarrowWide size={14}/>)}
          </button>
        </th>)}</tr></thead>
        <tbody>{ordered.slice(current*limit,(current+1)*limit).map((row,i) =>
          <tr key={i} className={row === selected ? 'gx-active' : ''} onClick={() => select(row)}>
            <td>{current*limit+i+1}</td>
            {columns.map(key => {
              const content = key === 'label' ? labelOf(row,lang) : format(row[key])
              return <td key={key} title={content}>{key === 'label' ?
                <button onClick={ev => {ev.stopPropagation(); select(row)}}>{content}</button> : content}</td>
            })}
          </tr>)}</tbody>
      </table>
    </div>
    <div className="gx-pagination">
      <span>{format(rows.length)} {t(lang,'条记录','records')}</span>
      <button className="gx-icon" disabled={current === 0} onClick={() => setPage(current-1)} aria-label={t(lang,'上一页','Previous')}><ChevronLeft/></button>
      <span>{pages ? current+1 : 0} / {pages}</span>
      <button className="gx-icon" disabled={current+1 >= pages} onClick={() => setPage(current+1)} aria-label={t(lang,'下一页','Next')}><ChevronRight/></button>
    </div>
  </div>
}
