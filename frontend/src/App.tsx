import { dateField, dmy, iso } from "./dates";
import { FormEvent, lazy, Suspense, useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

import Dashboard from "./Dashboard";
import Login from "./Login";
import ScanPanel from "./ScanPanel";
const Brain = lazy(() => import("./Brain"));

type Ev = { record_id: number; date: string; instrument: string; version: string; score: number; status: string; source: string };
type Journey = { patient: string; synthetic: boolean; disclaimer: string; events: Ev[];
  changes: { instrument: string; version: string; delta: number; direction: string; days: number }[];
  warnings: { record_id: number; type: string }[] };
type Run = { status: string; events: { agent: string; tool: string; status: string; attempts: number; duration_ms: number; evidence: number[] }[] };
type Api = <T>(path: string, body?: unknown, method?: string) => Promise<T>;
const words = (s: string) => s.replaceAll("_", " ");

function Trend({ events, flagged }: { events: Ev[]; flagged: Set<number> }) {
  const t = events.map(e => Date.parse(e.date)), s = events.map(e => e.score);
  const pos = (v: number, a: number[], size: number) => 8 + (size - 16) * (Math.max(...a) === Math.min(...a) ? 0.5 : (v - Math.min(...a)) / (Math.max(...a) - Math.min(...a)));
  const pts = events.map((e, i) => ({ e, x: pos(t[i], t, 300), y: 70 - pos(s[i], s, 70) }));
  return (
    <figure>
      <figcaption>{events[0].instrument} {events[0].version}: scores {Math.min(...s)} to {Math.max(...s)}</figcaption>
      <svg viewBox="0 0 300 70" className="w-full max-w-md" role="img" aria-label={`${events[0].instrument} scores over time`}>
        <polyline fill="none" stroke="var(--teal)" strokeWidth="2" points={pts.filter(p => !flagged.has(p.e.record_id)).map(p => `${p.x},${p.y}`).join(" ")} />
        {pts.map(p => <circle key={p.e.record_id} cx={p.x} cy={p.y} r="4" fill={flagged.has(p.e.record_id) ? "var(--gold)" : "var(--teal)"}><title>{dmy(p.e.date)}: {p.e.score}</title></circle>)}
      </svg>
    </figure>
  );
}

type Fact = { id: number; file: string; line: number; snippet: string; instrument: string; version: string; score: number; date: string; caution: string | null };

function Documents({ id, api, onAccept }: { id: number; api: Api; onAccept: () => Promise<unknown> }) {
  const [facts, setFacts] = useState<Fact[]>([]), [note, setNote] = useState(""), [busy, setBusy] = useState(false);
  const load = useCallback(() => api<Fact[]>(`/patients/${id}/facts`).then(setFacts), [api, id]);
  const act = async (f: () => Promise<unknown>) => { setBusy(true); try { await f(); } catch (e) { setNote((e as Error).message); } setBusy(false); };
  useEffect(() => { act(load); }, [load]);
  return (
    <section>
      <h2>Documents</h2>
      <input type="file" accept=".txt,.pdf,.docx,.png,.jpg,.jpeg" aria-label="Upload document" disabled={busy} onChange={e => {
        const input = e.currentTarget, file = input.files?.[0];
        if (!file) return;
        const form = new FormData(); form.append("file", file);
        act(async () => {
          const r = await api<{ proposed: number; unparsed_lines: number[] }>(`/patients/${id}/documents`, form);
          setNote(`${r.proposed} score${r.proposed === 1 ? "" : "s"} proposed. ${r.unparsed_lines.length ? `Check lines ${r.unparsed_lines.join(", ")} by hand.` : ""}`);
          await load();
        }).then(() => { input.value = ""; });
      }} />
      <p role="status">{note}</p>
      {facts.map(f => (
        <p key={f.id}>{dmy(f.date)}: {f.instrument} {f.version} = {f.score} ({f.file}, line {f.line}: “{f.snippet}”){" "}
          {f.caution && <strong style={{ color: "var(--gold)" }}>Check: {f.caution}. </strong>}
          {["accept", "reject"].map(d => <button key={d} disabled={busy} onClick={() => act(async () => {
            await api(`/patients/${id}/facts/${f.id}`, { decision: d }); setNote(""); await load(); if (d === "accept") await onAccept();
          })}>{d === "accept" ? "Accept" : "Reject"}</button>)}
        </p>))}
    </section>
  );
}

type Hit = { document_id: number; file: string; line: number; text: string };

type Answer = { claims: { text: string; sources: number[]; kind: string }[]; sources: { n: number; kind: string; file?: string; line?: number; title?: string; first_line?: number; text: string }[]; note: string };

function Search({ id, api }: { id: number; api: Api }) {
  const [q, setQ] = useState(""), [hits, setHits] = useState<Hit[]>(), [error, setError] = useState(""), [busy, setBusy] = useState(false);
  const [ans, setAns] = useState<Answer>();
  const ask = async () => {
    setBusy(true); setError(""); setAns(undefined);
    try { setAns(await api<Answer>(`/patients/${id}/ask`, { question: q })); } catch (x) { setError((x as Error).message); }
    setBusy(false);
  };
  const run = async (e: FormEvent) => {
    e.preventDefault(); setBusy(true); setError(""); setHits(undefined);
    try { setHits((await api<{ results: Hit[] }>(`/patients/${id}/search?q=${encodeURIComponent(q)}`)).results); }
    catch (x) { setError((x as Error).message); }
    setBusy(false);
  };
  return (
    <section>
      <h2>Search documents</h2>
      <form onSubmit={run} className="flex flex-wrap gap-2">
        <input aria-label="Search words" value={q} minLength={2} maxLength={200} required onChange={e => setQ(e.target.value)} />
        <button disabled={busy}>Search</button>
        <button type="button" disabled={busy || q.length < 3} onClick={ask}>Ask AI</button>
      </form>
      {error && <p role="alert">{error}</p>}
      {ans && <div>
        <p>{ans.note}</p>
        {ans.claims.length === 0 && <p>No cited answer was found.</p>}
        {ans.claims.map((c, i) => <p key={i}><strong>{c.kind === "patient" ? "Patient record" : c.kind === "research" ? "General research" : "Mixed evidence"}:</strong> {c.text} [{c.sources.join(", ")}]</p>)}
        {ans.sources.map(s => <p key={s.n} className="text-sm">[{s.n}] {s.kind === "patient" ? `${s.file}, line ${s.line}` : `${s.title}, from line ${s.first_line}`}: “{s.text}”</p>)}
      </div>}
      {hits?.length === 0 && <p>No matching lines. Try different words or upload a document.</p>}
      {hits?.map(h => <p key={`${h.document_id}-${h.line}`}>“{h.text}” ({h.file}, line {h.line}, unverified)</p>)}
    </section>
  );
}

type Estimate = { score: number; mmse: { date: string; score: number }; age: number; warnings: string[]; contributions: Record<string, number>; note: string };

function ResearchEstimate({ id, api }: { id: number; api: Api }) {
  const [out, setOut] = useState<Estimate>(), [error, setError] = useState(""), [busy, setBusy] = useState(false);
  const submit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault(); setBusy(true); setError(""); setOut(undefined);
    const body = Object.fromEntries([...new FormData(e.currentTarget)].filter(([, v]) => v !== "").map(([k, v]) => [k, Number(v)]));
    try { setOut(await api<Estimate>(`/patients/${id}/estimate`, body)); } catch (x) { setError((x as Error).message); }
    setBusy(false);
  };
  return (
    <section>
      <h2>Research estimate (OASIS model)</h2>
      <form onSubmit={submit} onChange={() => setOut(undefined)} className="flex flex-wrap gap-2">
        <select name="male" aria-label="Sex" required defaultValue=""><option value="" disabled>Sex</option><option value="1">Male</option><option value="0">Female</option></select>
        {[["SES", "SES 1 to 5 (optional)"], ["eTIV", "eTIV (cm³)"], ["nWBV", "nWBV (0 to 1)"], ["ASF", "ASF"]].map(([n, label]) =>
          <input key={n} name={n} type="number" step="any" required={n !== "SES"} aria-label={label} placeholder={label} />)}
        <button disabled={busy}>Estimate</button>
      </form>
      {error && <p role="alert">{error}</p>}
      {out && <div>
        <p>Model score {out.score.toFixed(2)} (0 resembles non-demented, 1 resembles demented OASIS subjects). Age {out.age}, MMSE {out.mmse.score} from {dmy(out.mmse.date)}.</p>
        <p>Contributions: {Object.entries(out.contributions).map(([k, v]) => `${k} ${v > 0 ? "+" : ""}${v.toFixed(2)}`).join(", ")}</p>
        {out.warnings.map(w => <p key={w} style={{ color: "var(--gold)" }}>{w}</p>)}
        <p className="text-sm">{out.note}</p>
      </div>}
    </section>
  );
}

