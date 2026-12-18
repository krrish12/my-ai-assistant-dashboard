import React, { useEffect, useState } from 'react';
import LocalVideoGenerator from './LocalVideoGenerator.jsx';
import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer, BarChart, Bar } from 'recharts';
import { Users, Eye, Clock3, TrendingUp, Video, Sparkles, Film, ArrowLeft, LoaderCircle } from 'lucide-react';

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'https://my-ai-assistant-api-7tq2.onrender.com';
const trend = [
  {day:'Nov 20',views:720,subs:1},{day:'Nov 24',views:980,subs:2},{day:'Nov 28',views:1120,subs:1},
  {day:'Dec 02',views:940,subs:2},{day:'Dec 06',views:1580,subs:3},{day:'Dec 10',views:1740,subs:4},
  {day:'Dec 14',views:1960,subs:3},{day:'Dec 17',views:2250,subs:5}
];
function Metric({icon:Icon,label,value,change}) {
  return <div className="metric"><div className="metric-top"><span>{label}</span><Icon size={18}/></div><strong>{value}</strong><small>{change}</small></div>;
}
function VideoGenerator() {
  const [form,setForm] = useState({provider:'runway',mode:'text',prompt:'',imageUrl:'',durationSeconds:5,aspectRatio:'9:16'});
  const [token,setToken] = useState(() => window.sessionStorage.getItem('videoAccessToken') || '');
  const [job,setJob] = useState(null);
  const [error,setError] = useState('');
  const [submitting,setSubmitting] = useState(false);
  const [showToken,setShowToken] = useState(false);
  const setField = (key,value) => setForm(old => ({...old,[key]:value}));
  useEffect(() => {
    if (!token) return;
    window.sessionStorage.setItem('videoAccessToken',token);
  },[token]);
  useEffect(() => {
    if (!job?.id || ['succeeded','failed','canceled','cancelled'].includes(String(job.status).toLowerCase())) return;
    let cancelled = false;
    const timer = window.setTimeout(async () => {
      try {
        const response = await fetch(`${API_BASE}/api/videos/${encodeURIComponent(job.id)}`,{headers:{'X-Video-Access-Token':token}});
        const data = await response.json();
        if (!response.ok) throw new Error(data.message || data.error || 'Could not refresh video status.');
        if (!cancelled) { setJob(data); setError(''); }
      } catch (e) { if (!cancelled) setError(e.message); }
    },8000);
    return () => { cancelled = true; window.clearTimeout(timer); };
  },[job,token]);
  async function generate(event) {
    event.preventDefault();
    setError('');
    setJob(null);
    if (!token.trim()) { setError('Enter the Video Access Token configured in Render.'); return; }
    if (!form.prompt.trim()) { setError('Enter a video prompt.'); return; }
    if (form.mode === 'image' && !form.imageUrl.trim()) { setError('Add a public HTTPS image URL for image-to-video.'); return; }
    setSubmitting(true);
    try {
      const response = await fetch(`${API_BASE}/api/videos`,{
        method:'POST',
        headers:{'Content-Type':'application/json','X-Video-Access-Token':token},
        body:JSON.stringify({...form,durationSeconds:Number(form.durationSeconds)})
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.message || data.error || 'Could not start video generation.');
      setJob(data);
    } catch(e) { setError(e.message); }
    finally { setSubmitting(false); }
  }
  const status = String(job?.status || '').toLowerCase();
  const finished = ['succeeded','failed','canceled','cancelled'].includes(status);
  return <div className="video-workspace">
    <div className="video-intro"><div className="video-mark"><Film size={22}/></div><div><p className="eyebrow">AI VIDEO STUDIO</p><h1>Video Generator</h1><p className="muted">Create clips for Telugu Shorts and landscape videos with either provider.</p></div></div>
    <div className="video-layout">
      <form className="panel generator-form" onSubmit={generate}>
        <div className="form-section"><label>Generation provider</label><div className="choice-row"><button type="button" className={form.provider==='runway'?'choice selected':'choice'} onClick={()=>setField('provider','runway')}>Runway</button><button type="button" className={form.provider==='bigmodel'?'choice selected':'choice'} onClick={()=>setField('provider','bigmodel')}>BigModel</button></div><small>Provider API credentials are stored only on the backend.</small></div>
        <div className="form-section"><label>Generation mode</label><div className="choice-row"><button type="button" className={form.mode==='text'?'choice selected':'choice'} onClick={()=>setField('mode','text')}>Text to video</button><button type="button" className={form.mode==='image'?'choice selected':'choice'} onClick={()=>setField('mode','image')}>Image to video</button></div>{form.provider==='bigmodel' && form.mode==='text' && <small>BigModel first creates a starter image, then animates it into a video.</small>}</div>
        {form.mode==='image' && <div className="form-section"><label htmlFor="imageUrl">Starting image URL</label><input id="imageUrl" type="url" placeholder="https://example.com/image.jpg" value={form.imageUrl} onChange={e=>setField('imageUrl',e.target.value)} required/><small>Use a public HTTPS image URL that you own or have permission to use.</small></div>}
        <div className="form-section"><label htmlFor="prompt">Describe your video</label><textarea id="prompt" rows="5" maxLength="1500" placeholder="A cinematic Telugu village sunrise, warm golden light, slow camera movement..." value={form.prompt} onChange={e=>setField('prompt',e.target.value)} required/><small>{form.prompt.length}/1500 characters · Be clear about subject, motion, camera and mood.</small></div>
        <div className="settings-row">
          <div className="form-section"><label htmlFor="ratio">Aspect ratio</label><select id="ratio" value={form.aspectRatio} onChange={e=>setField('aspectRatio',e.target.value)}><option value="9:16">9:16 · Shorts</option><option value="16:9">16:9 · Landscape</option><option value="1:1">1:1 · Square</option></select></div>
          <div className="form-section"><label htmlFor="duration">Duration</label><select id="duration" value={form.durationSeconds} onChange={e=>setField('durationSeconds',e.target.value)}><option value="5">5 seconds</option><option value="10">10 seconds</option></select></div>
        </div>
        <div className="form-section token-section"><label htmlFor="videoToken">Video Access Token</label><div className="token-row"><input id="videoToken" type={showToken?'text':'password'} autoComplete="off" placeholder="Paste the token you configured in Render" value={token} onChange={e=>setToken(e.target.value)}/><button type="button" className="reveal" onClick={()=>setShowToken(v=>!v)}>{showToken?'Hide':'Show'}</button></div><small>Stored in this browser tab's session only. Never use your provider API keys here.</small></div>
        {error && <div className="error-box" role="alert">{error}</div>}
        <button className="generate-button" type="submit" disabled={submitting}>{submitting?<><LoaderCircle className="spin" size={17}/> Starting…</>:<><Sparkles size={17}/> Generate video</>}</button>
        <p className="cost-note">Generation may use paid provider credits. Review your provider's pricing before starting. No video is generated until you press this button.</p>
      </form>
      <aside className="panel job-panel">
        <div className="panel-head"><div><h2>Generation status</h2><p className="muted">Your latest video job</p></div><span className="tag">ASYNC JOB</span></div>
        {!job && <div className="empty-job"><div className="empty-icon"><Video size={28}/></div><b>No video job yet</b><p>Choose a provider, describe your scene and start a generation. Your job will appear here.</p></div>}
        {job && <div className="job-details">
          <div className="status-line"><span className={finished?'status-dot done':'status-dot'}></span><b>{status.replaceAll('_',' ')}</b>{!finished && <span className="polling">Checking automatically</span>}</div>
          <p className="muted">Provider: {job.provider} · Mode: {job.mode || form.mode}</p>
          <div className="job-id"><small>Job ID</small><code>{job.id}</code></div>
          {job.progress !== undefined && <div className="progress"><span style={{width:`${Math.max(0,Math.min(100,Number(job.progress)||0))}%`}}/></div>}
          {job.videoUrl && <div className="video-result"><video controls playsInline src={job.videoUrl}/><a href={job.videoUrl} target="_blank" rel="noreferrer">Open generated video</a><small>Provider video links may expire. Save your result promptly.</small></div>}
          {job.error && <div className="error-box">{job.error}</div>}
          {!finished && <p className="muted">Video generation can take a few minutes. This page checks the provider task about every 8 seconds.</p>}
        </div>}
        <div className="provider-note"><b>Provider notes</b><p>Runway supports prompt-only and image-guided generation. BigModel's video models require a first-frame image; prompt-only requests create that image first.</p></div>
      </aside>
    </div>
  </div>;
}
export default function App(){
  const [snapshot,setSnapshot] = useState(null);
  const [apiState,setApiState] = useState('loading');
  const [activeTab,setActiveTab] = useState('overview');
  useEffect(() => {
    const controller = new AbortController();
    fetch(`${API_BASE}/api/snapshot`, {signal:controller.signal})
      .then(response => { if (!response.ok) throw new Error(`API returned ${response.status}`); return response.json(); })
      .then(data => { setSnapshot(data); setApiState('connected'); })
      .catch(error => { if (error.name !== 'AbortError') setApiState('unavailable'); });
    return () => controller.abort();
  },[]);
  const channel = snapshot?.channel || {};
  const totals = snapshot?.totals || {};
  const shorts = snapshot?.shorts || {};
  const unclassified = snapshot?.unclassified || {};
  const period = snapshot?.period || {};
  const dateRange = period.startDate && period.endDate ? `${period.startDate} – ${period.endDate}` : 'Saved analytics period';
  const number = value => Number(value || 0).toLocaleString('en-IN');
  return <main className="shell">
    <aside className="sidebar"><div className="brand"><div className="brand-icon"><Sparkles size={20}/></div><span>MY AI ASSISTANT</span></div><button className={activeTab==='overview'?'nav active':'nav'} onClick={()=>setActiveTab('overview')}><TrendingUp size={17}/> Overview</button><button className={activeTab==='videos'?'nav active':'nav'} onClick={()=>setActiveTab('videos')}><Film size={17}/> Video Generator</button><button className={activeTab==='localVideos'?'nav active':'nav'} onClick={()=>setActiveTab('localVideos')}><Sparkles size={17}/> Local Python Video</button><div className="nav"><Video size={17}/> Video analytics</div><div className="nav"><Sparkles size={17}/> AI ideas</div><div className="channel"><div className="avatar">K</div><div><b>{channel.title || 'krishna s'}</b><small>{channel.handle || '@krrish8312'}</small></div></div></aside>
    <section className="content">
      {activeTab==='localVideos' ? <LocalVideoGenerator onBack={()=>setActiveTab('overview')}/> : activeTab==='videos' ? <><button className="back-link" onClick={()=>setActiveTab('overview')}><ArrowLeft size={15}/> Back to overview</button><VideoGenerator/></> : <>
        <header><div><p className="eyebrow">CREATOR WORKSPACE</p><h1>Channel overview</h1><p className="muted">Your Telugu channel growth at a glance.</p></div><div className="range">{dateRange}<span>▾</span></div></header>
        <div className="notice"><span className="dot"></span><b>{apiState === 'connected' ? 'Backend connected · Saved analytics snapshot' : apiState === 'loading' ? 'Connecting to analytics backend…' : 'Backend unavailable · Showing fallback snapshot'}</b><span> · {snapshot?.liveData ? 'Live YouTube data' : 'Not a live YouTube refresh'}</span></div>
        <div className="metrics">
          <Metric icon={Users} label="Current subscribers" value={number(channel.subscribers ?? 43)} change="Channel total"/>
          <Metric icon={TrendingUp} label="Net subscribers" value={`+${number(totals.netSubscribers ?? 33)}`} change="Selected period"/>
          <Metric icon={Eye} label="Shorts views" value={number(totals.shortsViews ?? 38453)} change="Selected period"/>
          <Metric icon={Clock3} label="Watch time" value={`${number(totals.watchMinutes ?? 4089)} min`} change="Estimated minutes watched"/>
        </div>
        <div className="grid">
          <article className="panel chart-panel"><div className="panel-head"><div><h2>Views trend</h2><p className="muted">Illustrative trend layout · live daily series not connected yet</p></div><span className="tag">28 DAYS</span></div><div className="chart"><ResponsiveContainer width="100%" height="100%"><AreaChart data={trend}><defs><linearGradient id="v" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#8b7cff" stopOpacity={.3}/><stop offset="100%" stopColor="#8b7cff" stopOpacity={0}/></linearGradient></defs><XAxis dataKey="day" axisLine={false} tickLine={false}/><YAxis hide/><Tooltip/><Area type="monotone" dataKey="views" stroke="#8b7cff" strokeWidth={3} fill="url(#v)"/></AreaChart></ResponsiveContainer></div></article>
          <article className="panel"><div className="panel-head"><div><h2>Subscriber sources</h2><p className="muted">By content classification</p></div></div><div className="chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={[{name:'Shorts',subs:Number(shorts.subscribersGained ?? 27)},{name:'Unclassified',subs:Number(unclassified.subscribersGained ?? 10)}]} layout="vertical"><XAxis type="number" hide/><YAxis type="category" dataKey="name" width={125} axisLine={false} tickLine={false}/><Tooltip/><Bar dataKey="subs" fill="#8b7cff" radius={[0,7,7,0]}/></BarChart></ResponsiveContainer></div><div className="legend"><span>{number(shorts.subscribersGained ?? 27)} Shorts subscribers gained</span><span>{number(unclassified.subscribersGained ?? 10)} unclassified gained · {number(unclassified.subscribersLost ?? 4)} lost</span></div></article>
        </div>
        <div className="grid lower">
          <article className="panel"><div className="panel-head"><div><h2>Shorts engagement</h2><p className="muted">Average performance</p></div><Video size={18}/></div><div className="big">{Number(shorts.averageViewPercentage ?? 97.42).toFixed(2)}%</div><p className="muted">Average percentage viewed</p><div className="progress"><span style={{width:`${Math.min(100,Number(shorts.averageViewPercentage ?? 97.42))}%`}}/></div><div className="split"><span>{number(totals.engagedViews ?? 15525)} engaged views</span><b>{number(shorts.averageViewDurationSeconds ?? 13)} sec avg view duration</b></div></article>
          <article className="panel idea"><div className="idea-icon"><Sparkles/></div><div><h2>Next growth move</h2><p>Test a Telugu Shorts series with a strong opening in the first 1–2 seconds. Compare subscriber gains per 1,000 views across three uploads.</p><span className="tag">AI CONTENT EXPERIMENT</span></div></article>
        </div>
        <footer>My AI Assistant · Backend status: {apiState} · Data source: saved analytics snapshot; Google OAuth and live YouTube Analytics are not connected yet.</footer>
      </>}
    </section>
  </main>;
}
