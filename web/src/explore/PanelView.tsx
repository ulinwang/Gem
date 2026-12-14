import { useEffect, useMemo, useRef, useState } from 'react'
import { ArrowUpRight, ChartNoAxesCombined, Download, Expand, Info, ListFilter, Minimize, Search, Table2, X } from 'lucide-react'
import type { Panel } from '../types'
import { downloadChart, downloadData } from './export'
import Chart from './Chart'
import Table from './Table'
import { color, field, format, labelOf, methodOf, ratio, subset, t, titleOf, yearsOf, type Datum, type Props } from './common'

type ViewerProps = Props & {panel: Panel}

function Inspector({lang,panel,selection,setSelection,onEvidence,works}: ViewerProps & {
  selection?: Datum, setSelection:(r?:Datum)=>void
}) {
  const [positions,setPositions]=useState(0)
  const items = useMemo(()=>[...(panel.nodes?.length?panel.nodes:panel.rows??[])].sort((a,b)=>b.value-a.value),[panel])
  const ranked=useMemo(()=>{
    if(panel.id!=='embedding') return items
    const groups = new Map<string,{label:string,value:number,ids:string[]}>()
    for (const row of items) {
      const label=String(row.group??'—')
      const group=groups.get(label)??{label,value:0,ids:[]}
      group.value+=1
      if(group.ids.length<50)group.ids.push(...(row.ids??[]))
      groups.set(label,group)
    }
    return [...groups.values()].sort((a,b)=>b.value-a.value)
  },[panel.id,items])
  const top=ranked.slice(positions,positions+9)
  if (!selection) return <div className="gx-inspector">
    <h4><ListFilter size={15}/>{panel.id==='embedding'?t(lang,'按主题分组','By theme'):panel.nodes?.length?t(lang,'节点权重','Node weights'):t(lang,'数值排行','Ranked items')}</h4>
    <p className="gx-muted">{t(lang,'点选图表或下列条目，查看指标和文献依据。','Select an item to inspect its metrics and evidence.')}</p>
    <div className="gx-list">
      {top.map((row,i)=><button key={i} onClick={()=>setSelection(row)} title={labelOf(row,lang)}>
        <small>{positions+i+1}</small>
        <span>{'start' in row && row.start ? row.start+' · ':''}{labelOf(row,lang)}</span><strong>{format(row.value)}</strong>
      </button>)}
    </div>
    {ranked.length>9&&<div className="gx-pagination">
      <button className="gx-link" disabled={positions===0} onClick={()=>setPositions(v=>Math.max(0,v-9))}>{t(lang,'上一页','Previous')}</button>
      <span>{Math.floor(positions/9)+1} / {Math.ceil(ranked.length/9)}</span>
      <button className="gx-link" disabled={positions+9>=ranked.length} onClick={()=>setPositions(v=>v+9)}>{t(lang,'下一页','Next')}</button>
    </div>}
  </div>
  const evidence=Array.from(new Set(selection.ids??[]))
  const papers=new Map(works.map(w=>[w.id,w]))
  const nodeLabel=(id:string)=>items.find(n=>n.id===id)?.label??id
  const label='source' in selection && !('label' in selection) ?
    nodeLabel(selection.source)+(panel.directed?' → ':' ↔ ')+nodeLabel(selection.target):labelOf(selection,lang)
  const fields=Object.entries(selection).filter(([k,v])=>!['ids','label','label_en','years','source','target'].includes(k)&&v!==''&&v!=null)
  const series='years' in selection && selection.years?Object.entries(selection.years as Record<string,number>):[]
  const max=series.reduce((m,[,v])=>Math.max(m,v),1)
  return <div className="gx-inspector">
    <div className="gx-head"><h4>{t(lang,'详情与证据','Details & evidence')}</h4>
      <button className="gx-icon" onClick={()=>setSelection()} title={t(lang,'返回','Back')}><X/></button>
    </div>
    <h5>{label}</h5>
    <dl>{fields.map(([k,v])=><div key={k}><dt>{field(k,lang)}</dt><dd>{format(v)}</dd></div>)}</dl>
    {series.length>1&&<div className="gx-year-list">
      <div>{series.map(([year,n],i)=><i key={year} title={year+' · '+n} style={{height:100*n/max+'%',background:color(i%2?5:0)}}/>)}</div>
      <span><small>{series[0][0]}</small><small>{series.at(-1)?.[0]}</small></span>
    </div>}
    {!!evidence.length&&<>
      <div className="gx-head"><h4>{t(lang,'关联文献','Linked works')}</h4>
        <button className="gx-link" onClick={()=>onEvidence(evidence,label)}>{t(lang,'查看','View')} {evidence.length}<ArrowUpRight size={13}/></button>
      </div>
      <div className="gx-evidence">{evidence.slice(0,3).map(id=><button key={id} onClick={()=>onEvidence([id],label)}>
        <span>{papers.get(id)?.title??id}</span>
        <small>{[papers.get(id)?.publication_year,papers.get(id)?.source].filter(Boolean).join(' · ')}</small>
      </button>)}</div>
    </>}
  </div>
}

