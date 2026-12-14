import { useEffect, useRef, useState } from 'react'
import { init, use, type EChartsCoreOption } from 'echarts/core'
import { SVGRenderer } from 'echarts/renderers'
import { BarChart, LineChart, PieChart, ScatterChart, HeatmapChart, SankeyChart, TreeChart } from 'echarts/charts'
import { DataZoomComponent, GridComponent, LegendComponent, TooltipComponent, VisualMapComponent, MarkLineComponent } from 'echarts/components'
import {
  color, colorBy, font, format, hairline, ink, labelOf, muted, palette, t, truncate,
  type ChartProps, type Datum, type Row, type Vertex,
} from './common'
import Table from './Table'

use([SVGRenderer, BarChart, LineChart, PieChart, ScatterChart, HeatmapChart, SankeyChart,
  TreeChart, TooltipComponent, GridComponent, LegendComponent, DataZoomComponent,
  VisualMapComponent, MarkLineComponent])

const axis = {
  axisLabel: {color:muted, fontSize:11, hideOverlap:true},
  axisLine: {lineStyle:{color:hairline}}, axisTick:{show:false},
  splitLine:{lineStyle:{color:hairline, type:'dashed'}},
}
const handle = {
  show:true, type:'slider', brushSelect:false, showDetail:false, height:12, bottom:8,
  fillerColor:'#196f5c25', dataBackground:{lineStyle:{color:'#a4c8bd'}},
  handleStyle:{color:palette[0],borderWidth:0}, moveHandleSize:0,
}
const datumValue = (r: Datum) => Number.isFinite(r.value) ? r.value : null