type Past = { date: string; kind: string; text: string; origin: string };
type Consent = { purpose: string; granted: boolean; note: string };

function History({ id, api }: { id: number; api: Api }) {
  const [list, setList] = useState<Past[]>([]), [error, setError] = useState("");
  const load = useCallback(() => api<Past[]>(`/patients/${id}/history`).then(setList).catch(e => setError(e.message)), [api, id]);
  useEffect(() => { load(); }, [load]);
  const add = (path: string) => async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault(); setError(""); const form = e.currentTarget;
    const body = Object.fromEntries([...new FormData(form)].filter(([, v]) => v !== "").map(([k, v]) => [k, k === "note" || k === "name" ? v : iso(String(v))]));
    try { await api(`/patients/${id}/${path}`, body); form.reset(); await load(); } catch (x) { setError((x as Error).message); }
  };
  return (
    <section className="space-y-2">
      <h2>Visits and medications</h2>
      <div className="max-h-64 overflow-y-auto">{list.length === 0 ? <p>None recorded.</p> : list.map((h, i) => <p key={i}>{dmy(h.date)}: {h.kind}, {h.text} ({h.origin})</p>)}</div>
      <form onSubmit={add("visits")} className="flex flex-wrap gap-2">
        <input name="on" {...dateField} aria-label="Visit date" required />
        <input name="note" aria-label="Visit note" placeholder="Visit note" minLength={3} maxLength={500} required />
        <button>Add visit</button>
      </form>
      <form onSubmit={add("medications")} className="flex flex-wrap items-center gap-2">
        <input name="name" aria-label="Medication name" placeholder="Medication" minLength={2} maxLength={100} required />
        <label>From <input name="start" {...dateField} required /></label>
        <label>To (optional) <input name="end" {...dateField} /></label>
        <button>Add medication</button>
      </form>
      {error && <p role="alert">{error}</p>}
    </section>
  );
}

