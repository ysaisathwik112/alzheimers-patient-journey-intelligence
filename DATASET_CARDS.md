# Dataset cards

No source data is stored in this project.

| Dataset | Content used | Provenance and terms | Main limits |
|---|---|---|---|
| Built-in synthetic (`seed.py`, seed 42) | 500 patients, 8,091 assessments | Invented by this project | No visits, documents, MRI or timeline tables; trajectories are not clinically realistic |
| Clinical table (user-supplied, Kaggle) | 2,149 rows, one per patient | Origin and licence not verified; check the Kaggle page | Label may depend on the assessments and symptoms |
| OASIS tables (user-supplied, Kaggle) | 136 subjects at first visit; 198 cross-sectional aged 60+ | OASIS, oasis-brains.org; review its data-use terms | Small; overlap between files not checked |
| DICOM images (user-supplied) | 24 subjects: AD 10, MCI 10, NC 4 | **Unknown.** Headers hold names, IDs and birth dates | Do not share; too small to model |

ADNI, NACC and PhysioNet are not integrated, and there are no dataset adapters.
