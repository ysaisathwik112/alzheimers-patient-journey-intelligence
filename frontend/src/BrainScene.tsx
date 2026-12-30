import { Canvas, useThree } from "@react-three/fiber";
import { OrbitControls, useGLTF } from "@react-three/drei";
import { Component, ReactNode, Suspense, useEffect, useMemo, useState } from "react";
import * as THREE from "three";

export const VIEWS: Record<string, [number, number, number]> = { Lateral: [-1, 0.06, 0], Right: [1, 0.05, 0], Front: [0, 0, -1], Back: [0, 0, 1], Top: [0, 1, 0.01], Bottom: [0, -1, 0.01], Medial: [1, 0, 0] };
export type Mode = "glass" | "natural" | "heatmap" | "affected";
export const NOTES: Record<Mode, string> = {
  natural: "Reference brain · tissue colours",
  glass: "Reference brain · hippocampus illustration",
  heatmap: "Reference heatmap · distance from the hippocampus",
  affected: "Education · hippocampus, a region often affected in Alzheimer’s",
};
const vertex = `attribute vec3 color; varying float s; varying vec3 n; varying vec3 v; varying vec3 p;
#include <clipping_planes_pars_vertex>
void main(){ vec4 mvPosition = modelViewMatrix*vec4(position,1.); n = normalize(normalMatrix*normal); v = -mvPosition.xyz; p = position; s = clamp(color.r/.63,0.,1.15);
gl_Position = projectionMatrix*mvPosition;
#include <clipping_planes_vertex>
}`;
const fragment = `uniform float folia; uniform float heat; uniform float strength; varying float s; varying vec3 n; varying vec3 v; varying vec3 p;
#include <clipping_planes_pars_fragment>
void main(){
#include <clipping_planes_fragment>
vec3 N = normalize(n); float rim = pow(1. - abs(dot(N, normalize(v))), 1.8);
float light = .3 + .7*max(dot(N, normalize(vec3(-.5,.75,.45))), 0.);
float fold = folia > .5 ? .9 + .9*pow(abs(sin(p.y*1500. + sin(p.x*160.)*2.)), 3.) : s*s;
vec3 c = mix(vec3(.025,.03,.065), vec3(.34,.36,.5), light*fold) + vec3(.78,.81,1.)*rim*(.35+.65*fold);
if (heat > .5) { float d = clamp(distance(vec3(abs(p.x),p.y,p.z), vec3(.027,-.025,.008))/.09, 0., 1.); c = clamp(abs(mod(d*3.96+vec3(0,4,2),6.)-3.)-1., 0., 1.) * (light*s + .25); }
gl_FragColor = vec4(c, (mix(.5,.95,rim) + heat*.3) * strength); }`;
const glowVertex = `uniform float grow; varying vec3 n; varying vec3 v; varying vec3 p;
void main(){ vec4 mv = modelViewMatrix*vec4(position + normal*grow,1.); n = normalize(normalMatrix*normal); v = -mv.xyz; p = position; gl_Position = projectionMatrix*mv; }`;
const glowFragment = `uniform vec3 edge; uniform vec3 core; uniform float level; uniform float soft; varying vec3 n; varying vec3 v; varying vec3 p;
void main(){ float f = abs(dot(normalize(n), normalize(v)));
float streak = .75 + .25*sin(p.y*900. + sin(p.z*500.)*3.);
vec3 c = mix(core, edge, pow(1.-f, 1.5));
float a = soft > .5 ? pow(f, 2.5) : mix(.55, 1., pow(1.-f, 2.))*streak;
gl_FragColor = vec4(c, a*level); }`;
/* core surface first, then two wider, fainter shells that read as a halo */
const SHELLS = [[0, 1, 0], [.003, .5, 1], [.009, .28, 1]];
const glowMaterial = (grow: number, level: number, soft: number, red: boolean) => new THREE.ShaderMaterial({
  vertexShader: glowVertex, fragmentShader: glowFragment, transparent: true, depthTest: false, depthWrite: false, blending: THREE.AdditiveBlending,
  uniforms: { grow: { value: grow }, level: { value: level }, soft: { value: soft },
    core: { value: new THREE.Color().setStyle(red ? "#c8102e" : "#ff8a12", THREE.LinearSRGBColorSpace) }, edge: { value: new THREE.Color().setStyle(red ? "#ff8a80" : "#fff0b0", THREE.LinearSRGBColorSpace) } } });

// Approximate label points on the template brain: [name, anchor, label position] in metres
const PARTS: [string, number[], number[]][] = [
  ["Frontal lobe", [-0.045, 0.02, -0.055], [-0.075, 0.07, -0.085]], ["Parietal lobe", [-0.04, 0.045, 0.03], [-0.07, 0.092, 0.03]],
  ["Temporal lobe", [-0.06, -0.028, -0.005], [-0.085, -0.048, -0.075]], ["Occipital lobe", [-0.028, -0.008, 0.075], [-0.06, 0.035, 0.115]],
  ["Hippocampus", [-0.03, 0.004, 0.006], [-0.085, 0.01, -0.105]], ["Cerebellum", [-0.035, -0.05, 0.05], [-0.06, -0.07, 0.11]],
  ["Brainstem", [0, -0.066, 0.015], [-0.03, -0.096, -0.035]]];

