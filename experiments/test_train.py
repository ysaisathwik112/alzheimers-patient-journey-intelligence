from datetime import date
from train import examples, generate, split

def test_no_patient_overlap_and_temporal_order():
    train, val, test, cutoff = split(examples(generate(100)))
    ids = [{r["patient"] for r in part} for part in (train, val, test)]
    assert not (ids[0] & ids[1] or ids[0] & ids[2] or ids[1] & ids[2])
    assert all(r["date"] < cutoff for r in train) and all(r["date"] >= cutoff for r in val + test)

def test_future_does_not_change_features():
    row = lambda y, s: dict(instrument="MMSE", version="standard", score=s, administered=date(y, 1, 1))
    a = examples([("p", None, [row(2020, 28), row(2021, 26), row(2022, 20)])])
    b = examples([("p", None, [row(2020, 28), row(2021, 26), row(2022, 5)])])
    assert [r["x"] for r in a] == [r["x"] for r in b]

def test_mixed_effects_uses_only_the_past():
    from train import mixed_effects
    rows = examples(generate(100))
    train, val, test, _ = split(rows)
    first = min(test, key=lambda r: r["date"])
    before = mixed_effects(train, rows)([first])[0]
    changed = [{**r, "y": 0.0} if r["patient"] == first["patient"] and r["date"] >= first["date"] else r for r in rows]
    assert mixed_effects(train, changed)([first])[0] == before
