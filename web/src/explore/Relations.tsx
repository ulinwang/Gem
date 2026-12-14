import { useState } from 'react'
import { arc, chord, chordDirected, descending, ribbon, type ChordGroup } from 'd3'
import { color, colorBy, font, format, ink, labelOf, t, truncate, type ChartProps, type Relation, type Vertex } from './common'

function Dual({panel,lang,select}: ChartProps) {
  const [hover,setHover]=useState<string>()
  const edges = panel.edges ?? []
  const marks = new Map<string,{v:Vertex,x:number,y:number}>()
  const byGroup = colorBy(panel.nodes??[])
  const cols = (['source','target'] as const).map((side,i)=>{
    const ids=new Set(edges.map(e=>e[side]))
    const entries = (panel.nodes??[]).filter(n=>ids.has(n.id)).sort((a,b)=>String(a.group).localeCompare(String(b.group)) || b.value-a.value)
    entries.forEach((v,j)=>marks.set(side+v.id,{v,x:i===0?256:704,y:46+(j+.5)*500/entries.length}))
    return entries
  })
  const max=edges.reduce((m,v)=>Math.max(m,v.value),1)
  const maxNode=(panel.nodes??[]).reduce((m,v)=>Math.max(m,v.value),1)
  return <svg data-chart="1" viewBox="0 0 960 580" fontFamily={font}>
    <text x={256} y={28} fontSize={16} fill={ink} textAnchor="end">{t(lang,'施引期刊','Citing sources')}</text>
    <text x={704} y={28} fontSize={16} fill={ink}>{t(lang,'被引期刊','Cited sources')}</text>
    {edges.map((e,i)=>{
      const a=marks.get('source'+e.source), b=marks.get('target'+e.target)
      if (!a||!b) return null
      const hot=hover && [e.source,e.target].includes(hover)
      return <path key={i} d={`M${a.x} ${a.y} C500 ${a.y} 460 ${b.y} ${b.x} ${b.y}`}
        fill="none" stroke={byGroup(a.v)} strokeWidth={1.2+9*Math.sqrt(e.value/max)}
        opacity={hover ? hot?0.88:0.05:0.48} style={{cursor:'pointer'}} onClick={()=>select(e)}>
        <title>{labelOf(a.v,lang)} → {labelOf(b.v,lang)} · {format(e.value)}</title>
      </path>
    })}
    {cols.map((col,i)=>col.map((v,j)=>{
      const point=marks.get((i===0?'source':'target')+v.id)!
      const show=hover===v.id || j%Math.ceil(col.length/27)===0
      return <g key={i+v.id} transform={`translate(${point.x},${point.y})`} style={{cursor:'pointer'}}
        onMouseOver={()=>setHover(v.id)} onMouseLeave={()=>setHover(undefined)} onClick={()=>select(v)}>
        <circle r={3+Math.sqrt(v.value/maxNode)*7} fill={byGroup(v)} stroke="#fff"/>
        {show && <text x={i===0?-15:15} y={4} fontSize={13} textAnchor={i===0?'end':'start'} fill={ink}
          paintOrder="stroke" stroke="white" strokeWidth={3}>{truncate(labelOf(v,lang),30)}</text>}
        <title>{labelOf(v,lang)} · {v.group} · {format(v.value)}</title>
      </g>
    }))}
  </svg>
}
function ChordView({panel,select,lang}:ChartProps){
  const [index,setIndex]=useState<number>()
  const nodes=(panel.nodes??[]).slice(0,120)
  const ids=new Map(nodes.map((v,i)=>[v.id,i]))
  const matrix=nodes.map(()=>nodes.map(()=>0))
  const edges = new Map<string,Relation>()
  for(const relation of panel.edges??[]) {
    const i=ids.get(relation.source),j=ids.get(relation.target)
    if (i==null || j==null) continue
    matrix[i][j]+=relation.value
    edges.set(i+'-'+j,relation)
    if (!panel.directed) {
      matrix[j][i]+=relation.value
      edges.set(j+'-'+i,relation)
    }
  }
  const groups = (panel.directed?chordDirected():chord()).padAngle(Math.min(.045,1.6/nodes.length)).sortSubgroups(descending)(matrix)
  const path = arc<ChordGroup>().innerRadius(197).outerRadius(217)
  const link = ribbon().radius(195)
  return <svg data-chart="1" viewBox="0 0 960 605" fontFamily={font}><g transform="translate(480 300)">
    {groups.map(({source,target},k)=>{
      const i=source.index,j=target.index
      const d=edges.get(i+'-'+j)
      if (!d) return null
      return <path key={k} d={link({source:{...source,radius:195},target:{...target,radius:195}})??''} fill={color(i)}
        style={{cursor:'pointer'}} fillOpacity={index==null?.46:[i,j].includes(index)?.84:.055}
        stroke="white" strokeWidth={.55} onClick={()=>select(d)}>
        <title>{labelOf(nodes[i],lang)} ↔ {labelOf(nodes[j],lang)} · {format(d.value)}</title>
      </path>
    })}
    {groups.groups.map(g=>{
      const i=g.index, theta=(g.startAngle+g.endAngle)/2,flip=theta>Math.PI
      const a=theta*180/Math.PI-90
      const label=labelOf(nodes[i],lang)
      return <g key={i} style={{cursor:'pointer'}} onMouseEnter={()=>setIndex(i)} onMouseLeave={()=>setIndex(undefined)}
        onClick={()=>select(nodes[i])}>
        <title>{label} · {format(nodes[i].value)}</title>
        <path fill={color(i)} d={path(g)??''}/>
        {(g.endAngle-g.startAngle>0.08||i%Math.ceil(nodes.length/28)===0||index===i) &&
          <text transform={`rotate(${a}) translate(226) rotate(${flip?180:0})`} y="4" fontSize={14}
            textAnchor={flip?'end':'start'} fill={ink}>{truncate(label,Math.abs(Math.cos(theta))>.85?10:18)}</text>}
      </g>
    })}
  </g></svg>
}
export default function Relations(props:ChartProps){
  return props.panel.kind==='dual'?<Dual {...props}/>:<ChordView {...props}/>
}
