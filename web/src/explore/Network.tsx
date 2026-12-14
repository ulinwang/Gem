import { lazy, Suspense, useEffect, useId, useMemo, useRef, useState, type PointerEvent } from 'react'
import { Maximize, Minus, Plus, Scan } from 'lucide-react'
import { ink, labelOf, format, font, t, truncate, type ChartProps } from './common'
import { layout, type Dot, type Layout, type Mode } from './Layout'
import { printable } from './export'

const LargeGraph = lazy(()=>import('./LargeGraph'))
const reset = {k:1,x:0,y:0}
type View = typeof reset

function coordinates(event: PointerEvent<SVGSVGElement>) {
  const svg = event.currentTarget
  const p = new DOMPoint(event.clientX,event.clientY)
  return p.matrixTransform(svg.getScreenCTM()!.inverse())
}

function Marks({drawing,lang,panel,preview,select,selected,hover,over,view=reset,dragStart}: ChartProps & {
  drawing: Layout, hover?: string, over?: (id?:string)=>void, view?:View,
  dragStart?: (dot: Dot, e: PointerEvent<SVGGElement>)=>void,
}) {
  const {dots,links,width,height}=drawing
  const id=useId().replaceAll(':','')
  const focus=hover || (selected && 'id' in selected ? selected.id as string : undefined)
  const connected=new Set<string>(focus ? [focus] : [])
  for (const link of links) {
    if (link.source.vertex.id===focus || link.target.vertex.id===focus) {
      connected.add(link.source.vertex.id)
      connected.add(link.target.vertex.id)
    }
  }
  const labels: [number,number,number][] = []
  const nodes = dots.slice().sort((a,b)=>a.rank-b.rank)
  return <g transform={`translate(${view.x},${view.y}) scale(${view.k})`}>
    <defs>
      <marker id={id+'arrow'} markerWidth="5" markerHeight="5" refX="5" refY="2.5" orient="auto" markerUnits="strokeWidth">
        <path d="M0 0L5 2.5 L0 5z" fill="#91a69f"/>
      </marker>
      <pattern id={id+'grid'} width="20" height="20" patternUnits="userSpaceOnUse">
        <circle cx="2" cy="2" r="0.85" fill="#e2ebe7"/>
      </pattern>
    </defs>
    <rect x={-width} y={-height} width={3*width} height={3*height} fill={`url(#${id}grid)`}/>
    {links.map(({source:a,target:b,relation,size},i)=>{
      const hovered=focus && (a.vertex.id===focus || b.vertex.id===focus)
      const dx=b.x-a.x,dy=b.y-a.y
      const scale = panel.directed ? Math.min(0.88,(b.r+2)/Math.max(1,Math.hypot(dx,dy))) : 0
      const path=`M${a.x} ${a.y} Q${(a.x+b.x)/2-dy*0.066} ${(a.y+b.y)/2+dx*0.066} ${b.x-dx*scale} ${b.y-dy*scale}`
      return <path key={i} d={path} fill="none"
        stroke={hovered||selected===relation?ink:a.fill} strokeWidth={selected===relation?size+2:size}
        opacity={focus ? hovered?0.9:0.075:links.length>550?0.27:0.38}
        markerEnd={panel.directed?`url(#${id}arrow)`:undefined}
        onClick={e=>{e.stopPropagation();select(relation)}} style={{cursor:'pointer'}}>
        <title>{labelOf(a.vertex,lang)} {panel.directed?'→':'↔'} {labelOf(b.vertex,lang)} · {format(relation.value)}</title>
      </path>
    })}
    {nodes.map(d=>{
      const v = d.vertex, value = labelOf(v,lang)
      const rings = panel.kind==='ring' && v.years ? Object.entries(v.years as Record<string,number>).sort() : []
      const highlight = focus===v.id
      const faded = Boolean(focus && !connected.has(v.id))
      return <g key={v.id} transform={`translate(${d.x},${d.y})`} opacity={faded?0.2:1}
        onMouseEnter={()=>over?.(v.id)} onMouseLeave={()=>over?.()}
        onPointerDown={e=>dragStart?.(d,e)}
        tabIndex={d.rank<60 ? 0 : -1} role="button" aria-label={value}
        onKeyDown={e=>{if(e.key==='Enter'||e.key===' ') {e.preventDefault();select(v)}}}
        style={{cursor:'pointer'}}>
        <title>{value} · {format(v.value)}</title>
        {(d.rank<10||highlight)&&<circle r={d.r+6} fill={d.fill} opacity={highlight?0.24:0.13}/>}
        <circle r={d.r} fill={d.fill} stroke={highlight?ink:'#fff'} strokeWidth={highlight?2.5:1.6}/>
        {rings.map(([year,n],j)=>{
          const c = Math.sqrt(rings.slice(0,rings.length-j).reduce((sum,x)=>sum+x[1],0) / (rings.reduce((sum,x)=>sum+x[1],0)||1))
          return <circle key={year} fill={j%2===0?d.fill:'#fff'} fillOpacity={j%2===0?1:0.4}
            r={c*d.r} stroke="#fff" strokeWidth={0.45}>
            <title>{value} · {rings[rings.length-j-1][0]} · {format(rings[rings.length-j-1][1]??n)}</title>
          </circle>
        })}
      </g>
    })}
    {nodes.map(d=>{
      const key=d.vertex.id
      if (focus && !connected.has(key)) return null
      if (focus!==key && d.rank>(preview?8:16)*view.k) return null
      const name = truncate(labelOf(d.vertex,lang),preview?18:24)
      const size = (preview?17:15)/Math.sqrt(view.k)
      const w = Math.min(name.length*size*0.56, 162)
      const x = Math.max(w/2+8,Math.min(width-w/2-8,d.x))
      const y = d.y > height-36 ? d.y-d.r-9 : d.y+d.r+size+4
      if (focus!==key && labels.some(([px,py,pw])=>Math.abs(y-py)<size*1.25&&Math.abs(x-px)<(w+pw)/2+8)) return null
      labels.push([x,y,w])
      return <text x={x} y={y} key={key} textAnchor="middle" fill={ink} fontSize={size}
        stroke="white" strokeWidth={5} strokeLinejoin="round" fontWeight="550" paintOrder="stroke" pointerEvents="none" >{name}</text>
    })}
  </g>
}

