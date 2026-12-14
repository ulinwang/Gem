import { useMemo, useState } from 'react'
import { geoNaturalEarth1, geoPath } from 'd3'
import { feature } from 'topojson-client'
import countries from 'world-atlas/countries-110m.json'
import { colorBy, font, format, ink, labelOf, muted, t, truncate, type ChartProps, type Vertex } from './common'

const project = geoNaturalEarth1().fitExtent([[20,15],[940,530]],{type:'Sphere'})
const path = geoPath(project)
const regions = feature(countries as any, countries.objects.countries as any) as unknown as GeoJSON.FeatureCollection
const shapes = regions.features.map(f=>path(f)??'')
export default function Spatial({panel,select,lang,selected}: ChartProps) {
  const dots = useMemo(()=> (panel.nodes ?? panel.rows ?? []).filter(n => Number.isFinite(n.x) && Number.isFinite(n.y))
    .map(v=>({v,point:project([v.x!,v.y!])!})),[panel])
  const [hover,setHover] = useState<string>()
  const coords = new Map(dots.map(({v,point})=>[v.id,point]))
  const max = dots.reduce((m,d)=>Math.max(m,d.v.value),1)
  const risk = colorBy(dots.map(d=>d.v))
  const list = [...dots].sort((a,b)=>a.v.value-b.v.value)
  const high = Number.isFinite(max) && max>0 ? max:1
  const pick = list.find(d=>hover && d.v.id===hover || selected===d.v)
  const maxEdge = panel.edges?.reduce((m,e)=>Math.max(m,e.value),1) || 1
  return <svg data-chart="1" viewBox="0 0 960 555" fontFamily={font}>
    <path d={path({type:'Sphere'})??''} fill="#f6faf8" stroke="#e0eae5"/>
    {shapes.map((d,i)=><path d={d} key={i} fill="#dce6de" stroke="white" strokeWidth={0.8}/>)}
    {panel.edges?.map((edge,i)=>{
      const start = coords.get(edge.source),end = coords.get(edge.target)
      if(!start || !end) return null
      const [x,y]=start,[a,b]=end
      const on = hover && (edge.source===hover || edge.target===hover)
      return <path key={i} d={`M${x} ${y} Q${(x+a)/2} ${Math.max(8,(y+b)/2-Math.abs(x-a)*.28)} ${a} ${b}`}
        stroke={on?'#b3492f':'#488f7e'} strokeWidth={1+Math.sqrt(edge.value/maxEdge)*3} opacity={hover?on?0.85:0.04:0.43}
        fill="none" style={{cursor:'pointer'}} onClick={()=>select(edge)}>
        <title>{edge.source} ↔ {edge.target} · {format(edge.value)}</title>
      </path>
    })}
    {list.map(({v,point:[x,y]},i)=>{
      const fill=risk(v as Vertex)
      const r=4+13*Math.sqrt(v.value/high)
      return <g key={i} onMouseEnter={()=>setHover(v.id)} onMouseLeave={()=>setHover(undefined)}
        onClick={()=>select(v)} style={{cursor:'pointer'}}>
        <circle cx={x} cy={y} r={r} fill={fill} fillOpacity={0.72} stroke={pick?.v===v?ink:'white'} strokeWidth={1.5}/>
        <title>{labelOf(v,lang)} · {format(v.value)}</title>
      </g>
    })}
    <text x={480} y={541} fontSize={16} fill={pick?ink:muted} textAnchor="middle">
      {pick ? truncate(labelOf(pick.v,lang),74)+' · '+format(pick.v.value):t(lang,'节点大小表示权重，弧线表示合作','Node size indicates weight. Arcs show collaboration.')}
    </text>
  </svg>
}
