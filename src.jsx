import Dashboard from './Dashboard'
import orbitingNews from './orbiting-news.png'
import React,{useEffect,useState,useRef} from 'react'
import {createRoot} from 'react-dom/client'
import {Broadcast as Layers,Newspaper,Sun as Sunrise,Bookmark,ChartBar as ChartNoAxesColumn,MagnifyingGlass as Search,ArrowsClockwise as RefreshCw,ArrowUpRight,TextAlignLeft as Sparkles,CalendarBlank as CalendarDays,Faders as SlidersHorizontal,CaretRight as ChevronRight,Cube as Boxes, Flask as FlaskConical, Robot as Bot, Wrench,ShieldCheck,Globe} from '@phosphor-icons/react'
import '@fontsource-variable/geist'
import './style.css'

const api=import.meta.env.VITE_API_URL || 'http://localhost:8000'
const views={latest:['Latest news',Newspaper],brief:['Daily briefing',Sunrise],saved:['Bookmarks',Bookmark],stats:['Dashboard',ChartNoAxesColumn]}
const topics={Models:Boxes,Research:FlaskConical,Agents:Bot,Tools:Wrench,Safety:ShieldCheck,Industry:Globe}
const date=x=>x?new Date(x).toLocaleDateString(undefined,{month:'short',day:'numeric',year:'numeric'}):'Date unavailable'
async function call(path,options){
  const response=await fetch(api+path,options)
  if(!response.ok) throw Error('Service temporarily unavailable.')
  return response.json()
}

function Tagline(){
  const ref=useRef(null)
  useEffect(()=>{
    const element=ref.current
    const observer=new IntersectionObserver(([entry])=>{
      if(entry.isIntersecting){
        element.classList.add('visible')
        observer.disconnect()
      }
    })
    observer.observe(element)
    return ()=>observer.disconnect()
  },[])
  return <footer ref={ref} className="heading-4">{['Follow the research.','Read the original announcements.'].map(line=>
    <div key={line}>{line.split(' ').map((word,i)=><span key={word} style={{transitionDelay:(i+(line.startsWith('Read')?3:0))*80+'ms'}}>{word} </span>)}</div>)}</footer>
}

function Story({item,featured,saved,toggle,brief}){
  const [summary,setSummary]=useState(item)
  const [open,setOpen]=useState(brief && Boolean(item.content))
  const [message,setMessage]=useState('')
  const [busy,setBusy]=useState(false)
  const controller=useRef(null)
  useEffect(()=>()=>controller.current?.abort(),[])
  async function show(expand=false){
    if(summary.content&&!expand){setOpen(!open);return}
    setBusy(true)
    controller.current=new AbortController()
    try{
      for(let i=0;i<10;i++){
        const result=await call('/summary/'+item.id,{method:'POST',signal:controller.current.signal})
        setMessage(result.message||'')
        if(result.content){setSummary(result);setOpen(true)}
        if(!result.queued)return
        await new Promise(resolve=>setTimeout(resolve,4000))
      }
      setMessage('Still busy. Please try later.')
    }catch(e){if(e.name!=='AbortError')setMessage(e.message)}
    finally{setBusy(false)}
  }
  return <article className={featured?'hero':'story'}>
    {featured&&<img className="lead-art" src={orbitingNews} alt="" width="1536" height="1024"/>}
    <div className="copy">
      {featured&&<div className="eyebrow">Lead story</div>}
      <div className="meta"><strong>{item.source}</strong><span>•</span>{date(item.published)}<span className="tag">{summary.content?.topic||item.topic}</span></div>
      <h2><a href={item.url} target="_blank" rel="noreferrer">{item.title}</a></h2>
      {item.description&&<p className="description">{item.description}</p>}
      <div className="actions">
        <button className="summarize" disabled={busy} onClick={()=>show()}><Sparkles size={16}/>{busy?'Summarizing…':open?'Hide summary':summary.content?'View summary':'Summarize'}</button>
        <a href={item.url} target="_blank" rel="noreferrer">Original <ArrowUpRight size={16}/></a>
        <button className="bookmark" aria-label="Bookmark" aria-pressed={saved} onClick={toggle}><Bookmark size={19} weight={saved?'fill':'regular'}/></button>
      </div>
      <div role="status">{message}</div>
      {open&&<section className="summary"><b>AI-generated · {summary.basis}</b><p className="whitespace-pre-line">{summary.content.summary}</p><b>Why it matters</b><p>{summary.content.why}</p>
        {summary.content.version!==2&&<button className="summarize" disabled={busy} onClick={()=>show(true)}>
          {busy?'Writing explanation?':'Explain in depth'}
        </button>}
      </section>}
      {item.related?.length>0&&<details><summary>Related official announcements ({item.related.length})</summary>{item.related.map(r=><a key={r.url} href={r.url}>{r.source} · {r.title}</a>)}</details>}
    </div>
  </article>
}

