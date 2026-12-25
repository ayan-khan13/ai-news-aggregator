import React, {useState} from 'react'
import {ArrowUpRight, CalendarBlank, X} from '@phosphor-icons/react'
import './dashboard.css'

const colors = {
  Research:'#a4baff', Models:'#72d5bf', Industry:'#eabc82',
  Tools:'#caa9ef', Agents:'#ff998d', Safety:'#b5ce83'
}

function sum(rows){
  return rows.reduce((total,row)=>total+row.n,0)
}

export default function Dashboard({data, browse}){
  const [selected,setSelected]=useState('')
  if(!data) return <p role="alert">Couldn’t load collection data. Use Refresh to try again.</p>
  const rows=data.metrics
  const total=sum(rows)
  if(!total) return <section className="report-empty">
    <h2>No articles collected this week</h2>
    <p>Refresh the feeds to check for updates or browse earlier stories.</p>
    <button onClick={()=>browse('','')}>Browse the archive <ArrowUpRight/></button>
  </section>

  const topics=Object.keys(colors).map(name=>({
    name, count:sum(rows.filter(row=>row.topic===name))
  })).sort((a,b)=>b.count-a.count)
  const sources=[...new Set([...data.sources,...rows.map(row=>row.source)])].map(name=>{
    const entries=rows.filter(row=>row.source===name)
    const counts=Object.fromEntries(entries.map(row=>[row.topic,row.n]))
    return {name,counts,count:selected?counts[selected]||0:sum(entries)}
  }).sort((a,b)=>b.count-a.count || a.name.localeCompare(b.name))
  const count=sources.reduce((total,source)=>total+source.count,0)
  const active=sources.filter(source=>source.count).length
  const peak=Math.max(...rows.map(row=>row.n))
  const unit=Math.ceil(total/300)

  return <div className="report">
    <section className="overview" aria-label="Weekly collection">
      <div>
        <div className="period caption-2"><CalendarBlank size={18}/>Collected in the last 7 days</div>
        <div className="headline" aria-live="polite">
          <span className="heading-1">{count.toLocaleString()}</span>
          <span className="title-2">{selected} {count===1?'article':'articles'} from {active} {active===1?'source':'sources'}</span>
        </div>
        <div className="tiles" aria-hidden="true">
          {topics.map(({name,count})=>Array.from({length:Math.ceil(count/unit)},(_,i)=>
            <i key={name+i} style={{backgroundColor:colors[name],opacity:!selected||selected===name?1:.13}}/>
          ))}
        </div>
        <p className="caption-2">{unit===1?'Each square represents one article.':'Each square represents up to '+unit+' articles.'}</p>
      </div>
      <div>
        <div className="legend-title"><h2 className="heading-5">Topics</h2>
          {selected?<button onClick={()=>setSelected('')}>Clear <X/></button>:<span className="caption-2">Share of articles</span>}
        </div>
        {topics.map(({name,count})=>
          <button className="topic-line" key={name} disabled={!count} aria-pressed={selected===name}
            onClick={()=>setSelected(selected===name?'':name)}>
            <i style={{backgroundColor:colors[name]}}/>{name}
            <span>{count}</span><span className="caption-2">{(count/total*100).toFixed(1)}%</span>
          </button>
        )}
      </div>
    </section>
    <section className="publishers">
      <h2 className="heading-4">{selected?selected+' by source':'Coverage by source'}</h2>
      <p className="caption-2">Darker cells indicate fewer articles. Select a publisher to browse its feed.</p>
      <table>
        <thead><tr><th>Publisher</th>{topics.map(({name})=>
          <th key={name} className="category"><span style={{color:colors[name]}}>{name}</span></th>)}<th>{selected||'Total'}</th></tr></thead>
        <tbody>{sources.map(source=><tr key={source.name}>
          <th scope="row"><button onClick={()=>browse(source.name,selected)}>{source.name}<ArrowUpRight size={16}/></button></th>
          {topics.map(({name})=>{
            const value=source.counts[name]||0
            return <td className="category" key={name}>
              <span style={{backgroundColor:colors[name],opacity:!value?0:(selected&&selected!==name ? .06:.08+.78*value/peak)}}/>
              <b className={!value?'zero':value/peak>.6&&(!selected||selected===name)?'dark':''}>{value}</b>
            </td>
          })}
          <td>{source.count}</td>
        </tr>)}</tbody>
      </table>
    </section>
  </div>
}

