import { dateField, dmy, iso } from "./dates";
import { useCallback, useEffect, useState } from "react";

type Api = <T>(path: string, body?: unknown) => Promise<T>;
type Scan = { id: number; scan_date: string; shape: number[]; spacing_mm: number[]; orientation: string; warnings: string[] };
type Result = { status: string; result: { scans: { scan_id: number; scan_date: string; images: number; metrics: Record<string, number>; flags: string[] }[]; records_examined: number; findings: unknown[]; disease_assessment: string } };

export default function ScanPanel({ id, api, onAdded }: { id: number; api: Api; onAdded?: () => void }) {
  const [list, setList] = useState<Scan[]>([]), [day, setDay] = useState(() => dmy(new Date().toLocaleDateString("en-CA"))), [images, setImages] = useState<Record<string, string>>();
  const [out, setOut] = useState<Result>(), [note, setNote] = useState(""), [busy, setBusy] = useState(false);
  const load = useCallback(() => api<Scan[]>(`/patients/${id}/scans`).then(setList), [api, id]);
  const act = async (f: () => Promise<unknown>) => { setBusy(true); try { await f(); } catch (e) { setNote((e as Error).message); } setBusy(false); };
  useEffect(() => { setImages(undefined); setOut(undefined); setNote(""); act(load); }, [load]);
  const show = async (sid: number) => setImages(await api<Record<string, string>>(`/patients/${id}/scans/${sid}/preview`));
  const picker = (label: string, text: string, accept: string) => (
    <label className="card block text-sm">{text}
      <input type="file" className="mt-1 block w-full" accept={accept} aria-label={label} disabled={busy || !/^\d{2}-\d{2}-\d{4}$/.test(day)} onChange={e => {
        const input = e.currentTarget, file = input.files?.[0];
        if (!file) return;
        const form = new FormData(); form.append("file", file); form.append("scan_date", iso(day));
        setNote("Uploading…"); setOut(undefined);
        act(async () => { const s = await api<Scan>(`/patients/${id}/scans`, form); await load(); await show(s.id); setOut(await api<Result>(`/patients/${id}/agent-runs`, { operation: "imaging" })); setNote("Scan added."); onAdded?.(); }).then(() => { input.value = ""; });
      }} /></label>);
  return (
    <div className="space-y-2">
      <h2>MRI scans</h2>
      <label>Scan date <input {...dateField} aria-label="Scan date" value={day} onChange={e => setDay(e.target.value)} /></label>
      {!/^\d{2}-\d{2}-\d{4}$/.test(day) && <p className="mute text-sm">Choose the scan date to enable uploading.</p>}
      <div className="grid gap-2 sm:grid-cols-2">
        {picker("Upload MRI", "📷 Image (JPG, JPEG, PNG)", "image/jpeg,image/png")}
        {picker("Upload PDF or volume", "📄 PDF or NIfTI", "application/pdf,.pdf,.nii,.gz")}
      </div>
      <label className="block text-sm">DICOM series (select all files){" "}
        <input type="file" multiple accept=".dcm" aria-label="Upload DICOM series" disabled={busy || !/^\d{2}-\d{2}-\d{4}$/.test(day)} onChange={e => {
          const input = e.currentTarget, files = [...(input.files ?? [])];
          if (!files.length) return;
          const form = new FormData(); files.forEach(f => form.append("files", f)); form.append("scan_date", iso(day));
          act(async () => { await api(`/patients/${id}/scans/dicom`, form); await load(); setNote("Scan added."); onAdded?.(); }).then(() => { input.value = ""; });
        }} /></label>
      <p role="status">{note}</p>
      {out && <div className="card space-y-1 text-sm">
        <p><strong>Analysis: {out.status.replaceAll("_", " ")}</strong></p>
        {out.result.scans.map((r: any) => <div key={r.scan_id}>
          <p><strong>{dmy(r.scan_date)} outcome:</strong> {dmy(r.outcome)}</p>
          {r.findings?.map((f: any, i: number) => <p key={i} className="mute">{f.finding}, {f.stated}: “{f.quote}”</p>)}
        </div>)}
        <p>Linked record: {out.result.records_examined} assessments, {out.result.findings.length} score trends.</p>
      </div>}
      {list.map(s => <p key={s.id} className="text-sm">{dmy(s.scan_date)}: {s.shape.join("×")}{s.spacing_mm.length ? ` voxels, ${s.spacing_mm.join("×")} mm` : " pixels"}, {s.orientation} <button disabled={busy} onClick={() => act(() => show(s.id))}>Preview</button></p>)}
      {images && <div className="flex flex-wrap gap-2">{Object.entries(images).map(([n, png]) => <img key={n} className="max-h-56" src={`data:image/png;base64,${png}`} alt={n} />)}</div>}
      <button className="primary" disabled={busy || !list.length} onClick={() => act(async () => setOut(await api<Result>(`/patients/${id}/agent-runs`, { operation: "imaging" })))}>Analyze scans</button>
    </div>
  );
}
