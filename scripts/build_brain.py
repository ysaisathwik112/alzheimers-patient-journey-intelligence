"""Build the GENERIC glass cortex (fsaverage5, shipped inside nilearn) with a SCHEMATIC hippocampus.
pip install -r scripts/requirements.txt; pip install --no-deps nilearn==0.14.1
Check the FreeSurfer licence terms before redistributing the output."""
import importlib.util
from pathlib import Path
import nibabel, numpy as np, trimesh
from scipy import ndimage
from skimage import measure

src = Path(importlib.util.find_spec("nilearn").origin).parent / "datasets/data/fsaverage5"
to_gltf = lambda v: np.column_stack([v[:, 0], v[:, 2], -v[:, 1]]) / 1000  # RAS mm to glTF Y-up metres
data = {}
for side in ("left", "right"):
    g = nibabel.load(src / f"pial_{side}.gii.gz")
    data[side] = (to_gltf(g.darrays[0].data), g.darrays[1].data)
points = np.vstack([v for v, _ in data.values()])
center = (points.min(0) + points.max(0)) / 2
scene = trimesh.Scene()
TISSUE = np.array([160, 100, 90])  # linear RGB of pinkish grey tissue

def add(mesh, name, shade, color=TISSUE):
    mesh.vertex_normals
    rgb = np.clip(np.outer(shade, color), 0, 255).astype(np.uint8)
    mesh.visual = trimesh.visual.ColorVisuals(mesh, vertex_colors=np.column_stack([rgb, np.full(len(rgb), 255)]))
    scene.add_geometry(mesh, node_name=name, geom_name=name)

for side, (v, f) in data.items():
    depth = nibabel.load(src / f"sulc_{side}.gii.gz").darrays[0].data
    shade = 1.15 - 0.75 * np.clip((depth - np.percentile(depth, 25)) / (np.ptp(np.percentile(depth, [25, 95])) + 1e-6), 0, 1)
    add(trimesh.Trimesh(v - center, f, process=False), side, shade)

# Cerebellum and brainstem: template tissue outside the cortical surfaces, low in the head
template = nibabel.load(src.parent / "mni_icbm152_t1_tal_nlin_sym_09a_converted.nii.gz")
volume, affine = template.get_fdata(), template.affine
inverse = np.linalg.inv(affine)
cortex = np.zeros(volume.shape, bool)
for side in ("left", "right"):
    g = nibabel.load(src / f"pial_{side}.gii.gz")
    surface = trimesh.Trimesh(g.darrays[0].data, g.darrays[1].data, process=False)
    sample, _ = trimesh.sample.sample_surface(surface, 600000, seed=1)
    ijk = np.round(nibabel.affines.apply_affine(inverse, sample)).astype(int)
    half = np.zeros(volume.shape, bool)
    half[tuple(np.clip(ijk, 0, np.array(volume.shape) - 1).T)] = True
    cortex |= ndimage.binary_fill_holes(ndimage.binary_closing(half, iterations=3))
world = nibabel.affines.apply_affine(affine, np.indices(volume.shape).reshape(3, -1).T).reshape(*volume.shape, 3)
ellipsoid = sum(((world[..., i] - c) / r) ** 2 for i, (c, r) in enumerate(((0, 56), (-63, 34), (-39, 27)))) < 1
rest = (volume > 0.2 * volume.max()) & ~ndimage.binary_dilation(cortex, iterations=1) & ellipsoid
rest = ndimage.binary_opening(rest, iterations=1)
labels, count = ndimage.label(rest)
rest = labels == 1 + np.argmax(ndimage.sum(rest, labels, range(1, count + 1)))
verts, faces, _, _ = measure.marching_cubes(ndimage.gaussian_filter(rest.astype(float), 0.8), 0.45)
stem = trimesh.Trimesh(nibabel.affines.apply_affine(affine, verts), faces)
trimesh.smoothing.filter_taubin(stem, iterations=8)
stem = stem.simplify_quadric_decimation(face_count=30000) if len(stem.faces) > 30000 else stem
inward = stem.vertices - stem.vertex_normals * 1.0
value = ndimage.map_coordinates(volume, nibabel.affines.apply_affine(inverse, inward).T, order=1)
low, high = np.percentile(value, [5, 95])
folia = np.sin((stem.vertices[:, 2] + 0.25 * stem.vertices[:, 1]) * 2 * np.pi / 3.6)  # fine horizontal folds
stem.vertices = stem.vertices + stem.vertex_normals * (0.4 * folia)[:, None]
shade = (0.5 + 0.45 * np.clip((value - low) / (high - low), 0, 1)) * (1 + 0.12 * folia)
stem.vertices = to_gltf(stem.vertices) - center
stem.fix_normals()
add(stem, "stem", shade)

