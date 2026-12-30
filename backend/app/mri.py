"""NIfTI and DICOM intake, header and intensity checks, mid-slice previews. No segmentation or measurements."""
import base64, gzip, hashlib, io, json, os
from datetime import date
from pathlib import Path
import nibabel as nib
import numpy as np
from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile
from PIL import Image
from sqlalchemy import select
from .dicom import series_to_nifti
from . import vault
from .models import Scan

MAX_UPLOAD, MAX_RAW, MAX_VOXELS = 50_000_000, 200_000_000, 30_000_000

def store() -> Path:
    path = Path(os.getenv("MRI_STORAGE_DIR", "./mri_store"))
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return path

def load_volume(data: bytes):
    if data[:2] == b"\x1f\x8b":
        data = gzip.GzipFile(fileobj=io.BytesIO(data)).read(MAX_RAW + 1)  # bounded: guards against gzip bombs
    if len(data) > MAX_RAW:
        raise ValueError("Uncompressed file is too large")
    img = nib.Nifti1Image.from_bytes(data)
    if len(img.shape) != 3 or min(img.shape) < 8 or np.prod(img.shape, dtype=np.int64) > MAX_VOXELS:
        raise ValueError("Expected one 3D volume, at least 8 voxels per side and at most 30 million voxels")
    zooms = [float(z) for z in img.header.get_zooms()[:3]]
    if not all(np.isfinite(z) and 0 < z <= 10 for z in zooms) or not np.isfinite(img.affine).all() \
            or abs(np.linalg.det(img.affine[:3, :3])) < 1e-6:
        raise ValueError("Invalid voxel spacing or orientation")
    values = img.get_fdata(dtype=np.float32)
    if not np.isfinite(values).all() or values.min() == values.max():
        raise ValueError("Image has non-finite or constant intensities")
    return img, values, zooms

def image_kind(data: bytes) -> str | None:
    if data.startswith(b"%PDF"):
        return "pdf"
    return "image" if data.startswith((b"\xff\xd8\xff", b"\x89PNG")) else None

def flat_images(data: bytes) -> tuple[dict, list[int]]:
    """JPG, PNG or PDF pages as clean PNGs (metadata dropped). These are pictures, not volumes."""
    if image_kind(data) == "pdf":
        import pypdfium2
        pdf = pypdfium2.PdfDocument(data)
        if len(pdf) > 8:
            raise ValueError("PDF has more than 8 pages")
        pictures = []
        for page in pdf:
            w, h = page.get_size()
            pictures.append(page.render(scale=min(2, 1200 / max(w, h))).to_pil())
    else:
        picture = Image.open(io.BytesIO(data))
        if picture.width * picture.height > MAX_VOXELS:
            raise ValueError("Image is too large")
        pictures = [picture]
    out, size = {}, []
    for n, picture in enumerate(pictures, 1):
        picture = picture.convert("L")
        picture.thumbnail((1200, 1200))
        png = io.BytesIO()
        picture.save(png, "PNG")
        out[f"image {n}"], size = base64.b64encode(png.getvalue()).decode(), [picture.width, picture.height]
    return out, size

def report_text(data: bytes) -> dict:
    """Text layer of a PDF report, kept with the pages for analysis."""
    if image_kind(data) != "pdf":
        return {}
    from pypdf import PdfReader
    text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages).strip()
    return {"_text": text[:20000]} if text else {}

def quality(img, zooms) -> dict:
    warnings = []
    if not (img.header["qform_code"] or img.header["sform_code"]):
        warnings.append("Orientation is not declared in the header")
    if max(zooms) > 3:
        warnings.append("Voxel spacing above 3 mm")
    # free-text header fields are deliberately not copied: they can hold identifiers
    return {"shape": list(img.shape), "spacing_mm": [round(z, 3) for z in zooms],
            "orientation": "".join(nib.aff2axcodes(img.affine)), "warnings": warnings}

