"""Print the RSI-R002 synthetic retrieval comparison as JSON. Run: python3 -I run_harness.py"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rsi_evidence as ev  # noqa: E402

data = json.loads((HERE / "fixtures.json").read_text(encoding="utf-8"))
corpus = data["corpus"]
arms = {
    "decision_point_adapter": lambda c: ev.recall(corpus, c["decision_point"], c["env"], c["note"])[1],
    "flat_lexical_top1": lambda c: ev.lexical_baseline(corpus, c["note"]),
}
report = {}
for partition in ("development", "heldout"):
    cases = [c for c in data["cases"] if c["partition"] == partition]
    report[partition] = {"n": len(cases)}
    for name, predict in arms.items():
        scores = ev.retrieval_scores(cases, predict)
        report[partition][name] = {k: f"{a}/{b}" for k, (a, b) in scores.items()}
        report[partition][name]["per_case"] = {c["id"]: predict(c) for c in cases}
print(json.dumps(report, indent=2, sort_keys=True))
