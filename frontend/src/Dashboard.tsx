import { dmy } from "./dates";
import { lazy, ReactNode, Suspense, useEffect, useState } from "react";
import ScanPanel from "./ScanPanel";

import { useFull } from "./useFull";
import HeatLegend from "./HeatLegend";
const BrainScene = lazy(() => import("./BrainScene"));
type Api = <T>(path: string, body?: unknown) => Promise<T>;
type Summary = { patients: number; pending_facts: number; patients_needing_review: number; recent_runs: { id: number; patient: string; operation: string; status: string }[]; review_queue: { id: number; code: string; warnings: number }[] };
type Journey = { patient: string; synthetic: boolean; disclaimer: string; events: { record_id: number; date: string; instrument: string; version: string; score: number; status: string }[];
  changes: { instrument: string; version: string; delta: number; direction: string; days: number }[]; warnings: { record_id: number; type: string }[] };
type Scan = { id: number; scan_date: string };
const MAX: Record<string, number> = { "MMSE standard": 30, "MoCA 8.1": 30, "ADAS-Cog 11": 70, "ADAS-Cog 13": 85, "CDR global": 3, "ADL Katz": 6, "IADL Lawton": 8 };
const TABS = ["3D Brain Viewer", "MRI Slices", "Heatmap", "Comparison"];

const Card = ({ title, children, className = "" }: { title?: string; children: ReactNode; className?: string }) =>
  <div className={`card min-w-0 ${className}`}>{title && <h2 className="mb-3">{title}</h2>}{children}</div>;
const Bar = ({ pct }: { pct: number }) => <div className="h-2 rounded bg-[#282c48]"><div className="h-2 rounded bg-violet-500" style={{ width: `${pct}%` }} /></div>;