function Consents({ id, api }: { id: number; api: Api }) {
  const [list, setList] = useState<Consent[]>([]), [error, setError] = useState("");
  const load = useCallback(() => api<Consent[]>(`/patients/${id}/consents`).then(setList).catch(e => setError(e.message)), [api, id]);
  useEffect(() => { load(); }, [load]);
  return (
    <section className="space-y-2">
      <h2>Consent</h2>
      {list.length === 0 && <p>None recorded. AI answers are blocked for this patient.</p>}
      {list.map((c, i) => <p key={i}>{words(c.purpose)}: {c.granted ? "granted" : "withdrawn or refused"} ({c.note})</p>)}
      <form className="flex flex-wrap gap-2" onSubmit={async e => {
        e.preventDefault(); setError(""); const form = e.currentTarget, data = new FormData(form);
        try { await api(`/patients/${id}/consents`, { purpose: data.get("purpose"), granted: data.get("granted") === "yes", note: data.get("note") }); form.reset(); await load(); }
        catch (x) { setError((x as Error).message); }
      }}>
        <select name="purpose" aria-label="Consent purpose"><option value="external_ai">external AI</option><option value="research_use">research use</option></select>
        <select name="granted" aria-label="Consent decision"><option value="yes">granted</option><option value="no">withdrawn or refused</option></select>
        <input name="note" aria-label="Consent basis" placeholder="Basis, e.g. form reference" minLength={5} maxLength={300} required />
        <button>Record consent</button>
      </form>
      {error && <p role="alert">{error}</p>}
    </section>
  );
}

