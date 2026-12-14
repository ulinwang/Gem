import type { Panel } from '../types'
import { asRows, type Language, titleOf } from './common'

function save(file: Blob, name: string) {
  const url = URL.createObjectURL(file)
  const a = document.createElement('a')
  a.download = name.replace(/[\\/:*?"<>|]/g, '_')
  a.href = url
  a.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 30_000)
}

export function downloadData(panel: Panel, lang: Language, format: 'json' | 'csv', nodesOnly = false) {
  const title = titleOf(panel, lang)
  if (format === 'json') {
    save(new Blob([JSON.stringify(panel,null,2)],{type:'application/json'}),title+'.json')
    return
  }
  const rows = nodesOnly && panel.nodes ? panel.nodes : asRows(panel, lang)
  const keys = [...new Set(rows.flatMap(r => Object.keys(r)))]
  const escape = (value: unknown) => {
    let s = typeof value === 'object' && value != null ? JSON.stringify(value) : String(value ?? '')
    if (typeof value === 'string' && /^\s*[=+@-]/.test(s)) s = "'" + s
    return '"' + s.replaceAll('"','""') + '"'
  }
  const lines = [keys.map(escape).join(','),...rows.map(r => keys.map(k => escape(r[k])).join(','))]
  save(new Blob(['\uFEFF', lines.join('\r\n')], {type:'text/csv;charset=utf-8'}),title+'.csv')
}

export const printable = new WeakMap<HTMLElement, () => Promise<string>>()

export async function downloadChart(root: HTMLElement, title: string, format: 'png'|'svg') {
  const host = root.querySelector<HTMLElement>('.gx-network')
  const custom = host && printable.get(host)
  const svg = custom ? new DOMParser().parseFromString(await custom(),'image/svg+xml').querySelector('svg') : root.querySelector<SVGSVGElement>('svg[data-chart]') ??
    root.querySelector<SVGSVGElement>('.gx-echarts svg')
  if (!svg) throw new Error('Chart unavailable')
  const copy = svg.cloneNode(true) as SVGSVGElement
  const bounds = svg.getBoundingClientRect()
  const width = Math.max(1,Math.round(bounds.width || svg.width.baseVal.value || svg.viewBox.baseVal.width))
  const height = Math.max(1,Math.round(bounds.height || svg.height.baseVal.value || svg.viewBox.baseVal.height))
  copy.setAttribute('width', String(width))
  copy.setAttribute('height',String(height))
  copy.setAttribute('xmlns','http://www.w3.org/2000/svg')
  copy.style.cssText = 'background:#fff;font-family:Inter,PingFang SC,Arial,sans-serif'
  const payload = new Blob([new XMLSerializer().serializeToString(copy)], {type:'image/svg+xml;charset=utf-8'})
  if (format === 'svg') return save(payload,title+'.svg')
  const uri = URL.createObjectURL(payload)
  try {
    const img = new Image()
    img.src = uri
    await img.decode()
    const canvas = document.createElement('canvas')
    const factor = Math.min(3, 7000/Math.max(width,height))
    canvas.width = Math.round(width*factor)
    canvas.height = Math.round(height*factor)
    const ctx = canvas.getContext('2d')!
    ctx.fillStyle = '#fff'
    ctx.fillRect(0,0,canvas.width,canvas.height)
    ctx.drawImage(img,0,0,canvas.width,canvas.height)
    canvas.toBlob(file => { if (file) save(file,title+'.png') })
  } finally {
    URL.revokeObjectURL(uri)
  }
}
