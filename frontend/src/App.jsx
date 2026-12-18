import React from 'react';
import { AreaChart, Area, XAxis, YAxis, Tooltip, ResponsiveContainer, BarChart, Bar } from 'recharts';
import { Users, Eye, Clock3, TrendingUp, Video, Sparkles } from 'lucide-react';

const trend = [
  {day:'Nov 20',views:720,subs:1},{day:'Nov 24',views:980,subs:2},{day:'Nov 28',views:1120,subs:1},
  {day:'Dec 02',views:940,subs:2},{day:'Dec 06',views:1580,subs:3},{day:'Dec 10',views:1740,subs:4},
  {day:'Dec 14',views:1960,subs:3},{day:'Dec 17',views:2250,subs:5}
];
const videos = [
  {name:'Shorts performance',views:38453,subs:27},
  {name:'Unclassified content',views:0,subs:10}
];
function Metric({icon:Icon,label,value,change}) { return <div className="metric"><div className="metric-top"><span>{label}</span><Icon size={18}/></div><strong>{value}</strong><small>{change}</small></div> }
export default function App(){
 return <main className="shell">
  <aside className="sidebar"><div className="brand"><div className="brand-icon"><Sparkles size={20}/></div><span>MY AI ASSISTANT</span></div><div className="nav active"><TrendingUp size={17}/> Overview</div><div className="nav"><Video size={17}/> Video analytics</div><div className="nav"><Sparkles size={17}/> AI ideas</div><div className="channel"><div className="avatar">K</div><div><b>krishna s</b><small>@krrish8312</small></div></div></aside>
  <section className="content">
   <header><div><p className="eyebrow">CREATOR WORKSPACE</p><h1>Channel overview</h1><p className="muted">Your Telugu channel growth at a glance.</p></div><div className="range">Nov 20 – Dec 17, 2026 <span>▾</span></div></header>
   <div className="notice"><span className="dot"></span><b>Saved analytics snapshot</b><span> · Not a live YouTube refresh</span></div>
   <div className="metrics">
    <Metric icon={Users} label="Current subscribers" value="43" change="Channel total"/>
    <Metric icon={TrendingUp} label="Net subscribers" value="+33" change="Selected 28-day period"/>
    <Metric icon={Eye} label="Shorts views" value="38,453" change="Selected 28-day period"/>
    <Metric icon={Clock3} label="Watch time" value="4,089 min" change="Estimated minutes watched"/>
   </div>
   <div className="grid">
    <article className="panel chart-panel"><div className="panel-head"><div><h2>Views trend</h2><p className="muted">Illustrative trend layout · connect live daily data to activate</p></div><span className="tag">28 DAYS</span></div><div className="chart"><ResponsiveContainer width="100%" height="100%"><AreaChart data={trend}><defs><linearGradient id="v" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#8b7cff" stopOpacity={.3}/><stop offset="100%" stopColor="#8b7cff" stopOpacity={0}/></linearGradient></defs><XAxis dataKey="day" axisLine={false} tickLine={false}/><YAxis hide/><Tooltip/><Area type="monotone" dataKey="views" stroke="#8b7cff" strokeWidth={3} fill="url(#v)"/></AreaChart></ResponsiveContainer></div></article>
    <article className="panel"><div className="panel-head"><div><h2>Subscriber sources</h2><p className="muted">By content classification</p></div></div><div className="chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={videos} layout="vertical"><XAxis type="number" hide/><YAxis type="category" dataKey="name" width={125} axisLine={false} tickLine={false}/><Tooltip/><Bar dataKey="subs" fill="#8b7cff" radius={[0,7,7,0]}/></BarChart></ResponsiveContainer></div><div className="legend"><span>27 Shorts subscribers gained</span><span>10 unclassified gained · 4 lost</span></div></article>
   </div>
   <div className="grid lower">
    <article className="panel"><div className="panel-head"><div><h2>Shorts engagement</h2><p className="muted">Average performance</p></div><Video size={18}/></div><div className="big">97.42%</div><p className="muted">Average percentage viewed</p><div className="progress"><span style={{width:'97.42%'}}/></div><div className="split"><span>15,525 engaged views</span><b>13 sec avg view duration</b></div></article>
    <article className="panel idea"><div className="idea-icon"><Sparkles/></div><div><h2>Next growth move</h2><p>Test a Telugu Shorts series with a strong opening in the first 1–2 seconds. Compare subscriber gains per 1,000 views across three uploads.</p><span className="tag">AI CONTENT EXPERIMENT</span></div></article>
   </div>
   <footer>My AI Assistant · Built for measured creator growth · Data source: previously retrieved vidIQ analytics snapshot</footer>
  </section>
 </main>
}