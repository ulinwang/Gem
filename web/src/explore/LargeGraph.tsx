import { useEffect, useRef, useState } from 'react'
import Graph from 'graphology'
import Sigma from 'sigma'
import type { Layout } from './Layout'
import { labelOf, type ChartProps } from './common'

type Options = ChartProps & { drawing: Layout; fallback: () => void }

export default function LargeGraph({drawing,panel,select,lang,fallback}: Options) {
  const root = useRef<HTMLDivElement>(null)
  const callbacks = useRef({select,fallback})
  const [started,setStarted] = useState(false)
  useEffect(()=>{callbacks.current={select,fallback}},[select,fallback])
  useEffect(()=>{
    const host = root.current
    if (!host) return
    let view: Sigma | undefined
    try {
      const graph = new Graph({multi:true, type: panel.directed?'directed':'undirected'})
      for (const {vertex:v,x,y,r,fill} of drawing.dots)
        graph.addNode(v.id,{label:labelOf(v,lang),x,y:-y,size:r*0.8,color:fill,datum:v})
      for (const {source,target,relation,size} of drawing.links)
        graph.addEdge(source.vertex.id,target.vertex.id,{size:Math.min(size*0.52,2),color:source.fill+'55',datum:relation})
      view = new Sigma(graph,host,{enableEdgeEvents:true,labelFont:'system-ui',defaultEdgeType:panel.directed?'arrow':'line',
        labelRenderedSizeThreshold:8,labelDensity:0.08})
      view.on('clickNode',({node})=>callbacks.current.select(graph.getNodeAttribute(node,'datum')))
      view.on('clickEdge',({edge})=>callbacks.current.select(graph.getEdgeAttribute(edge,'datum')))
      setStarted(true)
    } catch {
      callbacks.current.fallback()
    }
    return () => {view?.kill()}
  },[drawing,panel.directed,lang])
  return <div className="gx-webgl" aria-busy={!started} ref={root}/>
}
