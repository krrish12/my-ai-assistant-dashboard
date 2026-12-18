import React, { useEffect, useState } from 'react';
import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer, BarChart, Bar } from 'recharts';
import { Users, Eye, Clock3, TrendingUp, Video, Sparkles } from 'lucide-react';

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'https://my-ai-assistant-api-7tq2.onrender.com';
const trend = [
  {day:'Nov 20',views:720,subs:1},{day:'Nov 24',views:980,subs:2},{day:'Nov 28',views:1120,subs:1},
  {day:'Dec 02',views:940,subs:2},{day:'Dec 06',views:1580,subs:3},{day:'Dec 10',views:1740,subs:4},
  {day:'Dec 14',views:1960,subs:3},{day:'Dec 17',views:2250,subs:5}
];
function Metric({icon:Icon,label,value,change}) {
  return <div className="metric"><div className="metric-top"><span>{label}</span><Icon size={18}/></div><strong>{value}</strong><small>{change}</small></div>;
}
export default function App(){
  const [snapshot,setSnapshot] = useState(null);
  const [apiState,setApiState] = useState('loading');
  useEffect(() => {
    const controller = new AbortController();
    fetch(`${API_BASE}/api/snapshot`, {signal:controller.signal})
      .then(response => { if (!response.ok) throw new Error(`API returned ${response.status}`); return response.json(); })
      .then(data => { setSnapshot(data); setApiState('connected'); })
      .catch(error => { if (error.name !== 'AbortError') setApiState('unavailable'); });
    return () => controller.abort();
  }, []);
  const channel = snapshot?.channel || {};
  const totals = snapshot?.totals || {};
  const shorts = snapshot?.shorts || {};
  const unclassified = snapshot?.unclassified || {};
  const period = snapshot?.period || {};
  const dateRange = period.startDate && period.endDate ? `${period.startDate} – ${period.endDate}` : 'Saved analytics period';
  const number = value => Number(value || 0).toLocaleString('en-IN');
  return <main className="shell">
    <aside className="sidebar"><div className="brand"><div className="brand-icon"><Sparkles size={20}/></div><span>MY AI ASSISTANT</span></div><div className="nav active"><TrendingUp size={17}/> Overview</div><div className="nav"><Video size={17}/> Video analytics</div><div className="nav"><Sparkles size={17}/> AI ideas</div><div className="channel"><div className="avatar">K</div><div><b>{channel.title || 'krishna s'}</b><small>{channel.handle || '@krrish8312'}</small></div></div></aside>
    <section className="content">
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
    </section>
  </main>;
}