type Drag = {dot?: Dot, start: DOMPoint, x: number, y: number, moved: boolean}
export default function Network(props: ChartProps) {
  const {panel,preview,lang}=props
  const [mode,setMode]=useState<Mode>('force')
  const [view,setView]=useState<View>(reset)
  const [hover,setHover]=useState<string>()
  const [,setRevision]=useState(0)
  const [noGL,setNoGL]=useState(false)
  const [brush,setBrush]=useState(false)
  const [box,setBox]=useState<{x:number,y:number,width:number,height:number}>()
  const graph=useMemo(()=>layout(panel.nodes??[], panel.edges??[], mode, preview),[mode,panel,preview])
  const frame=useRef<HTMLDivElement>(null)
  const drag=useRef<Drag | undefined>(undefined)
  useEffect(()=>{setView(reset);setHover(undefined)},[graph])
  useEffect(()=>{
    if(mode!=='webgl'||!frame.current) return
    const elem=frame.current
    printable.set(elem,async()=>{
      const {renderToStaticMarkup}=await import('react-dom/server')
      return renderToStaticMarkup(<svg width="1440" height="855"
      viewBox={`0 0 ${graph.width} ${graph.height}`} fontFamily={font}><Marks {...props} drawing={graph}/></svg>)
    })
    return ()=>{printable.delete(elem)}
  },[mode,graph,props])
  const adjust=(factor:number)=>{
    setView(v=>{
      const k=Math.min(6,Math.max(0.45,v.k*factor))
      return {k,x:graph.width/2*(1-k/v.k)+v.x*k/v.k,y:graph.height/2*(1-k/v.k)+v.y*k/v.k}
    })
  }
  const stop = (ev: PointerEvent<SVGSVGElement>)=>{
    const d=drag.current
    if (!d) return
    if (brush && box && ev.type==='pointerup') {
      const chosen=graph.dots.filter(dot=>{
        const x=dot.x*view.k+view.x,y=dot.y*view.k+view.y
        return x>=box.x&&x<=box.x+box.width&&y>=box.y&&y<=box.y+box.height
      })
      if (chosen.length) {
        const ids=Array.from(new Set(chosen.flatMap(d=>d.vertex.ids??[])))
        props.select({label:t(lang,'框选节点','Selected nodes'),value:chosen.length,ids})
      }
    }
    setBox(undefined)
    if (!d.moved && d.dot && ev.type==='pointerup') props.select(d.dot.vertex)
    drag.current=undefined
    setHover(undefined)
  }
  const vertexCount=panel.nodes?.length??0
  const years=new Set(graph.dots.map(d=>d.vertex.year).filter(Boolean))
  return <div className="gx-network" ref={frame}>
    {mode!=='webgl'?<svg data-chart="1" viewBox={`0 0 ${graph.width} ${graph.height}`}
      fontFamily={font} style={brush?{cursor:'crosshair'}:undefined} onPointerDown={ev=>{
        if (!brush && ev.target instanceof SVGPathElement) return
        ev.currentTarget.setPointerCapture(ev.pointerId)
        const target=drag.current
        const start=coordinates(ev)
        drag.current={start,dot:target?.dot,x:target?.dot?.x??view.x,y:target?.dot?.y??view.y,moved:false}
      }} onPointerMove={ev=>{
        const d=drag.current
        if (!d) return
        const p=coordinates(ev)
        const dx=p.x-d.start.x,dy=p.y-d.start.y
        if (!d.moved && Math.hypot(dx,dy) < 4) return
        d.moved=true
        if (brush) {
          setBox({x:Math.min(p.x,d.start.x),y:Math.min(p.y,d.start.y),width:Math.abs(dx),height:Math.abs(dy)})
        } else if (d.dot) {
          d.dot.x=d.x+dx/view.k;d.dot.y=d.y+dy/view.k
          setRevision(s=>s+1)
        } else {
          setView({...view,x:d.x+dx,y:d.y+dy})
        }
      }} onPointerUp={stop} onPointerCancel={stop} onLostPointerCapture={stop}
        onWheel={e=>{if (e.ctrlKey || e.metaKey) adjust(e.deltaY<0?1.11:1/1.11)}}>
      <Marks {...props} drawing={graph} view={view} hover={hover} over={setHover}
        dragStart={dot=>{drag.current={dot,x:dot.x,y:dot.y,moved:false,start:new DOMPoint()}}}/>
      {box&&<rect {...box} fill="#12655722" stroke="#126557" strokeDasharray="4 3" pointerEvents="none"/>}
    </svg>:<Suspense fallback={<div className="gx-placeholder">WebGL…</div>}>
      <LargeGraph {...props} drawing={graph} fallback={()=>{setMode('force');setNoGL(true)}}/>
    </Suspense>}
    {!preview&&<div className="gx-network-top">
      <select value={mode} aria-label={t(lang,'图谱布局','Layout')} onChange={ev=>setMode(ev.currentTarget.value as Mode)}>
        <option value="force">{t(lang,'力导向布局','Force layout')}</option>
        <option value="orbit">{t(lang,'环形布局','Circular')}</option>
        {years.size>1 && <option value="timeline">{t(lang,'时间分布','Time layout')}</option>}
        {!noGL && <option value="webgl">{t(lang,'大图 · WebGL','Large · WebGL')}</option>}
      </select>
      {noGL && <span>{t(lang,'WebGL 不可用，已切换至 SVG','WebGL unavailable. Using SVG.')}</span>}
    </div>}
    {!preview&&mode!=='webgl'&&<div className="gx-zoom">
      <button className="gx-icon" title={t(lang,'框选节点','Select nodes')} aria-pressed={brush} onClick={()=>setBrush(v=>!v)}><Scan/></button>
      <button className="gx-icon" title={t(lang,'放大','Zoom in')} onClick={()=>adjust(1.25)}><Plus/></button>
      <button className="gx-icon" title={t(lang,'缩小','Zoom out')} onClick={()=>adjust(0.8)}><Minus/></button>
      <button className="gx-icon" title={t(lang,'重置视角','Reset zoom')} onClick={()=>setView(reset)}><Maximize/></button>
    </div>}
    {!preview&&<div className="gx-net-stats">
      {graph.dots.length}{vertexCount>graph.dots.length && ' / '+vertexCount} {t(lang,'节点','nodes')} · {graph.links.length} {t(lang,'条关系','edges')}
      {vertexCount>graph.dots.length && t(lang,' · 按连接数选点',' · by degree')}
    </div>}
  </div>
}
