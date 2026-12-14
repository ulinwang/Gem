import { Component, lazy, Suspense, type ReactNode } from 'react'
import { t, type ChartProps } from './common'
import Table from './Table'
import Network from './Network'

const Plot = lazy(()=>import('./Plot'))
const Relations = lazy(()=>import('./Relations'))
const Spatial = lazy(()=>import('./Spatial'))
const Temporal = lazy(()=>import('./Temporal'))

class PlotBoundary extends Component<{children:ReactNode;fallback:ReactNode},{failed:boolean}> {
  state={failed:false}
  static getDerivedStateFromError(){return {failed:true}}
  render(){return this.state.failed?this.props.fallback:this.props.children}
}

function Coverage({panel,select,lang,selected}: ChartProps) {
  const rows=panel.rows??[]
  return <svg data-chart="1" viewBox={`0 0 900 ${rows.length*36+18}`}>
    {rows.map((r,i)=>{
      const pct=Math.max(0,Math.min(100,parseFloat(r.coverage)||0))
      const color=pct>=80?'#17745f':pct>=50?'#5b8dad':'#cc7854'
      return <g key={i} transform={`translate(0,${32+36*i})`} style={{cursor:'pointer'}} onClick={()=>select(r)}>
        <rect x={2} y={-22} rx={7} width={894} height={33} fill={selected===r?'#eaf5ee':'transparent'}/>
        <text x={12} fontSize={15} fill="#223632">{lang==='en'&&r.label_en||r.label}</text>
        <rect x={186} y={-13} width={530} height={11} rx={4} fill="#edf1ef"/>
        <rect x={186} y={-13} width={pct*5.3} height={11} rx={4} fill={color}/>
        <text x={784} fontSize={15} textAnchor="end" fill="#627773">{r.value}</text>
        <text x={880} fontSize={15} textAnchor="end" fontWeight="600" fill={color}>{r.coverage}</text>
      </g>
    })}
  </svg>
}

function Renderer(props:ChartProps){
  const {panel}=props
  if(panel.id==='availability') return <Coverage {...props}/>
  if(panel.kind==='table') return <Table {...props}/>
  if(panel.kind==='map') return <Spatial {...props}/>
  if(['timeline','ridge','timezone','burst'].includes(panel.kind)) return <Temporal {...props}/>
  if(['dual','chord'].includes(panel.kind) && panel.edges?.length) return <Relations {...props}/>
  if(panel.nodes?.length && !['sankey','tree'].includes(panel.kind)) return <Network {...props}/>
  if(panel.kind==='sankey' && !panel.edges?.length) return <Table {...props}/>
  return <Plot {...props}/>
}

export default function Chart(props:ChartProps) {
  const {panel,lang}=props
  if (!panel.nodes?.length && !panel.rows?.length)
    return <div className="gx-placeholder">{t(lang,'当前范围没有可计算的数据','No data available in this selection')}</div>
  return <PlotBoundary key={panel.id+panel.kind} fallback={<Table {...props}/>}>
    <Suspense fallback={<div className="gx-placeholder">{t(lang,'正在绘图…','Drawing…')}</div>}>
      <Renderer {...props}/>
    </Suspense>
  </PlotBoundary>
}