function Patient({ id, api }: { id: number; api: Api }) {
  const [j, setJ] = useState<Journey>(), [run, setRun] = useState<Run>(), [op, setOp] = useState("summary"), [goal, setGoal] = useState("");
  const [open, setOpen] = useState<number>(), [reason, setReason] = useState(""), [error, setError] = useState(""), [busy, setBusy] = useState(false);
  const load = useCallback(() => api<Journey>(`/patients/${id}/journey`).then(setJ), [api, id]);
  const act = async (f: () => Promise<unknown>) => { setBusy(true); setError(""); try { await f(); } catch (e) { setError((e as Error).message); } setBusy(false); };
  useEffect(() => { act(load); }, [load]);
  if (!j) return <p role="status">{error || "Loading timeline…"}</p>;
  const flagged = new Set([...j.warnings.map(w => w.record_id), ...j.events.filter(e => e.status === "rejected").map(e => e.record_id)]);
  const groups = Object.values(j.events.reduce<Record<string, Ev[]>>((g, e) => { (g[`${e.instrument} ${e.version}`] ??= []).push(e); return g; }, {}));
  const review = (rid: number, decision: string) => act(async () => {
    await api(`/patients/${id}/assessments/${rid}/reviews`, { decision, reason });
    setOpen(undefined); setReason(""); setRun(undefined); await load();
  });
  return (
    <div className="space-y-6 min-w-0">
      <h2>{j.patient}{j.synthetic && ""}</h2>
      <button disabled={busy} onClick={() => act(async () => {
        const r = await api<{ filename: string; markdown: string }>(`/patients/${id}/report`);
        const link = document.createElement("a");
        link.href = URL.createObjectURL(new Blob([r.markdown], { type: "text/markdown" }));
        link.download = r.filename; link.click(); setTimeout(() => URL.revokeObjectURL(link.href), 1000);
      })}>Download report</button>
      {error && <p role="alert" style={{ color: "var(--gold)" }}>{error}</p>}
      <section className="grid gap-4 md:grid-cols-2">{groups.map(g => <Trend key={g[0].record_id} events={g} flagged={flagged} />)}</section>
      <section>
        <h2 id="insights">Change over time</h2>
        {j.changes.length === 0 && <p>Not enough comparable records.</p>}
        {j.changes.map(c => <p key={c.instrument + c.version}>{c.instrument} {c.version}: {c.direction} ({c.delta > 0 ? "+" : ""}{c.delta} over {c.days} days)</p>)}
      </section>
      <section><ScanPanel id={id} api={api} /></section>
      <ResearchEstimate id={id} api={api} />
      <Search id={id} api={api} />
      <Consents id={id} api={api} />
      <History id={id} api={api} />
      <Documents id={id} api={api} onAccept={async () => { setRun(undefined); await load(); }} />
      <section>
        <h2>Agent run</h2>
        <select aria-label="Operation" value={op} onChange={e => setOp(e.target.value)}>{["summary", "cognitive", "functional", "validate", "auto", "imaging"].map(o => <option key={o}>{o}</option>)}</select>{" "}
        <button disabled={busy} onClick={() => act(async () => setRun(await api<Run>(`/patients/${id}/agent-runs`, { operation: op, goal })))}>Run agents</button>
        {op === "auto" && <input className="mt-2 block w-full" aria-label="Request for the supervisor" placeholder="e.g. How has memory changed? (no patient details)" maxLength={300} value={goal} onChange={e => setGoal(e.target.value)} />}
        {run && <><p>Result: {words(run.status)}</p><ol>{run.events.map((e, i) => <li key={i}>{e.agent}: {words(e.tool)}, {e.status} in {e.duration_ms} ms, attempts {e.attempts}, {e.evidence.length} source records</li>)}</ol></>}
      </section>
      <section className="overflow-x-auto">
        <h2>Records</h2>
        <table className="w-full text-sm">
          <thead><tr><th>Date</th><th>Instrument</th><th>Score</th><th>Status</th><th>Review</th></tr></thead>
          <tbody>{j.events.map(e => (
            <tr key={e.record_id}>
              <td>{dmy(e.date)}</td><td title={e.source}>{e.instrument} {e.version}</td><td>{e.score}</td>
              <td>{[words(e.status), ...j.warnings.filter(w => w.record_id === e.record_id).map(w => words(w.type))].join(", ")}</td>
              <td>{open !== e.record_id ? <button onClick={() => { setOpen(e.record_id); setReason(""); }}>Review</button> : (
                <span className="flex flex-wrap gap-1">
                  <input aria-label="Reason" placeholder="Reason (5+ characters)" value={reason} onChange={x => setReason(x.target.value)} />
                  {["confirm", "reject"].map(d => <button key={d} disabled={busy || reason.length < 5} onClick={() => review(e.record_id, d)}>{d === "confirm" ? "Confirm" : "Reject"}</button>)}
                  <button onClick={() => setOpen(undefined)}>Cancel</button>
                </span>)}</td>
            </tr>))}</tbody>
        </table>
      </section>
    </div>
  );
}

