import { useState } from 'react'
import { ArrowLeft, ArrowRight, Atom, BadgeDollarSign, BookMarked, BrainCircuit, ChartPie, Check, Compass, Fingerprint, LibraryBig, Orbit, Play, RefreshCw, ShieldCheck, UsersRound, type LucideIcon } from 'lucide-react'
import { t, type Props } from './common'
import Overview from './Overview'
import Section from './PanelView'
import './explore.css'

const studies: [string,LucideIcon,string,string,string,string][]=[
  ['funding',BadgeDollarSign,'科研资助','Research funding','联合资助网络、项目、成果与影响','Co-funding, awards, outputs and impact'],
  ['teams',UsersRound,'人才与团队','Research teams','署名机构变化、合作稳定性与分工','Affiliation changes, stability and CRediT roles'],
  ['diversity',Orbit,'跨学科研究','Interdisciplinarity','知识多样性、学科渗透和专业化','Diversity, disciplinary flow and specialization'],
  ['open',LibraryBig,'开放科学','Open science','开放获取、成果版本与知识库','Access routes, versions and repositories'],
  ['publishing',BookMarked,'学术出版','Publishing','出版集中度、费用与索引交集','Concentration, APC estimates and index overlap'],
  ['integrity',ShieldCheck,'科研诚信','Research integrity','撤回记录、引文传播和评审关系','Pulled works, citation activity and reviews'],
  ['ai',BrainCircuit,'AI 与科研','AI in research','论文中的 AI 使用声明与年度变化','AI use disclosures over time'],
  ['sdg',Compass,'可持续发展','Sustainable development','联合国可持续发展目标与研究主题','Research linked to the UN Sustainable Development Goals'],
  ['methods',Fingerprint,'理论与方法','Theory & methods','研究设计、理论和变量关系','Study designs, theories and variables'],
  ['breakthrough',Atom,'科学突破','Scientific breakthroughs','颠覆性、结构变异与知识重组','Disruption, structural variation and recombination'],
]

function Studies(props:Props) {
  const [key,setKey]=useState('')
  const {analysis,lang,onStudy,busy}=props
  const study=studies.find(s=>s[0]===key)
  if (study) {
    const panels=analysis.sections[key]
    return <>
      <div className="gx-back">
        <button className="gx-link" onClick={()=>setKey('')}><ArrowLeft size={16}/>{t(lang,'全部专题','All studies')}</button>
        <span>/</span><strong>{t(lang,study[2],study[3])}</strong>
        <button className="gx-launch" disabled={busy} onClick={()=>onStudy(key)}>
          {panels?<RefreshCw size={14}/>:<Play size={14}/>}
          {busy?t(lang,'任务执行中','Working…'):panels?t(lang,'重新分析','Run again'):t(lang,'运行专题','Run study')}
        </button>
      </div>
      {panels?<Section {...props} panels={panels}/>:<section className="gx-card gx-placeholder">
        {busy?t(lang,'专题正在计算，完成后将显示结果。','Results will appear once the run completes.'):
          t(lang,'使用本项目的样本，按需补充专题数据。','Uses this project’s sample and fetches additional records when needed.')}
      </section>}
    </>
  }
  return <>
    <div className="gx-intro"><h3><ChartPie/>{t(lang,'专题研究','Research studies')}</h3>
      <p>{t(lang,'基于当前样本按需运行。部分专题需要补取 OpenAlex 数据或调用模型。','Run on the current sample. Some studies require additional OpenAlex or model calls.')}</p>
    </div>
    <div className="gx-studies">
      {studies.map(([id,Icon,zh,en,desc,tr])=>
        <button key={id} className="gx-card gx-study" onClick={()=>setKey(id)}>
          <span><Icon size={23}/>{analysis.sections[id]&&<small><Check size={13}/>{t(lang,'已有结果','Ready')}</small>}</span>
          <strong>{t(lang,zh,en)}<ArrowRight size={16}/></strong>
          <p>{t(lang,desc,tr)}</p>
        </button>)}
    </div>
  </>
}

export default function Explore(props: Props) {
  const {page,analysis,onPage}=props
  const [next,setNext]=useState<{page:string,id?:string}>()
  return <div className="gx-explore">
    {page==='overview'? <Overview {...props} showPanel={(target,id)=>{setNext({page:target,id});onPage(target)}}/> :
      page==='studies'? <Studies {...props}/> :
        <Section key={page} {...props} panels={analysis.sections[page]??[]} preferred={next?.page===page?next.id:undefined}/>}
  </div>
}