function chartOptions({panel,lang,preview,selected}: ChartProps, width: number): EChartsCoreOption {
  const rows = panel.rows ?? [], kind = panel.kind
  const compact = width < 510
  const short = (d: Datum,n = 20) => truncate(labelOf(d,lang),n)
  const active = (row: Datum) => selected && row === selected
  const base = {
    animationDuration:290, animationDurationUpdate:150, color:palette,
    textStyle:{fontFamily:font, color:ink},
    grid:{left:14, right:24, bottom:16, top:32, outerBoundsMode:'same'},
    tooltip:{
      trigger:'item', renderMode:'richText',confine:true, showDelay:15,
      textStyle:{fontFamily:font, fontSize:12, color:ink},borderColor:'#dfe7e3',
      formatter:(p: {data?: {datum?: Datum, caption?: string}}) => {
        const d = p.data?.datum
        if (!d) return ''
        const label = p.data?.caption || labelOf(d,lang)
        return [truncate(label,compact ? 29 : 52), 'group' in d && d.group, format(d.value)].filter(Boolean).join('\n')
      },
    },
  }
  if (kind === 'line' || kind === 'area') {
    const labels = [...new Set(rows.map(r => labelOf(r,lang)))]
    const groups = [...new Set(rows.map(r => String(r.group ?? '')))]
    const series = groups.map((group,i) => {
      const map = new Map(rows.filter(r => String(r.group ?? '') === group).map(r => [labelOf(r,lang),r]))
      return {
        name: group, type:'line', smooth:0.2, symbol:'circle',
        symbolSize:6, showSymbol:labels.length <= 50,
        lineStyle:{width:2.4}, itemStyle:{color:color(i),borderColor:'#fff',borderWidth:1.25},
        areaStyle:groups.length > 1 ? undefined : {color:{type:'linear',x:0,y:0,x2:0,y2:1,colorStops:[
          {offset:0,color:color(i)+'48'},{offset:1,color:color(i)+'03'},
        ]}},
        data:labels.map(label => {
          const row = map.get(label)
          return row ? {name:label,value:datumValue(row),datum:row,symbolSize:active(row) ? 12 : undefined} : null
        }),
      }
    })
    const zoom = !preview && labels.length > 20
    return {
      ...base, grid:{...base.grid,bottom:zoom?38:14,top:groups.length>1?48:18},
      legend:{type:'scroll',top:0,show:groups.length>1,textStyle:{color:muted}},
      dataZoom:zoom ? [{...handle, xAxisIndex:0},{type:'inside',xAxisIndex:0}] : [],
      xAxis:{...axis,type:'category',data:labels,boundaryGap:false,splitLine:{show:false}},
      yAxis:{...axis,type:'value'},series,
    }
  }
  if (kind === 'pie' || kind === 'donut') {
    return {...base,
      legend:{type:'scroll',bottom:4,formatter:(name:string)=>truncate(name,18),icon:'circle'},
      series:[{type:'pie',avoidLabelOverlap:true,radius:['43%','70%'],center:['50%','45%'],
        label:{show:!compact,formatter:'{b}  {d}%',width:130,overflow:'truncate'},
        itemStyle:{borderWidth:2,borderColor:'#fff'},padAngle:1,
        data:rows.map(r=>({value:datumValue(r),datum:r,name:labelOf(r,lang)}))}]}
  }
  if (kind === 'scatter' || kind === 'strategy') {
    const groups = [...new Set(rows.map(r => String(r.group ?? '')))]
    const max = rows.reduce((m,r)=>Math.max(m,Math.abs(r.value)),1)
    const zoom = rows.length>30 && !preview
    const groupColor = (g:string,i:number) => /^(Unassigned|未归类)$/.test(g)?'#acb5b2':color(i)
    const strategic = /strateg|centrality|density/.test(panel.id) || kind === 'strategy'
    return {...base,
      legend:{type:'scroll',show:groups.length>1,formatter:(s:string) => truncate(s,19),icon:'circle'},
      dataZoom: zoom ? [{...handle, xAxisIndex:0},{type:'inside', xAxisIndex:0},{type:'inside', yAxisIndex:0}] : [],
      xAxis:{...axis,type:'value',scale:true,name:strategic?t(lang,'中心性','Centrality'):'',nameLocation:'middle',nameGap:27},
      yAxis:{...axis,type:'value',scale:true,name:strategic?t(lang,'密度','Density'):''},
      grid:{...base.grid,top:50,bottom:zoom||strategic?39:16},
      series:groups.map((group,i)=>({
        type:'scatter', name:group, itemStyle:{color:groupColor(group,i)},
        markLine:!i && strategic ? {silent:true,symbol:'none',label:{show:false},lineStyle:{type:'dashed',color:muted},
          data:[{type:'median',valueIndex:0},{type:'median',valueIndex:1}]} : undefined,
        label:{show:!preview && rows.length<=25,position:'top',formatter:'{b}',fontSize:11,color:ink},
        labelLayout:{hideOverlap:true},
        data:rows.filter(r => String(r.group??'') === group && Number.isFinite(r.x) && Number.isFinite(r.y))
          .map(r=>({name:short(r,17),value:[r.x,r.y],datum:r,
            itemStyle:{color:groupColor(group,i),opacity:active(r)?1:rows.length>1000?0.53:0.74,borderColor:active(r)?ink:'#fff',borderWidth:active(r)?2:0.6},
            symbolSize:Math.min(rows.length>2000?5:rows.length>300?9:rows.length>40?13:32, 4+Math.sqrt(Math.abs(r.value)/max)*28)})),
      })),
    }
  }
  if (kind === 'heatmap' || kind === 'matrix') {
    const x = [...new Set(rows.map(r => labelOf(r,lang)))]
    const y = [...new Set(rows.map(r => String(r.group ?? '')))]
    const min = rows.reduce((m,r)=>Math.min(m,r.value),0)
    const max = rows.reduce((m,r)=>Math.max(m,r.value),0)
    return {...base,
      grid:{...base.grid,top:44,right:20,bottom:32},
      visualMap:{min,max:max===min?1:max,orient:'horizontal',top:0,right:14,dimension:2,
        inRange:{color:min<0 ? ['#ca7955','#f1f4e9','#116654'] : ['#f2f7f3','#abd7c1','#55a992','#095847']}},
      dataZoom:[...(x.length>15 ? [{...handle,xAxisIndex:0,endValue:14}] : []),
        ...(y.length>15 ? [{...handle,orient:'vertical',width:10,height:'70%',right:2,yAxisIndex:0,endValue:14}] : [])],
      xAxis:{...axis,type:'category',data:x,axisLabel:{...axis.axisLabel,rotate:40,formatter:(s:string)=>truncate(s,16)}},
      yAxis:{...axis,type:'category',data:y,axisLabel:{...axis.axisLabel,formatter:(s:string)=>truncate(s,compact?10:18)}},
      series:[{type:'heatmap',
        label:{show:!compact&&x.length<13&&y.length<16,formatter:(p:{data:{datum:Row}})=>format(p.data.datum.value)},
        itemStyle:{borderColor:'#fff',borderWidth:2},emphasis:{itemStyle:{borderColor:ink}},
        data:rows.map(r=>({datum:r,value:[x.indexOf(labelOf(r,lang)),y.indexOf(String(r.group??'')),datumValue(r)]}))}],
    }
  }
  if (kind === 'sankey') {
    const nodes = panel.nodes??[], edges = panel.edges??[]
    const byId = new Map(nodes.map(v=>[v.id,v]))
    const grouped = colorBy(nodes)
    const years = [...new Set(nodes.map(n=>n.year).filter((d):d is number=>typeof d==='number'))].sort()
    // Keep text in the column gutter; the complete name is always available on selection.
    const right = compact ? 45 : 96
    const bar = compact ? 8 : 12
    const spacing = (width-right-bar-8)/Math.max(1,years.length-1)
    const available = Math.floor(Math.min(right,spacing-bar)-6)
    const label = (v:Vertex) => {
      if (!years.length) return short(v,compact?6:14)
      if (available >= 78) return short(v,Math.floor(available/6.2))
      if (available >= 35 && /^\d{4}\.\d+$/.test(v.id)) return v.id
      if (available >= 24) return String(v.year??'')
      return ''
    }
    return {...base,series:[{type:'sankey',layoutIterations:32,draggable:true,top:22,
      right,left:8,bottom:18,nodeWidth:bar,nodeGap:nodes.length>80 ? 3:8,
      label:{fontSize:compact?10:11,distance:3,color:ink,formatter:(d:{data:{datum:Vertex}})=>label(d.data.datum)},
      labelLayout:{hideOverlap:true},lineStyle:{color:'gradient',curveness:0.55,opacity:0.34},
      emphasis:{focus:'adjacency'},
      data:nodes.map((v,i)=>({name:v.id,datum:v,depth:v.year!=null && years.length>1?years.indexOf(v.year):undefined,
        itemStyle:{color:v.group!=null?grouped(v):color(i),borderWidth:active(v)?2:0,borderColor:ink}})),
      links:edges.filter(e=>byId.has(e.source)&&byId.has(e.target)).map(e=>({...e,datum:e,
        caption:short(byId.get(e.source)!,16)+' → '+short(byId.get(e.target)!,16)})),
    }]}
  }
  if (kind === 'tree') {
    const nodes = panel.nodes ?? [], edges = panel.edges ?? []
    const map = new Map(nodes.map(v => [v.id,v]))
    const linked = new Set(edges.map(e=>e.target))
    const branch = (v: Vertex,path: string[]):Record<string,unknown> => ({
      name:short(v,compact ? 13:21),datum:v,
      children:edges.filter(e=>e.source===v.id && !path.includes(e.target) && map.has(e.target))
        .map(e=>branch(map.get(e.target)!,[...path,v.id])),
    })
    const roots = nodes.filter(v=>!linked.has(v.id)).map(v=>branch(v,[]))
    return {...base,series:[{type:'tree',roam:true,top:'8%',bottom:'8%',left:compact?'14%':'16%',right:'23%',
      data:roots.length>1?[{name:t(lang,'主题','Topics'),children:roots}]:roots,
      initialTreeDepth:2,symbol:'circle',symbolSize:10,itemStyle:{color:palette[0]},
      lineStyle:{color:'#9cc3b2',width:1.3},label:{position:'left',fontSize:11},
      leaves:{label:{position:'right'}},emphasis:{focus:'descendant'},
    }]}
  }
  const groupColor = colorBy(rows)
  const count = preview?5:13
  const scroll = rows.length>count
  return {
    ...base,
    grid:{...base.grid,top:12,right:scroll?72:55},
    xAxis:{...axis,type:'value',axisLabel:{...axis.axisLabel,show:!preview}},
    yAxis:{...axis,type:'category',inverse:true,splitLine:{show:false},
      data:rows.map(r=>labelOf(r,lang)),axisLabel:{...axis.axisLabel,color:ink,
        formatter:(name:string)=>truncate(name,compact?15:31)}},
    dataZoom:scroll ? [{...handle,orient:'vertical',yAxisIndex:0,width:10,height:'87%',right:2,
      startValue:0,endValue:count-1,realtime:true,zoomLock:true},
      {type:'inside',yAxisIndex:0,zoomLock:true,moveOnMouseWheel:true,zoomOnMouseWheel:false}] : [],
    series:[{type:'bar',barMaxWidth:24,
      label:{show:true,position:'right',color:ink,formatter:(p:{value:number})=>format(p.value)},
      data:rows.map(r=>({datum:r,name:labelOf(r,lang),value:datumValue(r),itemStyle:{
        color:active(r)?palette[1]:groupColor(r),borderRadius:[0,4,4,0],
      }})),
    }],
  }
}

export default function Plot(props: ChartProps) {
  const container = useRef<HTMLDivElement>(null)
  const select = useRef(props.select)
  const [failed,setFailed] = useState(false)
  useEffect(() => {select.current=props.select},[props.select])
  useEffect(()=>{
    const node = container.current
    if (!node || failed) return
    const chart = init(node,undefined,{renderer:'svg'})
    let compact = node.clientWidth < 510
    const draw = () => {
      try { chart.setOption(chartOptions(props,node.clientWidth),{notMerge:true}) }
      catch { setFailed(true) }
    }
    chart.on('click', event => {
      const datum = (event.data as {datum?:Datum})?.datum
      if (datum) select.current(datum)
    })
    const observer = new ResizeObserver(() => {
      if (!node.clientWidth || chart.isDisposed()) return
      chart.resize()
      if (compact !== (node.clientWidth<510)) {compact=!compact;draw()}
    })
    draw()
    observer.observe(node)
    return () => { observer.disconnect(); chart.dispose() }
  },[props.lang,props.panel,props.preview,failed])
  if (failed) return <Table {...props}/>
  return <div className="gx-echarts" ref={container} role="figure" aria-label={t(props.lang,props.panel.title,props.panel.title_en)}/>
}
