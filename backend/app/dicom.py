"""Convert one DICOM series to gzipped NIfTI. Only pixels and geometry are kept, so header identifiers are dropped."""
import gzip, io
import nibabel as nib
import numpy as np
import pydicom

def series_to_nifti(files: list[bytes], max_voxels: int) -> bytes:
    try:
        slices = [pydicom.dcmread(io.BytesIO(b)) for b in files]
        if len({str(d.SeriesInstanceUID) for d in slices}) != 1:
            raise ValueError("Files belong to more than one series")
        first = slices[0]
        iop = np.array(first.ImageOrientationPatient, float)
        spacing = np.array(first.PixelSpacing, float)
        for d in slices:
            if (d.Rows, d.Columns) != (first.Rows, first.Columns) or int(d.get("NumberOfFrames", 1)) != 1 \
                    or int(d.get("SamplesPerPixel", 1)) != 1 \
                    or not np.allclose(np.array(d.ImageOrientationPatient, float), iop, atol=1e-4) \
                    or not np.allclose(np.array(d.PixelSpacing, float), spacing):
                raise ValueError("Slices differ in size, orientation or spacing, or are not single greyscale frames")
        if first.Rows * first.Columns * len(slices) > max_voxels or len(slices) < 2:
            raise ValueError("Series is too large or has only one slice")
        normal = np.cross(iop[:3], iop[3:])
        slices.sort(key=lambda d: float(np.dot(np.array(d.ImagePositionPatient, float), normal)))
        positions = np.array([d.ImagePositionPatient for d in slices], float)
        steps = np.diff(positions, axis=0)
        step = steps.mean(axis=0)
        if np.linalg.norm(step) < 1e-3 or not np.allclose(steps, step, atol=0.05 * np.linalg.norm(step) + 0.01):
            raise ValueError("Slice spacing is uneven: a slice may be missing or repeated")
        volume = np.stack([d.pixel_array.astype(np.float32).T * float(d.get("RescaleSlope", 1))
                           + float(d.get("RescaleIntercept", 0)) for d in slices], axis=2)
    except ValueError:
        raise
    except Exception:
        raise ValueError("Not a readable DICOM image series")
    affine = np.eye(4)
    affine[:3, 0], affine[:3, 1] = iop[:3] * spacing[1], iop[3:] * spacing[0]
    affine[:3, 2], affine[:3, 3] = step, positions[0]
    affine = np.diag([-1, -1, 1, 1]) @ affine  # DICOM LPS to NIfTI RAS
    image = nib.Nifti1Image(volume, affine)
    image.set_qform(affine, code=1)
    image.set_sform(affine, code=1)
    return gzip.compress(image.to_bytes(), mtime=0)