type Passage = { source_id: number; title: string; reference: string; first_line: number; last_line: number; text: string };

function Library({ api }: { api: Api }) {
  const [hits, setHits] = useState<Passage[]>(), [note, setNote] = useState(""), [busy, setBusy] = useState(false);
  const act = async (f: () => Promise<unknown>) => { setBusy(true); setNote(""); try { await f(); } catch (e) { setNote((e as Error).message); } setBusy(false); };
  return (
    <div className="min-w-0 space-y-6">
      <h2>Research library</h2>
      <form className="flex flex-wrap gap-2" onSubmit={e => { e.preventDefault(); const q = String(new FormData(e.currentTarget).get("q"));
        setHits(undefined); act(async () => setHits((await api<{ results: Passage[] }>(`/library/search?q=${encodeURIComponent(q)}`)).results)); }}>
        <input name="q" aria-label="Library search words" minLength={2} maxLength={200} required />
        <button disabled={busy}>Search library</button>
      </form>
      {hits?.length === 0 && <p>No matching passages.</p>}
      {hits?.map(h => <p key={`${h.source_id}-${h.first_line}`}>“{h.text}” ({h.title}, lines {h.first_line} to {h.last_line}. {h.reference}){" "}
        <button disabled={busy} onClick={() => { if (window.confirm(`Remove “${h.title}” from the library?`)) act(async () => {
          const res = await api(`/library/${h.source_id}`, undefined, "DELETE"); setHits(undefined); setNote("Source removed."); return res; }); }}>Remove source</button></p>)}
      <form className="flex flex-col items-start gap-2" onSubmit={e => { e.preventDefault(); const form = e.currentTarget;
        act(async () => { await api("/library", new FormData(form)); form.reset(); setNote("Source added."); }); }}>
        <h2>Add a source</h2>
        <input name="title" aria-label="Title" placeholder="Title" minLength={3} maxLength={200} required />
        <input name="reference" aria-label="Citation or link" placeholder="Citation or link" minLength={5} maxLength={300} required />
        <input name="permission" aria-label="Permission to use" placeholder="Licence or permission to use" minLength={3} maxLength={200} required />
        <input name="file" type="file" accept=".txt,.pdf,.docx,.png,.jpg,.jpeg" aria-label="Source file" required />
        <button disabled={busy}>Add source</button>
      </form>
      <p role="status">{note}</p>
    </div>
  );
}

