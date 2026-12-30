# Model cards

Research only. None is validated for diagnosis, prognosis or care. Full numbers are in EVALUATION.md.

## OASIS logistic regression (used by the app, optional)
- **Task:** current demented vs non-demented status. **Inputs:** age, sex, SES, MMSE, eTIV, nWBV, ASF.
- **Training:** 136 subjects, about half demented.
- **Measured:** CV AUC 0.892 (SD 0.047); external AUC 0.895.
- **Limits:** MMSE is related to the label; probabilities are not calibrated to any real population; no subgroup or fairness analysis.

## Clinical table classifier (saved, not used by the app)
- **Measured:** test AUC 0.941; 0.518 without assessments and symptoms.
- **Limits:** data origin unverified.

## Synthetic next-score models (not saved)
- Compared Ridge, Random Forest, XGBoost and mixed effects with carrying the last score forward; see EVALUATION.md. The interval includes zero, so no improvement is shown.

## DICOM image model
- None: results were at chance.

## External language model
- Gemini, chosen by `GEMINI_MODEL`, for optional cited answers. Not tested against the live service.