function App(){
  const [menu,setMenu]=useState(false)
  const [view,setView]=useState('latest')
  const [topic,setTopic]=useState('')
  const [source,setSource]=useState('')
  const [q,setQ]=useState('')
  const [since,setSince]=useState('')
  const [ids,setIds]=useState(()=>JSON.parse(localStorage.getItem('bookmarks')||'[]'))
  const [data,setData]=useState(null)
  const [offset,setOffset]=useState(0)
  const [loading,setLoading]=useState(true)
  const [notice,setNotice]=useState('')
  const [refreshing,setRefreshing]=useState(false)
  const [version,setVersion]=useState(0)
  const query=new URLSearchParams({view,topic,source,q,since,offset,ids:view==='saved'?ids.join(','):''})
  if(!since)query.delete('since')
  useEffect(()=>{
    const controller=new AbortController()
    setLoading(true)
    const timer=setTimeout(()=>call('/news?'+query,{signal:controller.signal}).then(result=>{
      setData(old=>offset?{...result,items:[...old.items,...result.items]}:result)
      setLoading(false)
    }).catch(e=>{if(e.name!=='AbortError'){setNotice(e.message);setLoading(false)}}),q?300:0)
    return ()=>{clearTimeout(timer);controller.abort()}
  },[query.toString(),version])
  function navigate(page,category=''){
    setMenu(false);window.scrollTo(0,0)
    setView(page);setTopic(category);setSource('');setQ('');setSince('');setOffset(0)
  }
  function toggle(id){
    const next=ids.includes(id)?ids.filter(n=>n!==id):[id,...ids]
    localStorage.setItem('bookmarks',JSON.stringify(next))
    setIds(next)
  }
  async function refresh(){
    setRefreshing(true)
    setNotice('Checking feeds in the background. You can keep reading.')
    try{
      let result=await call('/refresh',{method:'POST',signal:AbortSignal.timeout(15000)})
      const deadline=Date.now()+90000
      while(result.running && Date.now()<deadline){
        await new Promise(resolve=>setTimeout(resolve,2000))
        result=await call('/refresh/status',{signal:AbortSignal.timeout(15000),cache:'no-store'})
      }
      if(result.running){
        setNotice('Feeds are still updating. Check back in a few minutes.')
        return
      }
      setNotice(result.message)
      setOffset(0)
      setVersion(v=>v+1)
    }catch(e){
      setNotice('Could not confirm the update. Saved articles are still available.')
    }
    finally{setRefreshing(false)}
  }
  const featured=view==='latest'&&!q&&!topic&&!source&&!since
  const status=data?.status
  return <div className="layout">
    <a className="skip" href="#content">Skip to content</a>
    <aside className={menu?'expanded':''} onKeyDown={e=>{if(e.key==='Escape')setMenu(false)}}>
      <button className="menu" aria-label="Menu" aria-expanded={menu} onClick={()=>setMenu(!menu)}><span/><span/></button>
      <div className="brand"><Layers size={30}/>AI Updates</div>
      <nav aria-label="Pages">{Object.entries(views).map(([key,[label,Icon]])=>
        <button key={key} aria-current={view===key&&!topic?'page':undefined} onClick={()=>navigate(key)}><Icon size={19}/>{label}{key==='saved'&&ids.length>0&&<small>{ids.length}</small>}</button>)}</nav>
    </aside>
    <main id="content" tabIndex={-1}>
      <header><div><h1>{topic||views[view][0]}</h1><div className="updated">{data?.sources.length} official sources ? Updated {status?.success?new Date(status.success).toLocaleString():'pending'}</div></div>
        <button className="refresh" disabled={refreshing} onClick={refresh}><RefreshCw size={17}/>{refreshing?'Refreshing…':'Refresh'}</button></header>
      <div role="status">{notice||status?.message?.startsWith('Unavailable')&&status.message}</div>
      {view==='latest'&&<>       
      <nav aria-label="Topics"><button aria-pressed={!topic} onClick={()=>navigate("latest")}>All topics</button>{Object.entries(topics).map(([label,Icon])=>
        <button key={label} aria-pressed={topic===label} onClick={()=>navigate('latest',label)}><Icon size={18}/>{label}</button>)}</nav>
 </>}
      {view!=='stats'&&<div className="filters">
        <label><Search size={18}/><input type="search" placeholder="Search stories…" aria-label="Search stories" value={q} onChange={e=>{setOffset(0);setQ(e.target.value)}}/></label>
        <label><SlidersHorizontal size={16}/><select aria-label="Source" value={source} onChange={e=>{setSource(e.target.value);setOffset(0)}}><option value="">All sources</option>{data?.sources.map(name=><option key={name}>{name}</option>)}</select></label>
        <label><CalendarDays size={16}/><input aria-label="Published since" type="date" value={since} onChange={e=>{setSince(e.target.value);setOffset(0)}}/></label>
      </div>}
      {view==='brief'&&<p>{data?.brief_hours===168?'No matching stories in the last 24 hours. Showing recent stories from the past 7 days.':'Up to six stories from the past 24 hours.'}</p>}
      {view==='saved'&&<p>Bookmarks are stored in this browser.</p>}
      {loading&&!offset&&view==='stats'?<div className="report-loading" role="status" aria-label="Loading dashboard"><div/><div/></div>:loading&&!offset?<p role="status">Loading stories…</p>:view==='stats'?<Dashboard data={data} browse={(publisher,category)=>{
        navigate('latest',category)
        setSource(publisher)
      }}/>:<>
        {data?.items.map((item,i)=><React.Fragment key={item.id}>
          {featured&&i===1&&<h3>Latest stories</h3>}
          <Story brief={view==='brief'} item={item} featured={featured&&!i} saved={ids.includes(item.id)} toggle={()=>toggle(item.id)}/>
        </React.Fragment>)}
        {!data?.items.length&&<p>No stories here yet. {view==='latest'&&'Try changing filters or refreshing the feeds.'}</p>}
        {data?.more&&<button disabled={loading} className="refresh" onClick={()=>setOffset(offset+20)}>Load more <ChevronRight size={16}/></button>}
      </>}
      {featured&&data?.items.length>0&&<Tagline/>}
    </main>
  </div>
}
createRoot(document.getElementById('root')).render(<App/>)