function App() {
  const [token, setToken] = useState(""), [error, setError] = useState(""), [page, setPage] = useState(1), [find, setFind] = useState(""), [sel, setSel] = useState<number>();
  const [last, setLast] = useState<number>(), [who, setWho] = useState(""), [bell, setBell] = useState<{ id: number; code: string }[]>();
  const [list, setList] = useState<{ total: number; items: { id: number; code: string }[] }>();
  const api = useCallback(async <T,>(path: string, body?: unknown, method?: string): Promise<T> => {
    const res = await fetch(`/api/v1${path}`, { method: method ?? (body ? "POST" : "GET"), body: body instanceof FormData ? body : body ? JSON.stringify(body) : undefined,
      headers: { ...(!(body instanceof FormData) && { "Content-Type": "application/json" }), ...(token && { Authorization: `Bearer ${token}` }) } });
    if (res.status === 401 && token) { setToken(""); setSel(undefined); setList(undefined); }
    if (!res.ok) { const d = (await res.json().catch(() => ({}))).detail; throw new Error(typeof d === "string" ? d : `Request failed (${res.status})`); }
    return res.status === 204 ? (undefined as T) : res.json();
  }, [token]);
  useEffect(() => { if (token) api<NonNullable<typeof list>>(`/patients?page=${page}&q=${encodeURIComponent(find)}`).then(setList).catch(e => setError(e.message)); }, [api, token, page, find]);
  if (!token) return <Login api={api} onSignedIn={(t, name) => { setWho(name); setError(""); setToken(t); }} />;
  const pages = Math.max(1, Math.ceil((list?.total ?? 0) / 20));
  return (
    <main className="mx-auto grid max-w-[100rem] grid-cols-1 gap-6 p-4 md:grid-cols-[15rem_minmax(0,1fr)]">
      <nav aria-label="Patients">
        <p className="text-4xl" aria-hidden>🧠</p>
        <h1>Alzheimer’s Patient Journey Intelligence</h1>
        <p className="mute mb-3 text-sm">An Agentic AI Framework for Longitudinal Analysis</p>
        <button className="mb-1 w-full" aria-current={sel === undefined} onClick={() => setSel(undefined)}>🏠 Dashboard</button>
        <button className="mb-1 w-full" aria-current={sel === 0} onClick={() => setSel(0)}>🧊 3D Brain Viewer</button>
        <button className="mb-3 w-full" aria-current={sel === -1} onClick={() => setSel(-1)}>📖 Research Hub</button>
        <button className="mb-1 w-full" disabled={!last} aria-current={!!sel && sel > 0} onClick={() => setSel(last)}>👤 Patient Analysis</button>
        <button className="mb-1 w-full" disabled={!last} onClick={() => { setSel(last); setTimeout(() => document.getElementById("insights")?.scrollIntoView(), 600); }}>📈 Longitudinal Insights</button>
        <button className="mb-3 w-full" aria-current={sel === -2} onClick={() => setSel(-2)}>⚙️ Settings</button>
        <h2>Patients</h2>
        {error && <p role="alert">{error}</p>}
        <input className="mb-1 w-full" type="search" aria-label="Find patient" placeholder="Find by code" maxLength={20} value={find} onChange={e => { setFind(e.target.value); setPage(1); }} />
        {list?.total === 0 && <p>{find ? "No matching patients." : "No patients are assigned to you."}</p>}
        <ul className="grid grid-cols-3 gap-x-2 md:block">{list?.items.map(p => <li key={p.id}><button className="my-0.5 w-full" aria-current={sel === p.id} style={sel === p.id ? { borderColor: "var(--teal)" } : undefined} onClick={() => { setSel(p.id); setLast(p.id); }}>{p.code}</button></li>)}</ul>
        <button disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button> <button disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</button>
        <p>Page {page} of {pages}</p>
        <button onClick={() => { setToken(""); setSel(undefined); setList(undefined); }}>Sign out</button>
      </nav>
      <div className="min-w-0 space-y-3">
        <div className="flex flex-wrap items-center justify-end gap-2">
          <button aria-label="Notifications" onClick={async () => setBell(bell ? undefined : (await api<{ review_queue: { id: number; code: string }[] }>("/dashboard")).review_queue)}>🔔</button>
          <button onClick={() => setSel(-2)}>👤 {who}</button>
        </div>
        {bell && <div className="card">{bell.length === 0 && <p>Nothing to review.</p>}{bell.map(p => <button key={p.id} className="mr-2 mb-1" onClick={() => { setSel(p.id); setLast(p.id); setBell(undefined); }}>Review {p.code}</button>)}</div>}
        {sel === -2 ? <div className="card max-w-sm space-y-2"><h2>Settings</h2><p>Signed in as {who}. Version 1.1.</p><p className="mute text-sm">About: research software, not a diagnostic tool.</p>
        <details open><summary>Change password</summary>
          <form className="space-y-1" onSubmit={async e => { e.preventDefault(); const form = e.currentTarget; setError("");
            try { await api("/auth/password", Object.fromEntries(new FormData(form))); form.reset(); setError("Password changed."); } catch (x) { setError((x as Error).message); } }}>
            <input name="current" type="password" aria-label="Current password" placeholder="Current" required />
            <input name="new" type="password" aria-label="New password" placeholder="New (12+)" minLength={12} required />
            <button>Change</button>
          </form>
        </details>
</div> : sel === -1 ? <Library api={api} /> : sel === 0 ? <Suspense fallback={<p role="status">Loading viewer…</p>}><Brain /></Suspense> : sel ? <Patient key={sel} id={sel} api={api} /> : <Dashboard api={api} open={setSel} onPick={setLast} />}
        <p className="mute text-sm">● Signed in</p>
      </div>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