export default function Dashboard({ api, open, onPick }: { api: Api; open: (id: number) => void; onPick: (id: number) => void }) {
  const [view, setView] = useState("Lateral"), [spin, setSpin] = useState(true), [reset, setReset] = useState(0), [panel, setPanel] = useState("Summary");
  const [version, setVersion] = useState(0);
  const [full, setFull] = useFull();
  const [sum, setSum] = useState<Summary>(), [pid, setPid] = useState<number>(), [j, setJ] = useState<Journey>();
  const [scans, setScans] = useState<Scan[]>([]), [slices, setSlices] = useState<Record<string, string>>();
  const [tab, setTab] = useState(TABS[0]), [error, setError] = useState(""), [find, setFind] = useState("");
  const [hits, setHits] = useState<{ id: number; code: string }[]>([]);
  const fail = (e: Error) => setError(e.message);

  useEffect(() => { api<Summary>("/dashboard").then(async s => {
    setSum(s);
    setPid(s.review_queue[0]?.id ?? (await api<{ items: { id: number }[] }>("/patients?size=1")).items[0]?.id);
  }).catch(fail); }, [api]);
  useEffect(() => {
    if (!pid) return;
    onPick(pid);
    let live = true;
    setJ(undefined); setScans([]); setSlices(undefined); setError("");
    api<Journey>(`/patients/${pid}/journey`).then(x => live && setJ(x)).catch(fail);
    api<Scan[]>(`/patients/${pid}/scans`).then(async list => {
      if (!live) return;
      setScans(list);
      const last = list[list.length - 1];
      if (last) { const img = await api<Record<string, string>>(`/patients/${pid}/scans/${last.id}/preview`); if (live) setSlices(img); }
    }).catch(fail);
    return () => { live = false; };
  }, [api, pid, version]);
  useEffect(() => {
    let live = true;
    if (find) api<{ items: { id: number; code: string }[] }>(`/patients?size=5&q=${encodeURIComponent(find)}`).then(r => live && setHits(r.items)).catch(fail);
    else setHits([]);
    return () => { live = false; };
  }, [api, find]);

  const report = async () => {
    try {
      const r = await api<{ filename: string; markdown: string }>(`/patients/${pid}/report`);
      const link = document.createElement("a");
      link.href = URL.createObjectURL(new Blob([r.markdown], { type: "text/markdown" })); link.download = r.filename; link.click();
    } catch (e) { setError((e as Error).message); }
  };
  const usable = j?.events.filter(e => e.status !== "rejected" && !j.warnings.some(w => w.record_id === e.record_id)) ?? [];
  const latest = [...usable].reverse().find(e => e.instrument === "MMSE") ?? usable[usable.length - 1];
  const max = latest ? MAX[`${latest.instrument} ${latest.version}`] : 0;
  const dates = [...new Set(j?.events.map(e => e.date))];
  const marks = dates.length > 3 ? [dates[0], dates[Math.floor(dates.length / 2)], dates[dates.length - 1]] : dates;
  const image = slices && <img className="mx-auto max-h-56 rounded-lg" src={`data:image/png;base64,${slices.axial ?? Object.values(slices)[0]}`} alt="Latest uploaded scan" />;
  const worse = j?.changes.filter(c => c.direction === "worsened").length ?? 0;

  return (
    <div className="min-w-0 space-y-4">
      <div>
        <input type="search" className="w-full" aria-label="Search dashboard patient" placeholder="Search patient by code…" value={find} onChange={e => setFind(e.target.value)} />
        {hits.map(h => <button key={h.id} className="mr-2 mt-2" onClick={() => { setPid(h.id); setFind(""); }}>Show {h.code}</button>)}
      </div>
      <div className="banner">
        <span className="text-4xl" aria-hidden>🎗️</span>
        <div><strong className="text-lg">Early Detection. Better Care.</strong><p className="mute">{j?.patient ?? ""}</p></div>
        <svg viewBox="0 0 200 50" className="ml-auto hidden w-52 sm:block" aria-hidden><path d="M0 25h60l8-14 9 28 10-36 9 40 8-18h96" fill="none" stroke="#8b5cf6" strokeWidth="2" /></svg>
      </div>
      {error && <p role="alert">{error}</p>}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
        <Card className="flex flex-col">
          <div className="mb-3 flex flex-wrap gap-2">{TABS.map(t => <button key={t} className={t === tab ? "primary" : ""} aria-pressed={t === tab} onClick={() => setTab(t)}>{t}</button>)}</div>
          <div className="stage-wrap">
            <div className={full ? "stage fs" : "stage"}>
              {(tab === TABS[0] || tab === TABS[2]) && <><Suspense fallback={<p className="p-4">Loading 3D…</p>}><BrainScene key={reset} view={view} spin={spin} mode={tab === TABS[2] ? "heatmap" : "glass"} /></Suspense>
                <div className="absolute left-2 top-2 flex flex-wrap gap-2"><select aria-label="Brain view" value={view} onChange={e => { setView(e.target.value); setSpin(false); }}>{["Lateral", "Right", "Front", "Back", "Top", "Bottom", "Medial"].map(v => <option key={v}>{v}</option>)}</select>
                  <button aria-pressed={spin} className={spin ? "primary" : ""} onClick={() => setSpin(!spin)}>Rotate</button><button onClick={() => { setView("Lateral"); setReset(reset + 1); }}>Reset</button><button onClick={() => setFull(!full)}>{full ? "Exit full screen" : "Full screen"}</button></div>
                {latest && <div className="score"><div className="ring" style={{ background: `conic-gradient(#4ade80 ${max ? (latest.score / max) * 360 : 0}deg, #282c48 0)` }}><span>{latest.score}/{max}</span></div>{latest.instrument} · {dmy(latest.date)}</div>}
                {tab === TABS[2] ? <div className="absolute bottom-2 right-2"><HeatLegend /></div> : <p className="caption">Reference brain</p>}</>}
              {tab === TABS[1] && pid && <div className="p-3"><ScanPanel id={pid} api={api} onAdded={() => setVersion(v => v + 1)} /></div>}
              {tab === TABS[3] && <div className="p-4">{j?.changes.length ? j.changes.map(c => <p key={c.instrument + c.version}>{c.instrument} {c.version}: {c.direction}, {c.delta > 0 ? "+" : ""}{c.delta} over {c.days} days</p>) : <p>Not enough comparable records.</p>}</div>}
            </div>
          </div>
        </Card>
        <div className="flex min-w-0 flex-col gap-4">
          <Card title="Clinical Analysis & Explainability">
            <div className="mb-2 flex flex-wrap gap-2">{["Summary", "Key Findings", "Next steps"].map(n => <button key={n} className={panel === n ? "primary" : ""} onClick={() => setPanel(n)}>{n}</button>)}</div>
            {panel === "Summary" && <><p><strong>{j ? `${worse} of ${j.changes.length} compared scales worsened` : "Loading…"}</strong></p><p className="mute my-2">{scans.length} scans on file.</p>{image}</>}
            {panel === "Key Findings" && <>{j?.changes.map(c => <p key={c.instrument + c.version}>{c.instrument}: {c.direction}</p>)}{j?.warnings.map((w, i) => <p key={i}>Record {w.record_id}: {w.type.replaceAll("_", " ")}</p>)}</>}
            {panel === "Next steps" && <><p>{j?.warnings.length ? "Review the flagged records." : "No flagged records."}</p><p>{scans.length ? "Check the uploaded scan." : "Upload a scan if one exists."}</p></>}
            <div className="mt-2 flex flex-wrap gap-2"><button disabled={!pid} onClick={() => open(pid!)}>View records →</button><button className="primary" disabled={!pid} onClick={report}>View Full Report →</button></div>
          </Card>
          <Card title="Patient Journey Timeline" className="flex flex-1 flex-col justify-between gap-3">
            <button className="mb-2" disabled={!pid} onClick={() => open(pid!)}>View details →</button>
            <div className="flex flex-1 flex-col justify-evenly text-sm">{dates.slice(-6).reverse().map(d => <p key={d} className="flex justify-between border-b border-[#282c48] py-1"><span>{dmy(d)}</span><span className="mute">{j!.events.filter(e => e.date === d).length} assessments</span></p>)}</div>
            <ol className="timeline flex justify-between gap-2 text-center text-sm">{marks.map((d, i) =>
              <li key={d} className="flex-1"><span className="dot" />{i === 0 ? "Baseline" : i === marks.length - 1 ? "Latest" : "Follow-up"}<br />{dmy(d)}</li>)}</ol>
          </Card>
        </div>
      </div>
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card title="Key Insights">
          <div className="grid grid-cols-3 text-center">{[[dates.length, "Assessment dates"], [j?.warnings.length ?? 0, "Warnings"], [sum?.patients ?? 0, "Patients"]].map(([v, l]) =>
            <div key={l}><strong className="text-2xl">{v}</strong><p className="mute text-sm">{l}</p></div>)}</div>
          <ol className="mt-3 space-y-1 text-sm" aria-label="Alzheimer’s journey stages">{[["#4ade80", "Preclinical", "No noticeable symptoms"], ["#a3e635", "Mild cognitive impairment", "Measurable decline"], ["#facc15", "Mild dementia", "Daily tasks affected"], ["#fb923c", "Moderate dementia", "More help needed"], ["#f87171", "Severe dementia", "Full-time care"]].map(([c, n, d]) =>
            <li key={n} className="flex items-center gap-2 rounded-lg border border-[#282c48] px-2 py-1"><span className="h-3 w-3 shrink-0 rounded-full" style={{ background: c }} /><strong>{n}</strong><span className="mute ml-auto text-right text-xs">{d}</span></li>)}</ol>
          <div className="mt-3 grid grid-cols-4 text-center text-xs">{[["🏃", "Stay active"], ["😴", "Sleep well"], ["🧩", "Keep learning"], ["🤝", "Stay connected"]].map(([i, t]) =>
            <div key={t}><span className="text-2xl" aria-hidden>{i}</span><p>{t}</p></div>)}</div>
        </Card>
        <Card title="Recorded Change">
          {j?.changes.map(c => { const pct = Math.round(Math.abs(c.delta) / (MAX[`${c.instrument} ${c.version}`] || 1) * 100);
            return <div key={c.instrument + c.version} className="mb-2 text-sm"><p>{c.instrument}: {c.direction}, {pct}% of scale</p><Bar pct={pct} /></div>; })}
          <h3 className="mt-3 font-semibold">Latest scores</h3>
          {usable.slice(-5).reverse().map(e => <p key={e.record_id} className="flex justify-between border-b border-[#282c48] py-1 text-sm"><span>{e.instrument} {e.version}</span><span className="mute">{dmy(e.date)}</span><strong>{e.score}</strong></p>)}
          
        </Card>
        <Card title="Review queue">
          <p className="mute text-sm">{sum?.patients_needing_review ?? 0} patients with open warnings, {sum?.pending_facts ?? 0} extracted scores pending.</p>
          {sum?.review_queue.slice(0, 5).map(p => <p key={p.id} className="mt-1"><button onClick={() => setPid(p.id)}>{p.code}</button> {p.warnings} open</p>)}
          <button className="primary mt-2" disabled={!pid} onClick={() => open(pid!)}>View full record →</button>
          <h3 className="mt-3 font-semibold">Recent agent runs</h3>
          {!sum?.recent_runs.length && <p className="mute text-sm">No runs yet. Open a patient and press Run agents.</p>}
          {sum?.recent_runs.map(r => <p key={r.id} className="flex justify-between border-b border-[#282c48] py-1 text-sm"><span>{r.patient}</span><span>{r.operation}</span><span className="mute">{r.status.replaceAll("_", " ")}</span></p>)}
        </Card>
      </div>
    </div>
  );
}
