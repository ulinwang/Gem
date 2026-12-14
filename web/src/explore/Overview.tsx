import { useState } from 'react'
import { ArrowUpRight, BookOpenText, ChartSpline, ChevronRight, CircleDot, Fingerprint, Network as Nodes, Quote, UsersRound } from 'lucide-react'
import Chart from './Chart'
import { color, format, labelOf, t, titleOf, type Datum, type Props } from './common'

export default function Overview({analysis,lang,onPage,showPanel,onEvidence,works}:Props & {showPanel:(page:string,id?:string)=>void}){
  const {sections:s,metrics}=analysis
  const panel=(section:string,id:string)=>s[section]?.find(p=>p.id===id)
  const [tab,setTab]=useState('authors')
  const [counts,setCounts]=useState('annual')
  const choices=[
    {key:'authors',label:t(lang,'作者','Authors'),page:'collaboration'},
    {key:'institutions',label:t(lang,'机构','Institutions'),page:'collaboration'},
    {key:'direct',label:t(lang,'引文','Citations'),page:'citations'},
  ].filter(c=>panel(c.page,c.key)?.nodes?.length)
  const active=choices.find(c=>c.key===tab)??choices[0]
  const graph=active && panel(active.page,active.key)
  const groups=new Set(graph?.nodes?.map(n=>n.group).filter(Boolean))
  const clusters=panel('topics','clusters')?.rows??[]
  const annual=panel('metrics',counts)
  const top=panel('citations','highly_cited')?.rows?.slice(0,5)??[]
  const qual=panel('quality','availability')?.rows?.slice(0,6)??[]
  const total=Number(metrics.total)||works.length
  const recorded=panel('metrics','annual')?.rows??[]
  const first=recorded[0]?.label, last=recorded.at(-1)?.label
  const cards=[
    {icon:BookOpenText,label:t(lang,'纳入文献','Included works'),value:total,meta:first?(first===last?first:first+' – '+last):'OpenAlex',target:'metrics'},
    {icon:Quote,label:t(lang,'全库被引','Global citations'),value:metrics.citations,meta:'OpenAlex',target:'citations'},
    {icon:UsersRound,label:t(lang,'研究作者','Authors'),value:metrics.authors,meta:format(metrics.institutions)+' '+t(lang,'家机构','institutions'),target:'collaboration'},
    {icon:ChartSpline,label:t(lang,'领域加权影响力','Field-weighted impact'),value:typeof metrics.fwci==='number'?metrics.fwci.toFixed(2):metrics.fwci,
      meta:'FWCI',target:'metrics',id:'normalized'},
  ]
  const pick=(d:Datum)=>{
    if (d.ids?.length) onEvidence(d.ids,labelOf(d,lang))
    else if (active) showPanel(active.page,active.key)
  }
  return <>
    <div className="gx-kpis">
      {cards.map(({icon:Icon,label,value,meta,target,id},i)=>
        <button key={i} className="gx-card gx-kpi" onClick={()=>showPanel(target,id)}>
          <span><Icon size={17} color={color(i)}/>{label}</span>
          <strong>{format(value)}</strong><span className="gx-sub">{meta}</span>
        </button>)}
    </div>
    <div className="gx-overview">
      <section className="gx-card gx-wide">
        <div className="gx-head">
          <h3><Nodes/>{t(lang,'研究网络','Research network')}</h3>
          <div className="gx-right">
            <div className="gx-segments">{choices.map(c=>
              <button key={c.key} aria-pressed={active===c} onClick={()=>setTab(c.key)}>{c.label}</button>)}
            </div>
            <button className="gx-icon" title={t(lang,'打开图谱','Open graph')} onClick={()=>showPanel(active?.page??'collaboration',active?.key)}><ArrowUpRight/></button>
          </div>
        </div>
        {graph?<div className="gx-graph-card">
          <Chart panel={graph} lang={lang} select={pick} preview/>
          <div className="gx-small-note">
            <span>{Math.min(135,graph.nodes?.length??0)} / {graph.nodes?.length} {t(lang,'个节点','nodes')}
              {groups.size>0 && ' · '+groups.size+' '+t(lang,'个社群','communities')}</span>
            <button onClick={()=>showPanel(active.page,active.key)}>{t(lang,'探索图谱','Explore graph')}<ChevronRight size={14}/></button>
          </div>
        </div>:<div className="gx-placeholder">{t(lang,'暂无可映射的合作或引文关系','No collaboration or citation links found')}</div>}
      </section>
      <section className="gx-card">
        <div className="gx-head">
          <h3><Fingerprint/>{t(lang,'研究主题','Topics')} <small>{format(metrics.topics ?? clusters.length)}</small></h3>
          <button className="gx-icon" title={t(lang,'全部主题','All topics')} onClick={()=>onPage('topics')}><ArrowUpRight/></button>
        </div>
        <div className="gx-ranks">
          {clusters.slice(0,5).map((row,i)=>
            <button key={i} onClick={()=>row.ids?.length?pick(row):onPage('topics')} title={labelOf(row,lang)}>
              <div className="gx-rank-label"><i style={{background:color(i)}}/><span>{labelOf(row,lang)}</span><strong>{format(row.value)}</strong></div>
              <div className="gx-track"><i style={{background:color(i),width:Math.min(100,100*row.value/Math.max(total,1))+'%'}}/></div>
            </button>)}
          {!clusters.length&&<div className="gx-placeholder">{t(lang,'样本尚未形成稳定的主题簇','No stable topic clusters')}</div>}
        </div>
        <div className="gx-bottom"><button onClick={()=>onPage('evolution')}>{t(lang,'追踪主题演化','Trace topic evolution')}<ChevronRight size={14}/></button></div>
      </section>
      <section className="gx-card gx-wide">
        <div className="gx-head">
          <h3><ChartSpline/>{t(lang,'年度趋势','Annual trends')}</h3>
          <div className="gx-right"><div className="gx-segments">
            {[['annual',t(lang,'发文','Works')],['citation_trend',t(lang,'被引','Citations')]].map(([id,label])=>
              <button key={id} aria-pressed={id===counts} onClick={()=>setCounts(id)}>{label}</button>)}
          </div>
          <button className="gx-icon" title={annual?titleOf(annual,lang):'Open'} onClick={()=>showPanel('metrics',counts)}><ArrowUpRight/></button>
          </div>
        </div>
        {annual && <div className="gx-mini"><Chart panel={annual} lang={lang} preview
          select={row=>row.ids?.length?onEvidence(row.ids,labelOf(row,lang)):showPanel('metrics',counts)}/></div>}
      </section>
      <section className="gx-card">
        <div className="gx-head">
          <h3><CircleDot/>{t(lang,'字段覆盖率','Data coverage')}</h3>
          <button className="gx-icon" title={t(lang,'数据质量','Data quality')} onClick={()=>onPage('quality')}><ArrowUpRight/></button>
        </div>
        <div className="gx-quality">
          {qual.map((r,i)=>
            <button key={i} onClick={()=>onPage('quality')}>
              <span>{labelOf(r,lang)}</span>
              <div className="gx-track"><i style={{width:r.coverage,background:parseFloat(r.coverage)<50?color(1):color(0)}}/></div>
              <strong>{r.coverage}</strong>
            </button>)}
        </div>
      </section>
    </div>
    {top.length>0 && <section className="gx-card">
      <div className="gx-head"><h3><Quote/>{t(lang,'高被引文献','Most cited works')}</h3>
        <button className="gx-icon" title={t(lang,'高被引分析','Citation details')} onClick={()=>showPanel('citations','highly_cited')}><ArrowUpRight/></button>
      </div>
      <div className="gx-top">{top.map((row,i)=><button key={i} onClick={()=>pick(row)}>
        <span>0{i+1}</span><span>{row.label}</span><b>{format(row.value)}</b><ChevronRight size={16}/>
      </button>)}</div>
    </section>}
  </>
}