function Labels() {
  const items = useMemo(() => PARTS.map(([name, anchor, at]) => {
    const canvas = Object.assign(document.createElement("canvas"), { width: 320, height: 64 }), c = canvas.getContext("2d")!;
    c.fillStyle = "#0b0d1aee"; c.fillRect(0, 0, 320, 64); c.strokeStyle = "#a78bfa"; c.lineWidth = 4; c.strokeRect(0, 0, 320, 64);
    c.fillStyle = "#fff"; c.font = "600 32px sans-serif"; c.textAlign = "center"; c.textBaseline = "middle"; c.fillText(name, 160, 34);
    const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints([anchor, at].map(p => new THREE.Vector3(...p))),
      new THREE.LineBasicMaterial({ color: "#c4b5fd", depthTest: false, transparent: true }));
    line.renderOrder = 9;
    return { name, at: at as [number, number, number], line, map: new THREE.CanvasTexture(canvas) };
  }), []);
  return <>{items.map(i => <group key={i.name}><primitive object={i.line} />
    <sprite position={i.at} scale={[0.055, 0.011, 1]} renderOrder={10}><spriteMaterial map={i.map} depthTest={false} transparent /></sprite></group>)}</>;
}

type Props = { view: string; mode?: Mode; opacity?: number; cut?: number; right?: boolean; explore?: boolean };

function Model({ view, mode = "glass", opacity = 1, cut = 0, right = true, explore = false }: Props) {
  const { nodes } = useGLTF("/brain_reference.glb", false, false);
  const { camera, invalidate, size } = useThree();
  const plane = useMemo(() => new THREE.Plane(new THREE.Vector3(0, -1, 0)), []);
  plane.constant = 0.1 - cut * 0.2;
  const glass = useMemo(() => new THREE.ShaderMaterial({ vertexShader: vertex, fragmentShader: fragment, transparent: true, clipping: true, uniforms: { heat: { value: 0 }, strength: { value: 1 }, folia: { value: 0 } } }), []);
  const cerebellum = useMemo(() => glass.clone(), [glass]);
  cerebellum.uniforms.folia.value = 1; cerebellum.uniforms.strength.value = opacity; cerebellum.uniforms.heat.value = mode === "heatmap" ? 1 : 0;
  const tissue = useMemo(() => new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.65, side: THREE.DoubleSide }), []);
  glass.uniforms.heat.value = mode === "heatmap" ? 1 : 0;
  glass.uniforms.strength.value = opacity;
  glass.clippingPlanes = cerebellum.clippingPlanes = tissue.clippingPlanes = [plane];
  tissue.transparent = opacity < 1; tissue.opacity = opacity;
  useEffect(() => { camera.position.set(...VIEWS[view]).normalize().multiplyScalar(explore ? Math.max(0.43, 0.46 * size.height / size.width) : 0.33); camera.lookAt(0, 0, 0); invalidate(); }, [view, camera, invalidate, explore, size.height, size.width]);
  const showRight = right && view !== "Medial";
  const glows = useMemo(() => SHELLS.map(([grow, level, soft]) => glowMaterial(grow, level, soft, mode === "affected")), [mode]);
  return <>
    {explore && <Labels />}
    {mode === "natural" && <><ambientLight intensity={1.1} /><directionalLight position={[-1, 1, 0.5]} intensity={2.2} /><directionalLight position={[1, 0.2, -1]} intensity={1.2} /></>}
    {["left", "right", "stem", "brainstem"].map(name => {
      const part = nodes[name] as THREE.Mesh | undefined;
      return part && <mesh key={name} geometry={part.geometry} material={mode === "natural" ? tissue : name === "stem" ? cerebellum : glass} visible={name !== "right" || showRight} />;
    })}
    {(mode === "glass" || mode === "affected") && ["left", "right"].map(side => {
      const tube = nodes[`hippocampus_${side}`] as THREE.Mesh | undefined;
      const near = side === "left" ? camera.position.x <= 0.05 : camera.position.x >= -0.05;
      return tube && <group key={side} visible={side === "left" || showRight}>{glows.map((m, i) =>
        <mesh key={i} geometry={tube.geometry} material={m} renderOrder={2 + i} onBeforeRender={() => { m.uniforms.level.value = SHELLS[i][1] * opacity * (near ? 1 : .35); }} />)}</group>;
    })}
  </>;
}

class Fallback extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  render() { return this.state.failed ? <p className="p-3 text-sm">3D model unavailable. Run scripts/build_brain.py and rebuild.</p> : this.props.children; }
}

let found: Promise<boolean> | undefined;
const hasModel = () => found ??= fetch("/brain_reference.glb", { method: "HEAD" })
  .then(r => r.ok && !r.headers.get("content-type")?.includes("html")).catch(() => false);

export default function BrainScene({ still, spin, ...props }: Props & { still?: boolean; spin?: boolean }) {
  const [ready, setReady] = useState<boolean>();
  useEffect(() => { hasModel().then(setReady); }, []);
  if (ready === undefined) return <p className="p-3 text-sm">Loading 3D…</p>;
  if (!ready) return <p className="p-3 text-sm">3D model not generated. Run scripts/build_brain.py and rebuild.</p>;
  return <Fallback><Canvas frameloop={still ? "demand" : "always"} camera={{ fov: 36, near: 0.01 }} gl={{ localClippingEnabled: true }}>
    <Suspense fallback={null}><Model {...props} /></Suspense>
    {!still && <><OrbitControls autoRotate={spin} autoRotateSpeed={0.9} />{[[0.125, -0.02, 0.14], [0.135, -0.035, 0.1], [0.07, -0.095, 0]].map(([r, y, tilt]) => <mesh key={r} position={[0, y, 0]} rotation={[-Math.PI / 2 + tilt, 0, 0]}><ringGeometry args={[r, r + 0.0005, 128]} /><meshBasicMaterial color="#8f9bd6" transparent opacity={0.3} side={THREE.DoubleSide} /></mesh>)}</>}
  </Canvas></Fallback>;
}
