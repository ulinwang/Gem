import { area, curveMonotoneX, scaleLinear } from 'd3'
import { color, font, format, ink, labelOf, muted, t, truncate, type ChartProps, type Row } from './common'

function start(r: Row) {return Number(r.start ?? r.year ?? r.x ?? r.label)}
function end(r: Row) {return Number(r.end ?? start(r))}

export default function Temporal({panel,lang,select,selected}: ChartProps) {
  const rows = (panel.rows??[]).filter(r=>Number.isFinite(start(r)) && Number.isFinite(end(r)))
  const burst = panel.kind==='burst' || panel.id.includes('burst')
  const ridge = panel.kind==='ridge'
  const zones = panel.kind==='timezone'
  const labels = [...new Set(rows.map(r=>labelOf(r,lang)))]
  const grouped = new Map(labels.map(key=>[key,[] as Row[]]))
  rows.forEach(row=>grouped.get(labelOf(row,lang))?.push(row))
  const first = rows.reduce((v,r)=>Math.min(v,start(r)), Infinity)
  const last = rows.reduce((v,r)=>Math.max(v,end(r)), -Infinity)
  const max = rows.reduce((m,r)=>Math.max(m,r.value),1)
  const x = scaleLinear().domain([first-0.5,last+0.5]).range([242,927])
  const slot = Math.max(32,Math.min(ridge?95:58,480/labels.length))
  const height = Math.max(220,labels.length*slot+87)
  const ticks = x.ticks(12).filter(tick=>Number.isInteger(tick))
  const shape = area<Row>().x(r=>x(start(r))).y0(0).y1(r=>-r.value/max*(slot-2)).curve(curveMonotoneX)
  if (!rows.length) return <div className="gx-placeholder">{t(lang,'无可定位的时间记录','No dated records')}</div>
  return <div className="gx-temporal">
    <svg data-chart="1" viewBox={`0 0 960 ${height}`} fontFamily={font}>
      {ticks.map(tick=><g key={tick} transform={`translate(${x(tick)},0)`}>
        <line y1={39} y2={height-26} stroke="#dee9e4" strokeDasharray="4 3"/>
        <text y={25} fontSize={14} textAnchor="middle" fill={muted}>{tick}</text>
      </g>)}
      {labels.map((label,i)=>{
        const entries = grouped.get(label)!.sort((a,b)=>start(a)-start(b))
        const y = 54+i*slot+(ridge?slot*0.77:slot/2)
        return <g key={label} transform={`translate(0,${y})`}>
          <text x={8} y={4} fontSize={14} fill={ink}>{truncate(label,25)}<title>{label}</title></text>
          <line x1={242} x2={927} stroke={burst?'#cbdce6':'#e5ece9'} strokeWidth={burst?6:1.5}/>
          {ridge&&<path d={shape(entries)??''} fill={color(i)} fillOpacity={.34} stroke={color(i)} strokeWidth={1.7}/>}
          {entries.map((r,j)=>{
            const from=start(r),to=end(r),a=x(from-0.35),b=x(to+0.35)
            return <g key={j} style={{cursor:'pointer'}} onClick={()=>select(r)}>
              <title>{label} · {from}{from!==to?'–'+to:''} · {format(r.value)}</title>
              {ridge||zones?<circle cx={x(from)} cy={ridge?-r.value/max*(slot-2):0}
                r={ridge?4:4+Math.sqrt(r.value/max)*9} fill={color(i)} stroke={selected===r?ink:'#fff'}/>:
                <rect x={a} y={-6} rx={3} width={Math.max(3,b-a)} height={12} fill={burst?'#d87252':color(i)}
                  stroke={selected===r?ink:'none'}/>}
            </g>
          })}
        </g>
      })}
    </svg>
  </div>
}
