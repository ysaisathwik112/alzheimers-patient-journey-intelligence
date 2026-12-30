import { useEffect, useRef, useState } from "react";
import type { ModelViewerElement } from "@google/model-viewer";

export default function BrainAR() {
  const host = useRef<HTMLDivElement>(null);
  const [status, setStatus] = useState("Checking AR support…");
  useEffect(() => {
    let cancelled = false;
    fetch("/brain_reference.glb", { method: "HEAD" }).then(r => {
      if (!r.ok || r.headers.get("content-type")?.includes("html")) throw new Error("missing");
      return import("@google/model-viewer");
    }).then(() => {
      if (cancelled || !host.current) return;
      const viewer = document.createElement("model-viewer") as ModelViewerElement;
      Object.entries({ src: "/brain_ar.glb", alt: "Reference brain", ar: "",
        "ar-modes": "webxr scene-viewer quick-look", "camera-controls": "", exposure: "1", "camera-orbit": "-90deg 82deg auto", "touch-action": "pan-y" })
        .forEach(([k, v]) => viewer.setAttribute(k, v));
      viewer.style.cssText = "width:100%;height:50vh;background:radial-gradient(circle,#232a63,#0b0d1a 70%)";
      const button = document.createElement("button");
      button.slot = "ar-button";
      button.textContent = "View in your space";
      button.style.cssText = "position:absolute;bottom:8px;left:8px";
      viewer.append(button);
      viewer.addEventListener("load", () => setStatus(viewer.canActivateAR ? "AR is available on this device."
        : "AR is not available in this browser. The 3D view still works."));
      viewer.addEventListener("error", () => setStatus("The model could not be loaded."));
      host.current.replaceChildren(viewer);
    }).catch(() => setStatus("AR is unavailable: the model or viewer could not be loaded."));
    return () => { cancelled = true; host.current?.replaceChildren(); };
  }, []);
  return (
    <div className="card">
      <h2>Augmented reality</h2>
      <p role="status">{status}</p>
      <div ref={host} />
      <p className="text-sm">Reference brain for education.</p>
    </div>
  );
}
