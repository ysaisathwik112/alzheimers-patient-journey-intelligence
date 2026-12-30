"""Reproducible SYNTHETIC data. Not clinically representative."""
import os, random
from datetime import date, timedelta
from sqlalchemy import func, select
from .models import Assessment, Base, Patient, Permission, Session, User, engine
from .security import hash_password
from .journey import SCALES
from .history import seed_history

def generate(n=500, seed=42):
    rng = random.Random(seed)
    for i in range(1, n + 1):
        birth = date(1935, 1, 1) + timedelta(rng.randrange(7300))
        visit, rows = date(2018, 1, 1) + timedelta(rng.randrange(700)), []
        decline = rng.choice([0, 0.03, 0.08])  # fraction of range lost per visit
        level = rng.uniform(0.6, 0.95)
        keys = rng.sample(list(SCALES), 3)
        for v in range(rng.randint(3, 9)):
            for key in keys:
                if rng.random() < 0.1:  # missingness
                    continue
                lo, hi, up = SCALES[key]
                health = min(1, max(0, level - decline * v + rng.gauss(0, 0.04)))
                score = lo + (hi - lo) * (health if up else 1 - health)
                score = min((0, .5, 1, 2, 3), key=lambda x: abs(x - score)) if key[0] == "CDR" else round(score)
                rows.append(dict(instrument=key[0], version=key[1], score=score, administered=visit,
                                 source=f"synthetic:P{i:04d}:visit{v + 1}"))
            visit += timedelta(rng.randint(90, 420))
        if rows and rng.random() < 0.08:  # injected duplicate or conflict
            bad = dict(rng.choice(rows))
            if rng.random() < 0.5:
                bad["score"] = SCALES[(bad["instrument"], bad["version"])][1] + 5
            rows.append(bad)
        yield f"SYN-{i:04d}", birth, rows

def main():
    password = os.environ["DEMO_PASSWORD"]
    Base.metadata.create_all(engine)
    with Session() as s:
        if s.scalar(select(func.count()).select_from(User)):
            raise SystemExit("Database already seeded")
        user = User(username="APJI", password_hash=hash_password(password))
        s.add(user); s.flush()
        for code, birth, rows in generate():
            p = Patient(code=code, birth_date=birth)
            s.add(p); s.flush()
            s.add(Permission(user_id=user.id, patient_id=p.id))
            s.add_all(Assessment(patient_id=p.id, **r) for r in rows)
        s.flush()
        seed_history(s)
        s.commit()
        print("patients:", s.scalar(select(func.count(Patient.id))),
              "assessments:", s.scalar(select(func.count(Assessment.id))))

if __name__ == "__main__":
    main()
