"""Train on three user-supplied archives. Usage: python kaggle.py FOLDER_WITH_ZIPS
Source data is read in memory and never copied into the project."""
import io, json, sys, zipfile
from collections import defaultdict
from pathlib import Path
import joblib, numpy as np, pandas as pd, pydicom, sklearn
from PIL import Image
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import LeaveOneOut, RepeatedStratifiedKFold, StratifiedKFold, cross_val_predict, cross_val_score, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

SEED = 42
OUT = Path(__file__).parent
logistic = lambda **kw: make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(max_iter=5000, **kw))
forest = lambda: make_pipeline(SimpleImputer(strategy="median"), RandomForestClassifier(300, min_samples_leaf=3, random_state=SEED))

def csv(folder, archive, name):
    with zipfile.ZipFile(folder / archive) as z:
        return pd.read_csv(z.open(name))

def scores(y, p):
    return {"auc": round(float(roc_auc_score(y, p)), 3), "balanced_accuracy": round(float(balanced_accuracy_score(y, p > 0.5)), 3),
            "brier": round(float(brier_score_loss(y, p)), 3)}

def clinical(folder):
    df = csv(folder, "Alzheimer_s_Disease_dataset.zip", "alzheimers_disease_data.csv")
    y, x = df.Diagnosis, df.drop(columns=["PatientID", "DoctorInCharge", "Diagnosis"])
    assessed = ["MMSE", "FunctionalAssessment", "ADL", "MemoryComplaints", "BehavioralProblems", "Confusion",
                "Disorientation", "PersonalityChanges", "DifficultyCompletingTasks", "Forgetfulness"]
    out = {}
    for label, cols in {"all_features": list(x), "without_assessments_and_symptoms": [c for c in x if c not in assessed],
                        "assessments_and_symptoms_only": assessed}.items():
        tr, te, ytr, yte = train_test_split(x[cols], y, test_size=0.2, stratify=y, random_state=SEED)
        models = {"logistic": logistic(), "random_forest": forest(),
                  "gradient_boosting": HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, random_state=SEED)}
        cv = {n: cross_val_score(m, tr, ytr, cv=StratifiedKFold(5, shuffle=True, random_state=SEED), scoring="roc_auc").mean()
              for n, m in models.items()}
        best = max(cv, key=cv.get)  # chosen without looking at the test set
        model = models[best].fit(tr, ytr)
        out[label] = {"model": best, "cv_auc": round(float(cv[best]), 3), "test_n": len(yte), **scores(yte, model.predict_proba(te)[:, 1])}
        if label == "all_features":
            joblib.dump({"model": model, "features": cols}, OUT / "models" / "clinical.joblib")
    return out

def oasis(folder):
    df = csv(folder, "MRI_Dataset.zip", "oasis_longitudinal.csv")
    df = df[(df.Visit == 1) & df.Group.isin(["Demented", "Nondemented"])].copy()  # one row per subject
    other = csv(folder, "MRI_Dataset.zip", "oasis_cross-sectional.csv")
    other = other[(other.Age >= 60) & other.CDR.notna()].copy()
    for d in (df, other):
        d["male"] = (d["M/F"] == "M").astype(int)
    y, yo = (df.Group == "Demented").astype(int), (other.CDR > 0).astype(int)
    demo, mri = ["Age", "male", "SES"], ["eTIV", "nWBV", "ASF"]  # education coding differs between files
    out = {"n": len(df), "demented": int(y.sum()), "external_n": len(other), "external_positive": int(yo.sum())}
    cv = RepeatedStratifiedKFold(n_splits=5, n_repeats=10, random_state=SEED)
    for label, cols in {"demographics": demo, "assessment": demo + ["MMSE"], "mri": demo + mri, "combined": demo + ["MMSE"] + mri}.items():
        auc = cross_val_score(logistic(), df[cols], y, cv=cv, scoring="roc_auc")
        model = logistic().fit(df[cols], y)
        out[label] = {"cv_auc": round(float(auc.mean()), 3), "cv_auc_sd": round(float(auc.std()), 3),
                      "external": scores(yo, model.predict_proba(other[cols])[:, 1])}
        if label == "combined":
            ranges = {c: [float(df[c].min()), float(df[c].max())] for c in cols}
            joblib.dump({"model": model, "features": cols, "ranges": ranges}, OUT / "models" / "oasis.joblib")
    return out

def images(folder):
    subjects = defaultdict(list)
    with zipfile.ZipFile(folder / "MRI__Images_.zip") as z:
        for name in sorted(z.namelist()):
            if name.lower().endswith(".dcm"):
                subjects[tuple(name.split("/")[-3:-1])].append(pydicom.dcmread(io.BytesIO(z.read(name))))
    y, pixels, meta = [], [], []
    for (label, _), slices in sorted(subjects.items()):
        small = []
        for d in slices[len(slices) // 4: -(len(slices) // 4) or None]:
            a = d.pixel_array.astype(np.float32)
            a = np.asarray(Image.fromarray(a).resize((32, 32)))
            small.append((a - a.mean()) / (a.std() + 1e-6))
        y.append(label); pixels.append(np.mean(small, 0).ravel())
        first = slices[0]  # acquisition settings only, no identity fields
        meta.append([float("Siemens" in str(first.Manufacturer)), float(first.SliceThickness), first.Rows, len(slices)])
    y = np.array(y)
    out = {"subjects": len(y), "per_class": {c: int((y == c).sum()) for c in np.unique(y)}, "chance_balanced_accuracy": 0.333}
    for label, x, c in [("pixels", np.array(pixels), 0.01), ("acquisition_settings_only", np.array(meta), 1.0)]:
        pred = cross_val_predict(logistic(C=c, class_weight="balanced"), x, y, cv=LeaveOneOut())
        out[label] = {"balanced_accuracy": round(float(balanced_accuracy_score(y, pred)), 3), "correct": int((pred == y).sum())}
    return out

if __name__ == "__main__":
    folder = Path(sys.argv[1])
    (OUT / "models").mkdir(exist_ok=True)
    result = {"sklearn": sklearn.__version__, "seed": SEED, "clinical_table": clinical(folder), "oasis": oasis(folder), "dicom_images": images(folder)}
    (OUT / "kaggle_results.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result))