def previews(data: bytes) -> dict:
    img = load_volume(data)[0]
    canon = nib.as_closest_canonical(img)
    values, zooms = canon.get_fdata(dtype=np.float32), canon.header.get_zooms()[:3]
    lo, hi = np.percentile(values, [1, 99])
    out = {}
    for axis, name in enumerate(("sagittal", "coronal", "axial")):
        plane = np.rot90(values.take(values.shape[axis] // 2, axis=axis))
        pixels = (np.clip((plane - lo) / (hi - lo or 1), 0, 1) * 255).astype(np.uint8)
        a, b = [float(z) for i, z in enumerate(zooms) if i != axis]
        scale = 256 / max(plane.shape[1] * a, plane.shape[0] * b)
        size = (max(1, round(plane.shape[1] * a * scale)), max(1, round(plane.shape[0] * b * scale)))
        png = io.BytesIO()
        Image.fromarray(pixels).resize(size).save(png, "PNG")
        out[name] = base64.b64encode(png.getvalue()).decode()
    return out

def view(s: Scan) -> dict:
    return {"id": s.id, "scan_date": s.scan_date.isoformat(), **s.qc}

def build_mri_router(db, current_user, require_patient) -> APIRouter:
    router = APIRouter(prefix="/api/v1/patients/{pid}/scans")

    def save(s, uid, pid, scan_date, data):
        digest = hashlib.sha256(data).hexdigest()
        if s.scalar(select(Scan.id).where(Scan.patient_id == pid, Scan.sha256 == digest)):
            raise HTTPException(409, "This scan was already uploaded")
        if image_kind(data):
            try:
                pictures, size = flat_images(data)
            except ValueError as e:
                raise HTTPException(422, str(e))
            except Exception:
                raise HTTPException(422, "Could not read this image or PDF")
            vault.save(store() / digest, json.dumps({**pictures, **report_text(data)}).encode())
            scan = Scan(patient_id=pid, user_id=uid, scan_date=scan_date, sha256=digest, qc={
                "kind": "image", "shape": size, "spacing_mm": [], "orientation": "2D",
                "warnings": [f"{len(pictures)} flat image(s): no voxel spacing, orientation or measurements"]})
            s.add(scan); s.commit()
            return view(scan)
        try:
            img, _, zooms = load_volume(data)
        except ValueError as e:
            raise HTTPException(422, str(e))
        except Exception:
            raise HTTPException(422, "Use NIfTI, JPG, PNG or PDF")
        vault.save(store() / digest, data)
        scan = Scan(patient_id=pid, user_id=uid, scan_date=scan_date, sha256=digest, qc=quality(img, zooms))
        s.add(scan); s.commit()
        return view(scan)

    @router.post("", status_code=201)
    def upload(pid: int, file: UploadFile, scan_date: date = Form(), uid=Depends(current_user), s=Depends(db)):
        require_patient(s, uid, pid, "upload_scan")
        data = file.file.read(MAX_UPLOAD + 1)
        if len(data) > MAX_UPLOAD:
            raise HTTPException(413, "File is larger than 50 MB")
        if scan_date > date.today():
            raise HTTPException(422, "Scan date is in the future")
        return save(s, uid, pid, scan_date, data)

    @router.post("/dicom", status_code=201)
    def upload_dicom(pid: int, files: list[UploadFile], scan_date: date = Form(), uid=Depends(current_user), s=Depends(db)):
        require_patient(s, uid, pid, "upload_scan")
        if scan_date > date.today():
            raise HTTPException(422, "Scan date is in the future")
        if len(files) > 600:
            raise HTTPException(413, "More than 600 files")
        parts, total = [], 0
        for f in files:
            parts.append(f.file.read(MAX_UPLOAD + 1))
            total += len(parts[-1])
            if total > MAX_RAW:
                raise HTTPException(413, "Series is larger than 200 MB")
        try:
            data = series_to_nifti(parts, MAX_VOXELS)
        except ValueError as e:
            raise HTTPException(422, str(e))
        return save(s, uid, pid, scan_date, data)

    @router.get("")
    def scans(pid: int, uid=Depends(current_user), s=Depends(db)):
        require_patient(s, uid, pid, "list_scans")
        return [view(x) for x in s.scalars(select(Scan).where(Scan.patient_id == pid).order_by(Scan.scan_date))]

    @router.get("/{sid}/preview")
    def preview(pid: int, sid: int, uid=Depends(current_user), s=Depends(db)):
        require_patient(s, uid, pid, "view_scan")
        scan = s.get(Scan, sid)
        if not scan or scan.patient_id != pid or not (store() / scan.sha256).is_file():
            raise HTTPException(404, "Scan not found")
        data = vault.load(store() / scan.sha256)
        return {k: v for k, v in json.loads(data).items() if not k.startswith("_")} if scan.qc.get("kind") == "image" else previews(data)

    return router
