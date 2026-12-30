# Evaluation

**Synthetic data only.** These results test the pipeline and are not evidence about Alzheimer's disease.

Task: predict the next score (normalized, 0 worst to 1 best) from earlier visits. Patient-level 60/20/20 split; training targets before 2021-03-12, validation and test targets from that date. Examples: 1918 train, 617 validation, 656 test. Seed 42.

| Model | Validation MAE | Test MAE (95% CI, patient bootstrap) | Coverage of nominal 90% interval |
|---|---|---|---|
| Last value carried forward | 0.0626 | 0.0629 (0.056 to 0.070) | 91.6% |
| Ridge | 0.0631 | 0.0673 (0.063 to 0.072) | 84.9% |
| Random Forest | 0.0650 | 0.0691 (0.063 to 0.076) | 87.8% |
| XGBoost | 0.0660 | 0.0693 (0.063 to 0.077) | 87.5% |
| Mixed effects (random intercept) | 0.0588 | 0.0612 (0.057 to 0.066) | 88.1% |

- Selected on validation: Mixed effects (random intercept). Its test error minus last-value error is -0.0017 (95% CI -0.0076 to +0.0041, patient bootstrap). The interval includes zero, so no improvement is shown.
- The mixed-effects fit warned that an estimate may lie on the boundary.
- Ridge, Random Forest, XGBoost and mixed-effects intervals under-covered or should be read with care: split conformal assumes exchangeable examples.
- Ridge ablation (validation MAE with a feature group removed): last score 0.0895, trend 0.0685, history 0.0627, horizon 0.0626, instrument 0.0634.

Not done: clinical, MRI or multimodal experiments (no such data), clustering, sequence models, SHAP.

Reproduce:

    pip install -r backend/requirements.txt -r experiments/requirements.txt
    python experiments/train.py
    python -m pytest -q experiments

## User-supplied datasets (`experiments/kaggle.py`)
Run: `python experiments/kaggle.py FOLDER_WITH_ZIPS`. Full numbers: `experiments/kaggle_results.json`. Research only; not for diagnosis.

**Clinical table (2,149 rows; origin unverified).** 20% held-out test.

| Features | Test AUC |
|---|---|
| All | 0.941 |
| Assessments and symptoms only | 0.942 |
| Without assessments and symptoms | 0.518 (chance level) |

Performance rests entirely on assessments and symptoms, which may be part of how the label was assigned.

**OASIS tables.** Demented vs Nondemented at first visit, 136 subjects (Converted excluded), 10x5-fold CV, logistic regression. External check on 198 cross-sectional subjects aged 60+ with CDR (positive if CDR > 0).

| Features | CV AUC (SD) | External AUC |
|---|---|---|
| Demographics | 0.646 (0.099) | 0.594 |
| Demographics + MMSE | 0.878 (0.057) | 0.890 |
| Demographics + MRI measures | 0.725 (0.074) | 0.729 |
| Combined | 0.892 (0.047) | 0.895 |

Adding MRI measures to MMSE changed little. MMSE is related to how dementia is rated, so it is not independent of the label. Overlap of people between the two OASIS files was not checked. This is current-status classification, not forecasting.

**DICOM images.** 24 subjects (AD 10, MCI 10, NC 4), leave-one-subject-out. Balanced accuracy 0.333 from pixels (chance is 0.333) and 0.283 from acquisition settings. **No usable model.** No deep learning was attempted.

## Document score extraction (`experiments/extraction_eval.py`)
500 synthetic documents, seed 42, sentence styles written for this test. **Precision 0.528, recall 0.384** at these proportions.

- Always extracted: `DATE MMSE: n` and `MMSE score = n` with a date on the same line.
- Never extracted: prose ("the MMSE was n"), day/month/year dates, date on the previous line.
- **Wrongly extracted every time:** a relative's score and a care-goal score written in the supported format. A clinician must check each proposed score.

### Caution flags (`experiments/caution_eval.py`)
Lines that may describe a relative or a goal are flagged for the reviewer, not removed. On 16 lines worded after the rules were written (same author): **3 of 8** non-patient scores flagged, **2 of 8** real patient scores flagged wrongly. The rules were not adjusted afterwards. A missing flag does not mean a proposal is correct.