function PanelView(props: ViewerProps) {
  const {panel,lang} = props
  const [search,setSearch]=useState('')
  const [from,setFrom]=useState(0), [to,setTo]=useState(0)
  const [kind,setKind]=useState(panel.kind)
  const [rows,setRows]=useState(panel.kind==='table')
  const [nodesTab,setNodesTab]=useState(false)
  const [selected,setSelected]=useState<Datum>()
  const [expanded,setExpanded]=useState(false)
  const [exportError,setExportError]=useState(false)
  const visual=useRef<HTMLDivElement>(null)
  const menu=useRef<HTMLDetailsElement>(null)
  const years=useMemo(()=>{
    const all=(panel.nodes || panel.rows || []).flatMap(d=>yearsOf(d)??[])
    return [...new Set(all)].sort((a,b)=>a-b)
  },[panel])
  const source=useMemo(()=>{
    const p=subset(panel,search.trim(),from||to?[from||0,to||9999]:undefined)
    if (kind==='matrix' && p.nodes) {
      const labels=new Map(p.nodes.map(v=>[v.id,labelOf(v,lang)]))
      const cells=(p.edges??[]).flatMap(e=>{
        const label=labels.get(e.target),group=labels.get(e.source)
        return label&&group?[{...e,label,group},...(!panel.directed?[{...e,label:group,group:label}]:[])]:[]
      })
      return {...p,kind,rows:cells,nodes:undefined,edges:undefined}
    }
    return {...p,kind}
  },[panel,search,from,to,kind,lang])
  const count = source.nodes?.length || source.rows?.length || 0
  useEffect(()=>{setSelected(undefined);setExportError(false)},[source,rows,nodesTab])
  useEffect(()=>{
    const close=(e:KeyboardEvent)=>{if(e.key==='Escape') setExpanded(false)}
    const outside=(e:PointerEvent)=>{if(menu.current&&!menu.current.contains(e.target as Node)) menu.current.open=false}
    document.addEventListener('keydown',close)
    document.addEventListener('pointerdown',outside)
    return ()=>{document.removeEventListener('keydown',close);document.removeEventListener('pointerdown',outside)}
  },[])
  const save=async(format:'svg'|'png'|'csv'|'json')=>{
    if (menu.current) menu.current.open=false
    setExportError(false)
    try{
      if (format==='csv'||format==='json') downloadData(source,lang,format,rows && nodesTab)
      else if (visual.current) await downloadChart(visual.current,titleOf(panel,lang),format)
    } catch {setExportError(true)}
  }
  const views: Record<string,string>={
    graph:t(lang,'网络','Network'),ring:t(lang,'年轮','Tree rings'),
    chord:t(lang,'弦图','Chord'),matrix:t(lang,'矩阵','Matrix'),
  }
  if (!panel.nodes?.some(n=>n.years)) delete views.ring
  const graph=panel.nodes?.length && ['graph','chord','ring'].includes(panel.kind)
  const title=titleOf(panel,lang)
  const noGraph=panel.kind==='table'
  const chartProps={panel:source,lang,select:setSelected,selected}
  const description=methodOf(panel,lang)
  const showInspect=count>0 && (selected || (!rows&&source.id!=='availability'))
  return <section className={'gx-card gx-panel'+(expanded?' gx-expanded':'')}>
    <div className="gx-head">
      <div className="gx-title">
        <h3>{title}</h3>
        {panel.coverage!=null&&<span className={'gx-coverage'+(panel.coverage<.5?' gx-low':'')}>
          {t(lang,'覆盖','Coverage')} {ratio(panel.coverage)}
        </span>}
      </div>
      <div className="gx-right">
        {!noGraph&&<div className="gx-segments">
          <button onClick={()=>setRows(false)} aria-pressed={!rows}><ChartNoAxesCombined size={15}/>{t(lang,'图表','Chart')}</button>
          <button onClick={()=>setRows(true)} aria-pressed={rows}><Table2 size={15}/>{t(lang,'数据','Data')}</button>
        </div>}
        <details className="gx-download" ref={menu}>
          <summary className="gx-icon" title={t(lang,'导出','Export')}><Download/></summary>
          <div>{(['svg','png','csv','json'] as const).map(format=>{
            const graphType=['svg','png'].includes(format)
            return <button key={format} onClick={()=>save(format)} disabled={!count || graphType&&rows}>
              {format.toUpperCase()} <small>{graphType?t(lang,'图形','Figure'):t(lang,'数据','Data')}</small>
            </button>
          })}</div>
        </details>
        <button className="gx-icon" title={expanded?t(lang,'关闭全屏','Exit fullscreen'):t(lang,'全屏','Fullscreen')} onClick={()=>setExpanded(v=>!v)}>{expanded?<Minimize/>:<Expand/>}</button>
      </div>
    </div>
    {exportError&&<p className="gx-error" role="alert">{t(lang,'图表尚不可导出。请检查数据或稍后重试。','The figure is unavailable. Check the data or try again.')}</p>}
    <div className="gx-filters">
      <label className="gx-search"><Search size={15}/><input type="search" value={search} onChange={ev=>setSearch(ev.target.value)}
        placeholder={t(lang,'搜索当前分析','Filter this analysis')}/></label>
      {!!graph && !rows && <select value={kind} onChange={ev=>setKind(ev.currentTarget.value)} aria-label={t(lang,'可视化类型','Visualization')}>
        {Object.entries(views).map(([key,label])=><option key={key} value={key}>{label}</option>)}
      </select>}
      {years.length>1&&<div className="gx-period">
        <select aria-label={t(lang,'开始年份','Start year')} value={from} onChange={e=>setFrom(Number(e.target.value))}>
          <option value="0">{t(lang,'起始年','From')}</option>
          {years.map(y=><option key={y} value={y} disabled={!!to&&to<y}>{y}</option>)}
        </select>
        <span>–</span>
        <select aria-label={t(lang,'结束年份','End year')} value={to} onChange={e=>setTo(Number(e.target.value))}>
          <option value="0">{t(lang,'结束年','To')}</option>
          {years.map(y=><option key={y} value={y} disabled={!!from&&from>y}>{y}</option>)}
        </select>
      </div>}
      {(from>0 || to>0 || search) && <button className="gx-link" onClick={()=>{setSearch('');setFrom(0);setTo(0)}}>{t(lang,'重置','Reset')}</button>}
      <small>{count} {source.nodes?.length?t(lang,'节点','nodes'):t(lang,'条目','items')}</small>
    </div>
    <div className="gx-visual-row">
      <div ref={visual} className={'gx-visual'+(rows?' gx-data':'') + (panel.id==='availability'?' gx-availability':'')}>
        {rows?<Table {...chartProps} nodesTab={nodesTab} onTabChange={setNodesTab}/>:<Chart {...chartProps}/>}
      </div>
      {showInspect&&<Inspector key={search+from+':'+to+kind} {...props} panel={source} selection={selected} setSelection={setSelected}/>}
    </div>
    {description && <div className="gx-method"><Info size={16}/><p><b>{t(lang,'分析口径','Method')}</b> {description}
      {years.length>1&&panel.nodes?.length?t(lang,' 年份筛选仅控制节点的首次出现年份，不重新计算指标。',' Year filters select nodes by first occurrence and do not recompute metrics.'):null}
    </p></div>}
  </section>
}

export default function Section(props:Props & {panels:Panel[], preferred?:string}) {
  const {panels,lang,preferred}=props
  const [id,setId]=useState(preferred||'')
  const current=panels.find(p=>p.id===id) || panels[0]
  if (!current) return <section className="gx-card gx-placeholder">{t(lang,'暂无分析结果','No results yet')}</section>
  return <>
    {panels.length>1 && <nav className="gx-tabs" aria-label={t(lang,'切换分析','Choose an analysis')}>
      {panels.map(panel=><button key={panel.id} aria-pressed={panel===current} onClick={()=>setId(panel.id)}>{titleOf(panel,lang)}</button>)}
    </nav>}
    <PanelView key={current.id} {...props} panel={current}/>
  </>
}
