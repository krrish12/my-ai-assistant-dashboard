import React, { useEffect, useState } from 'react';
import { Film, ImagePlus, LoaderCircle, Download, ArrowLeft, WandSparkles, Volume2 } from 'lucide-react';

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'https://my-ai-assistant-api-7tq2.onrender.com';

export default function LocalVideoGenerator({ onBack }) {
  const [topic, setTopic] = useState('');
  const [prompt, setPrompt] = useState('');
  const [ratio, setRatio] = useState('9:16');
  const [duration, setDuration] = useState(12);
  const [voiceLanguage, setVoiceLanguage] = useState('te');
  const [images, setImages] = useState([]);
  const [token, setToken] = useState(() => window.sessionStorage.getItem('videoAccessToken') || '');
  const [job, setJob] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [promptBusy, setPromptBusy] = useState(false);
  const [downloadBusy, setDownloadBusy] = useState(false);
  const [aiClipBusy, setAiClipBusy] = useState(false);
  const [aiClipDuration, setAiClipDuration] = useState(5);
  const [aiClipUrl, setAiClipUrl] = useState('');
  const [pollAttempt, setPollAttempt] = useState(0);

  useEffect(() => {
    if (token) window.sessionStorage.setItem('videoAccessToken', token);
  }, [token]);

  useEffect(() => {
    if (!job?.job_id || ['succeeded', 'failed'].includes(job.status)) return;
    let cancelled = false;
    const timer = window.setTimeout(async () => {
      try {
        const response = await fetch(`${API_BASE}/api/local-videos/${encodeURIComponent(job.job_id)}`, {
          headers: { 'X-Video-Access-Token': token }
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || data.message || 'Could not refresh local video status.');
        if (!cancelled) { setJob({ ...data, job_id: data.id || job.job_id }); setError(''); }
      } catch (e) {
        if (!cancelled) {
          setError(e.message);
          setPollAttempt(value => value + 1);
        }
      }
    }, 3000);
    return () => { cancelled = true; window.clearTimeout(timer); };
  }, [job, token, pollAttempt]);

  async function generatePrompt() {
    setError('');
    if (!topic.trim()) { setError('ముందుగా వీడియో అంశాన్ని నమోదు చేయండి.'); return; }
    if (!token.trim()) { setError('AI prompt generation కోసం Dashboard Video Access Token నమోదు చేయండి.'); return; }
    setPromptBusy(true);
    try {
      const response = await fetch(`${API_BASE}/api/ai-prompts`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-Video-Access-Token': token
        },
        body: JSON.stringify({ topic: topic.trim() })
      });
      const responseText = await response.text();
      let result = {};
      try { result = responseText ? JSON.parse(responseText) : {}; }
      catch { result = { message: responseText.slice(0, 300) }; }
      const serverMessage = result.detail || result.message || result.error || result.title;
      if (!response.ok) {
        throw new Error(serverMessage || `AI prompt request failed (HTTP ${response.status}).`);
      }
      if (!result.prompt || !result.prompt.trim()) {
        throw new Error(serverMessage || 'Gemini returned an empty prompt. Please try again.');
      }
      setPrompt(result.prompt.trim());
      setVoiceLanguage('te');
    } catch (e) {
      setError(e.message || 'Could not generate the AI prompt.');
    } finally {
      setPromptBusy(false);
    }
  }


  async function generateAiScene() {
    setError('');
    if (!token.trim()) { setError('Enter the Video Access Token configured on the backend.'); return; }
    if (!prompt.trim()) { setError('Generate or enter a video prompt first.'); return; }
    setAiClipBusy(true);
    setAiClipUrl('');
    try {
      const response = await fetch(`${API_BASE}/api/local-videos/ai-video/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Video-Access-Token': token },
        body: JSON.stringify({ prompt: prompt.trim(), aspect_ratio: ratio, duration_seconds: Number(aiClipDuration) })
      });
      if (!response.ok) {
        const responseText = await response.text();
        let message = 'AI video generation failed.';
        try { const data = JSON.parse(responseText); message = data.detail || data.message || message; }
        catch { if (responseText) message = responseText.slice(0, 250); }
        throw new Error(message);
      }
      const blob = await response.blob();
      if (!blob.type.includes('video') || blob.size < 1024) throw new Error('The AI provider returned an empty or invalid video.');
      setAiClipUrl(URL.createObjectURL(blob));
    } catch (e) {
      setError(e.message || 'AI video generation failed.');
    } finally {
      setAiClipBusy(false);
    }
  }

  async function start(event) {
    event.preventDefault();
    setError('');
    if (!token.trim()) { setError('Enter the Video Access Token already configured on the backend.'); return; }
    if (!prompt.trim()) { setError('Generate or enter a video prompt first.'); return; }
    if (!Number.isInteger(Number(duration)) || Number(duration) < 4 || Number(duration) > 300) { setError('Choose a duration from 4 to 300 seconds.'); return; }
    if (images.length > 8) { setError('Choose up to 8 images.'); return; }
    if (images.some(file => file.size > 12 * 1024 * 1024)) { setError('Each image must be 12 MB or smaller.'); return; }
    setBusy(true);
    setJob(null);
    try {
      const data = new FormData();
      data.append('prompt', prompt);
      data.append('aspectRatio', ratio);
      data.append('durationSeconds', String(duration));
      data.append('voiceLanguage', voiceLanguage);
      images.forEach(file => data.append('images', file));
      const response = await fetch(`${API_BASE}/api/local-videos`, {
        method: 'POST',
        headers: { 'X-Video-Access-Token': token },
        body: data
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail || result.message || 'Could not queue local video.');
      setJob({ ...result, job_id: result.job_id || result.id });
    } catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }

  async function download() {
    if (!job?.job_id) return;
    setDownloadBusy(true);
    setError('');
    try {
      const response = await fetch(`${API_BASE}/api/local-videos/${encodeURIComponent(job.job_id)}/download`, {
        headers: { 'X-Video-Access-Token': token }
      });
      if (!response.ok) {
        let message = 'Could not download the MP4.';
        try { const data = await response.json(); message = data.detail || message; } catch {}
        throw new Error(message);
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = url;
      anchor.download = `${job.job_id}.mp4`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) { setError(e.message); }
    finally { setDownloadBusy(false); }
  }

  const status = String(job?.status || '').toLowerCase();
  const progress = Math.max(0, Math.min(100, Number(job?.progress) || 0));
  return <div className="video-workspace">
    <button className="back-link" onClick={onBack}><ArrowLeft size={15}/> Back to overview</button>
    <div className="video-intro"><div className="video-mark"><Film size={22}/></div><div><p className="eyebrow">NO PAID AI API</p><h1>Local Python Video</h1><p className="muted">Create a Telugu video prompt from a topic, narrate it, and render it with motion title cards or your own images.</p></div></div>
    <div className="video-layout">
      <form className="panel generator-form" onSubmit={start}>
        <div className="form-section"><label htmlFor="promptTopic">వీడియో అంశం / Video topic</label><textarea id="promptTopic" rows="2" maxLength="300" value={topic} onChange={e => setTopic(e.target.value)} placeholder="ఉదా: హైదరాబాద్ నగర అందాలు, అంతరిక్ష ప్రయాణం, ప్రకృతి దృశ్యాలు"/><button className="generate-button" type="button" onClick={generatePrompt} disabled={promptBusy || busy}>{promptBusy ? <><LoaderCircle className="spin" size={16}/> Generating with AI…</> : <><WandSparkles size={16}/> Generate AI Telugu video prompt</>}</button><small>Gemini AI creates a topic-specific Telugu cinematic prompt. Free-tier quota applies; generation needs GEMINI_API_KEY on the backend.</small></div>
        <div className="form-section"><label htmlFor="localPrompt">Generated video prompt (editable)</label><textarea id="localPrompt" rows="8" maxLength="1200" value={prompt} onChange={e => setPrompt(e.target.value)} placeholder="Enter a topic above and generate your AI Telugu video prompt." required/><small>{prompt.length}/1200 · This same prompt is sent to the renderer and used for narration.</small></div>
        <div className="form-section"><label htmlFor="localImages">Optional images (up to 8)</label><input id="localImages" type="file" accept="image/jpeg,image/png,image/webp" multiple onChange={e => setImages(Array.from(e.target.files || []).slice(0, 8))}/><small><ImagePlus size={12} style={{display:'inline',verticalAlign:'middle'}}/> JPEG, PNG or WebP · 12 MB maximum per image. Without images, designed title cards are rendered.</small>{images.length > 0 && <small>{images.length} image(s) selected</small>}</div>
        <div className="settings-row">
          <div className="form-section"><label htmlFor="localRatio">Aspect ratio</label><select id="localRatio" value={ratio} onChange={e => setRatio(e.target.value)}><option value="9:16">9:16 · Shorts</option><option value="16:9">16:9 · Landscape</option><option value="1:1">1:1 · Square</option></select></div>
          <div className="form-section"><label htmlFor="localDuration">Duration (4 seconds–5 minutes)</label><input id="localDuration" type="number" min="4" max="300" step="1" value={duration} onChange={e => setDuration(e.target.value === "" ? "" : Math.max(4, Math.min(300, Number(e.target.value))))} required/><small>Choose any whole number of seconds, up to 300 seconds (05:00).</small></div>
        </div>
        <div className="form-section"><label htmlFor="localVoice"><Volume2 size={14} style={{display:'inline',verticalAlign:'middle'}}/> Voiceover language</label><select id="localVoice" value={voiceLanguage} onChange={e => setVoiceLanguage(e.target.value)}><option value="te">Telugu neural voice</option><option value="en">English neural voice</option><option value="auto">Automatic (detect Telugu / English)</option><option value="off">No voiceover</option></select><small>The generated Telugu prompt is narrated in Telugu by default. Neural voice requires internet access; local fallback may sound synthetic.</small></div>
        <div className="form-section token-section"><label htmlFor="localToken">Dashboard Video Access Token</label><input id="localToken" type="password" autoComplete="off" value={token} onChange={e => setToken(e.target.value)} placeholder="Same token used by the existing Video Generator"/></div>
        {error && <div className="error-box" role="alert">{error}</div>}
        <button className="generate-button" type="submit" disabled={busy}>{busy ? <><LoaderCircle className="spin" size={17}/> Queueing…</> : <><Film size={17}/> Create local video</>}</button>
        <div className="form-section ai-video-test">
          <label htmlFor="aiClipDuration">Real AI video test clip</label>
          <div className="settings-row">
            <select id="aiClipDuration" value={aiClipDuration} onChange={e => setAiClipDuration(Number(e.target.value))}>
              <option value={3}>3 seconds</option><option value={5}>5 seconds</option><option value={8}>8 seconds</option><option value={10}>10 seconds</option><option value={15}>15 seconds</option>
            </select>
            <button className="generate-button" type="button" onClick={generateAiScene} disabled={aiClipBusy || busy}>
              {aiClipBusy ? <><LoaderCircle className="spin" size={17}/> Generating real AI video…</> : <><Film size={17}/> Generate real AI video scene</>}
            </button>
          </div>
          <small>This sends your prompt to Gemini Omni on Google Cloud and returns an actual MP4 scene. Generation is only requested when you press this button; Google Cloud billing or credits may apply.</small>
          {aiClipUrl && <div className="video-result"><video controls playsInline src={aiClipUrl}/><a href={aiClipUrl} download="ai-generated-scene.mp4">Download AI-generated scene</a></div>}
        </div>
        <p className="cost-note">AI prompt generation uses Gemini when configured and may be subject to free-tier limits. The video renderer itself uses Pillow and FFmpeg, not a generative video model. Prompt-only mode makes animated title cards; uploaded images become a motion slideshow. No paid API is called.</p>
      </form>
      <aside className="panel job-panel">
        <div className="panel-head"><div><h2>Local job status</h2><p className="muted">Asynchronous rendering progress</p></div><span className="tag">LOCAL RENDER</span></div>
        {!job && <div className="empty-job"><div className="empty-icon"><Film size={28}/></div><b>No local job yet</b><p>Generate a prompt and submit it to queue your render.</p></div>}
        {job && <div className="job-details"><div className="status-line"><span className={status === 'succeeded' ? 'status-dot done' : 'status-dot'}/><b>{status.replaceAll('_',' ')}</b></div><p className="muted">Job ID: {job.job_id}</p><div className="progress"><span style={{width:`${progress}%`}}/></div><small className="muted">{progress}% complete</small>{job.error && <div className="error-box">{job.error}</div>}{status === 'succeeded' && <button className="generate-button" onClick={download} disabled={downloadBusy}>{downloadBusy ? <LoaderCircle className="spin" size={17}/> : <Download size={17}/>} Download MP4</button>}{!['succeeded','failed'].includes(status) && <p className="muted">The dashboard checks status every few seconds. Keep this page open while rendering.</p>}</div>}
        <div className="provider-note"><b>Rendering limits</b><p>Rendering uses CPU and storage on the Python service. The first local run requires FFmpeg and the server environment variables to be configured.</p></div>
      </aside>
    </div>
  </div>;
}
