# Limitations

This platform is an experimental AI-assisted research and clinical-information analysis prototype. Its outputs may be incomplete or incorrect and must not be used as a diagnosis or as a replacement for qualified healthcare professionals.

- Seeded patients are synthetic and have assessments only.
- Scale definitions and analysis rules have had no clinical review.
- Document extraction is pattern matching on single lines. OCR is English only and tested only on clean generated text.
- The research library ships empty, matches keywords only, and does not check the permission text entered.
- The Gemini connection has never been run against the live service.
- Model results and caveats: EVALUATION.md. No deep learning.
- MRI: intake, preview and picture-quality checks only. No disease detection, segmentation, volumes or patient-specific 3D.
- The 3D brain is generic (average cortex, template cerebellum, modelled brainstem and hippocampus). AR is untested on devices.
- Uploaded JPG, PNG and PDF scans get picture-quality checks only, never a disease assessment.
- The container has not been built, and PostgreSQL is untested.
- Migrations are tested on SQLite only.
