const ROWS = [["#ff3322", "Red", "Hippocampal area"], ["#ffee22", "Yellow", "Near, about 2 cm"], ["#22dd66", "Green", "About 4.5 cm"], ["#22ddee", "Cyan", "About 7 cm"], ["#2244ff", "Blue", "Farthest, 9 cm or more"]];
export default function HeatLegend() {
  return <ul className="card text-left text-xs" aria-label="Heatmap colours"><li className="mb-1 font-semibold">Distance from hippocampus</li>
    {ROWS.map(([c, n, t]) => <li key={n} className="flex items-center gap-2"><span className="h-3 w-3 rounded-sm" style={{ background: c }} />{n}: {t}</li>)}</ul>;
}
