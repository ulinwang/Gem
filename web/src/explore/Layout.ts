import { forceCollide, forceLink, forceManyBody, forceSimulation, forceX, forceY, type SimulationNodeDatum } from 'd3'
import { color, type Relation, type Vertex } from './common'

export type Dot = SimulationNodeDatum & {
  vertex: Vertex
  x: number
  y: number
  r: number
  fill: string
  rank: number
}
export type Link = {source:Dot,target:Dot, relation: Relation, size:number}
export type Layout = {dots: Dot[], links: Link[], width: number, height: number}
export type Mode = 'force' | 'orbit' | 'timeline' | 'webgl'

export function layout(vertices: Vertex[],edges: Relation[],mode: Mode,preview=false): Layout {
  const width = 960, height = preview ? 484 : 570
  const degree = new Map<string,number>()
  for (const e of edges) {
    degree.set(e.source,(degree.get(e.source) || 0)+1)
    degree.set(e.target,(degree.get(e.target) || 0)+1)
  }
  const sorted = [...vertices].sort((a,b) => (degree.get(b.id)??0) - (degree.get(a.id)??0) || b.value-a.value)
  const sampled = sorted.slice(0,preview ? 135 : mode === 'webgl' ? 3000 : 285)
  const groupIDs = Array.from(new Set(sampled.map(v => v.group))).sort()
  const groups = new Map(groupIDs.map((group,index) => [group,index]))
  const count = sampled.length
  const max = sampled.reduce((m,v)=>Math.max(m,v.value),1)
  const each: Dot[] = sampled.map((v,i) => {
    const a = i*2*Math.PI/count
    const rank = groups.get(v.group) ?? 0
    const r = Math.max(2, 4 + Math.sqrt(Math.max(0,v.value) / max)*11 + 6*Math.sqrt((degree.get(v.id)||0)/Math.max(1,degree.get(sampled[0].id)||0)))
    return {vertex:v,x:Math.cos(a)*width/3,y:Math.sin(a)*height/3,
      r:count>300?r*0.65:r,fill:color(rank),rank:i}
  })
  const byId = new Map(each.map(n => [n.vertex.id,n]))
  const maxEdge = edges.reduce((m,e) => Math.max(m,e.value),1)
  const links: Link[] = edges.filter(e=>byId.has(e.source)&&byId.has(e.target)).map(e => ({
    source:byId.get(e.source)!, target:byId.get(e.target)!,relation:e,
    size:0.9 + 2.4*Math.sqrt(e.value/maxEdge),
  }))
  if (mode === 'orbit') {
    each.sort((a,b)=>String(a.vertex.group).localeCompare(String(b.vertex.group)))
    each.forEach((dot,i)=>{
      const a = i*2*Math.PI/count
      dot.x=width/2+Math.cos(a)*(width/2-68)
      dot.y=height/2+Math.sin(a)*(height/2-40)
    })
    return {width,height,dots:each,links}
  }
  const validYears = each.map(d=>d.vertex.year).filter((y):y is number=>Number.isFinite(y))
  const [minYear,maxYear] = [Math.min(...validYears), Math.max(...validYears)]
  const focus = (d:Dot) => {
    const k = groups.get(d.vertex.group) ?? 0
    if (mode === 'timeline' && d.vertex.year && maxYear>minYear) {
      return [(d.vertex.year-minYear)/(maxYear-minYear)*700-350,(k/Math.max(1,groups.size-1)-0.5)*340]
    }
    if (groups.size<2) return [0,0]
    const theta = k*2*Math.PI/groups.size+Math.PI/6
    return [Math.cos(theta)*300, Math.sin(theta)*187]
  }
  // D3 only mutates our layout objects. Analytical weights and coordinates remain unchanged.
  const run = forceSimulation<Dot>(each).stop()
    .force('x',forceX<Dot>(d=>focus(d)[0]).strength(mode==='timeline'?1.4:0.16))
    .force('y',forceY<Dot>(d=>focus(d)[1]).strength(0.23))
    .force('link',forceLink<Dot,Link>(links).distance(d=>d.target.r+d.source.r+32).strength(mode==='timeline'?0.04:0.28))
    .force('repel',forceManyBody<Dot>().strength(count>300?-16:-136))
    .force('collision',forceCollide<Dot>(d=>d.r+(d.rank<10?13:5)))
  run.tick(count>300?32:117)
  const xs = each.map(dot => dot.x), ys = each.map(dot => dot.y)
  const left = Math.min(...xs), right = Math.max(...xs)
  const top = Math.min(...ys), bottom = Math.max(...ys)
  const sx = Math.min(2, (width-152)/Math.max(1,right-left))
  const sy = Math.min(2, (height-94)/Math.max(1,bottom-top))
  for (const dot of each) {
    dot.x = width/2+(dot.x-(left+right)/2)*sx
    dot.y = height/2+(dot.y-(top+bottom)/2)*sy
    dot.r *= Math.min(1, Math.max(0.43,Math.min(sx,sy)*1.1))
  }
  return {width,height,dots:each,links}
}
