import { useState } from "react";
import BrainScene, { Mode, NOTES, VIEWS } from "./BrainScene";
import BrainAR from "./BrainAR";
import HeatLegend from "./HeatLegend";
import { useFull } from "./useFull";

export default function Brain() {
  const [view, setView] = useState("Lateral"), [mode, setMode] = useState<Mode>("glass"), [spin, setSpin] = useState(false);
  const [opacity, setOpacity] = useState(1), [cut, setCut] = useState(0), [right, setRight] = useState(true), [key, setKey] = useState(0);
  const [full, setFull] = useFull(), [explore, setExplore] = useState(false);
  return (
    <div className="min-w-0 space-y-4">
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <div className="card min-w-0 space-y-2">
          <h2>3D Brain Model ({view} view)</h2>
          <div className="flex flex-wrap gap-2">
            {(["glass", "natural", "heatmap", "affected"] as Mode[]).map(m => <button key={m} className={m === mode ? "primary" : ""} onClick={() => setMode(m)}>{{ glass: "Glass", natural: "Natural", heatmap: "Heatmap", affected: "Affected regions" }[m]}</button>)}
            <button aria-pressed={spin} className={spin ? "primary" : ""} onClick={() => setSpin(!spin)}>Rotate</button>
            <button onClick={() => { setView("Lateral"); setMode("glass"); setOpacity(1); setCut(0); setRight(true); setSpin(false); setExplore(false); setKey(key + 1); }}>Reset</button>
            <button aria-pressed={explore} className={explore ? "primary" : ""} onClick={() => setExplore(!explore)}>Explore</button>
            <button onClick={() => setFull(true)}>Full screen</button>
          </div>
          <div className={full ? "stage fs" : "stage"}><BrainScene key={key} view={view} mode={mode} spin={spin} opacity={opacity} cut={cut} right={right} explore={explore} />
            {full && <div className="absolute left-2 top-2 flex gap-2"><button onClick={() => setFull(false)}>Exit full screen</button><button onClick={() => setExplore(!explore)}>{explore ? "Hide names" : "Show names"}</button></div>}
            {mode === "heatmap" && <div className="absolute bottom-2 right-2"><HeatLegend /></div>}</div>
          <p className="text-sm" style={{ color: "var(--gold)" }}>{NOTES[mode]}</p>
          <div className="flex flex-wrap gap-3 text-sm">
            <label><input type="checkbox" checked={right} onChange={() => setRight(!right)} /> right hemisphere</label>
            <label>Opacity <input type="range" min="0.2" max="1" step="0.05" value={opacity} onChange={e => setOpacity(+e.target.value)} /></label>
            <label>Cut from top <input type="range" min="0" max="1" step="0.01" value={cut} onChange={e => setCut(+e.target.value)} /></label>
          </div>
        </div>
        <div className="card min-w-0">
          <h2 className="mb-2">Standard views</h2>
          <div className="grid grid-cols-3 gap-2">{["Front", "Top", "Back", "Medial", "Bottom", "Right"].map(v =>
            <button key={v} className={v === view ? "primary" : ""} onClick={() => setView(v in VIEWS ? v : "Lateral")}>
              <span className="pointer-events-none block h-32"><BrainScene view={v} still /></span>{v} view
            </button>)}</div>
        </div>
      </div>
      <BrainAR />
    </div>
  );
}