# Brainstem MODELLED as a smooth loft (midbrain, pons, medulla); the template truncates it
path = np.array([[-18, -8, 9], [-23, -18, 10], [-24, -30, 14], [-30, -42, 11], [-37, -54, 8.5], [-42, -66, 7], [-45, -76, 6]], float)
t = np.linspace(0, len(path) - 1, 60)
y, z, radius = (np.interp(t, np.arange(len(path)), path[:, i]) for i in range(3))
angle = np.linspace(0, 2 * np.pi, 40, endpoint=False)
ring = np.stack([np.outer(radius, np.cos(angle)), y[:, None] + np.outer(radius, np.sin(angle)), np.repeat(z[:, None], 40, 1)], axis=2).reshape(-1, 3)
quads = [(i * 40 + j, i * 40 + (j + 1) % 40, (i + 1) * 40 + j, (i + 1) * 40 + (j + 1) % 40) for i in range(59) for j in range(40)]
faces = [f for a0, b0, c0, d0 in quads for f in ((a0, c0, b0), (b0, c0, d0))]
tip = len(ring)
faces += [(tip - 40 + j, tip, tip - 40 + (j + 1) % 40) for j in range(40)]
ring = np.vstack([ring, [0, y[-1], z[-1] - 4]])
lofted = trimesh.Trimesh(to_gltf(ring) - center, faces)
lofted.fix_normals()
add(lofted, "brainstem", np.full(len(ring), 1.05))

# STYLISED hippocampus, shaped to match the project artwork. NOT anatomically accurate or segmented.
from scipy.interpolate import CubicSpline
PATH = np.array([[30, 8, 14], [30, -8, 19], [30, -23, 20], [30, -37, 5], [30, -49, -8], [30, -61, -17]], float)

def ribbon(side_sign, swell, steps=90, sides=28):
    t = np.linspace(0, 1, steps)
    line = CubicSpline(np.linspace(0, 1, len(PATH)), PATH * [side_sign, 1, 1])(t)
    line[:, 2] += 1.6 * np.sin(t * 17)
    radius = np.interp(t, np.linspace(0, 1, 6), [6.5, 6, 9, 7.5, 9, 12]) * swell * np.sin(np.pi * (0.04 + 0.92 * t)) ** 0.3
    line = to_gltf(line) - center
    verts = []
    for i in range(steps):
        d = line[min(i + 1, steps - 1)] - line[max(i - 1, 0)]
        d /= np.linalg.norm(d)
        u = np.cross(d, [1.0, 0, 0]); u /= np.linalg.norm(u)
        w = np.cross(d, u)
        ang = np.linspace(0, 2 * np.pi, sides, endpoint=False)
        r = radius[i] / 1000 * (1 + 0.16 * np.sin(3 * ang + 23 * t[i]))
        verts.extend(line[i] + r[:, None] * (np.cos(ang)[:, None] * u + np.sin(ang)[:, None] * w))
    faces = []
    for i in range(steps - 1):
        for j in range(sides):
            p, q = i * sides + j, i * sides + (j + 1) % sides
            faces += [[p, q, p + sides], [q, q + sides, p + sides]]
    for start, ring, flip in ((0, 0, True), (steps - 1, (steps - 1) * sides, False)):
        tip = len(verts)
        verts.append(line[start])
        for j in range(sides):
            face = [tip, ring + j, ring + (j + 1) % sides]
            faces.append(face if flip else face[::-1])
    mesh = trimesh.Trimesh(np.array(verts), faces, process=False)
    if mesh.volume < 0:
        mesh.invert()
    return mesh

for side, x in (("left", -1), ("right", 1)):
    tube = ribbon(x, 1.0)
    add(tube, f"hippocampus_{side}", np.ones(len(tube.vertices)), np.array([255, 140, 30]))

def matte(tree):
    tree["materials"] = [{"pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 0.6}, "doubleSided": True}]
    for mesh in tree["meshes"]:
        for primitive in mesh["primitives"]:
            primitive["material"] = 0

out = Path(__file__).resolve().parents[1] / "frontend/public/brain_reference.glb"
out.parent.mkdir(exist_ok=True)
out.write_bytes(scene.export(file_type="glb", include_normals=True, tree_postprocessor=matte))
print(sorted(trimesh.load(out).geometry), out.stat().st_size, "bytes")

# Glass copy for AR. AR viewers cannot run the on-screen shader, so this is an approximation.
for name, mesh in scene.geometry.items():
    if not name.startswith("hippocampus"):
        colors = np.array(mesh.visual.vertex_colors)
        colors[:, :3] = np.clip(np.outer((colors[:, 0] / TISSUE[0]) ** 2, [95, 100, 140]), 0, 255)
        mesh.visual.vertex_colors = colors
for side, x in (("left", -1), ("right", 1)):
    halo = ribbon(x, 1.55)
    add(halo, f"halo_{side}", np.ones(len(halo.vertices)), np.array([255, 120, 20]))

def glassy(tree):
    def material(alpha, glow, blend, base=(1, 1, 1)):
        return {"pbrMetallicRoughness": {"baseColorFactor": [*base, alpha], "metallicFactor": 0.1, "roughnessFactor": 0.25},
                "emissiveFactor": glow, "alphaMode": "BLEND" if blend else "OPAQUE", "doubleSided": not blend}
    tree["materials"] = [material(0.38, [0.02, 0.025, 0.06], True), material(1, [0.9, 0.22, 0.0], False, (0.08, 0.02, 0.0)),
                         material(0.2, [0.9, 0.3, 0.02], True)]
    for mesh in tree["meshes"]:
        kind = 1 if mesh["name"].startswith("hippocampus") else 2 if mesh["name"].startswith("halo") else 0
        for primitive in mesh["primitives"]:
            primitive["material"] = kind

out.with_name("brain_ar.glb").write_bytes(scene.export(file_type="glb", include_normals=True, tree_postprocessor=glassy))
