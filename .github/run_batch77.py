import copy, json, os, re, subprocess
from pathlib import Path

BASE = "8fd564d9e78968d9c4dae20760ce491b7dffe7ef"
BRANCH = "batch-77-rebased-current-main-20261227"
JSON_PATH = "Toril-Codex-portable/data/Inhabitants-of-Toril.json"
PATCH_PATH = ".github/batch-77-patch.json"
WORKFLOW_PATH = ".github/workflows/temporary-large-json-update.yml"
SCRIPT_PATH = ".github/run_batch77.py"

def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()

assert git("branch", "--show-current") == BRANCH
assert git("merge-base", "HEAD", BASE) == BASE

baseline = json.loads(subprocess.check_output(["git", "show", f"{BASE}:{JSON_PATH}"]))
current = json.loads(Path(JSON_PATH).read_text(encoding="utf-8"))
patch = json.loads(Path(PATCH_PATH).read_text(encoding="utf-8"))

assert patch["base_sha"] == BASE
assert set(baseline) == {"characters", "places", "life_extension_methods_catalog"}
assert set(current) == set(baseline)
assert current["life_extension_methods_catalog"] == baseline["life_extension_methods_catalog"]

start, end = 2280, 2310
ids = patch["target"]["ids"]
assert patch["target"] == {"start": start, "end": end, "batch_id": 77, "ids": ids}
assert len(ids) == len(patch["records"]) == 30
assert [x["id_name"] for x in baseline["characters"][start:end]] == ids
assert [x["id_name"] for x in current["characters"][start:end]] == ids
assert all(x.get("processing_status") == "unprocessed" and "batch_id" not in x for x in current["characters"][start:end])
assert sum(x["processing_status"] == "processed" for x in patch["records"]) == 24
assert sum(x["processing_status"] == "needs_review" for x in patch["records"]) == 6

for i, (a, b) in enumerate(zip(baseline["characters"], current["characters"])):
    if not start <= i < end:
        assert a == b, f"Out-of-scope character changed at {i}"

data = copy.deepcopy(current)
data["characters"][start:end] = copy.deepcopy(patch["records"])

place_map = {p["id"]: p for p in data["places"]}
assert len(place_map) == len(data["places"])
additions = patch["places_additions"]
assert len(additions) == 17
for p in additions:
    assert re.search(r"_[A-Za-z0-9]{5}$", p["id"])
    assert p["id"] not in place_map and p["geo_match"]["status"] == "pending"
    data["places"].append(copy.deepcopy(p))
    place_map[p["id"]] = p

updates = patch["places_updates"]
assert len(updates) == 7
allowed_fields = {"historical_period", "parent_place_id"}
for u in updates:
    p = place_map[u["id"]]
    assert set(u) - {"id"} <= allowed_fields
    for k, v in u.items():
        if k != "id": p[k] = v

notes = {"general", "deepdive_spellplague_arguments", "deepdive_astral_arguments",
         "deepdive_afterlife_arguments", "race_subrace_note", "life_extension_notes"}
confidence = {"high", "moderate", "low", "insufficient_evidence"}
spell_confidence = confidence | {"canon"}
catalog_ids = {m["method_id"] for m in data["life_extension_methods_catalog"]["methods"]}
for r in data["characters"][start:end]:
    assert r["batch_id"] == 77 and r["processing_status"] in {"processed", "needs_review"}
    assert notes <= set(r["agent_notes"])
    assert all(isinstance(r["agent_notes"][k], str) for k in notes)
    assert r["wealth_level"] not in (None, "")
    assert 1 <= r["power_tier"] <= 7 and 1 <= r["domination_level"] <= 100
    assert r["actual_alignment_confidence"] in confidence
    assert r["race_confidence"] in confidence and r["subrace_confidence"] in confidence
    assert r["spellplague_outcome"] in {"died", "survived", "not_applicable"}
    assert r["spellplague_outcome_confidence"] in spell_confidence
    assert isinstance(r["wiki_paragraph_count"], int) and r["wiki_paragraph_count"] >= 0
    assert isinstance(r["place_refs"], list) and isinstance(r["life_extension_methods"], list)
    assert isinstance(r["existence_modification"], str) and r["existence_modification"]
    for k in ("avg_estimated_lifespan", "max_estimated_lifespan"):
        assert {"lifespan", "potential_end_dr"} <= set(r[k])
    if r["race"] is None:
        assert r["subrace"] is None
        assert r["race_confidence"] == r["subrace_confidence"] == "insufficient_evidence"
    for m in r["life_extension_methods"]:
        assert m["method_id"] in catalog_ids
    for ref in r["place_refs"]:
        assert ref["location_id"] in place_map, (r["id_name"], ref["location_id"])
    if r["status"] in {"confirmed_alive", "presumed_alive", "presumed_alive_in_astral"}:
        assert r["active_regions"] and r["personal_base_location"] and r["most_likely_location"]
        assert r["personal_base_location"]["nearest_smallest_map_location"] in place_map
        assert r["most_likely_location"]["place_id"] in place_map

assert len(data["places"]) == len(baseline["places"]) + 17
assert len({p["id"] for p in data["places"]}) == len(data["places"])
allowed_ids = {u["id"] for u in updates}
base_places = {p["id"]: p for p in baseline["places"]}
for pid, before in base_places.items():
    after = place_map[pid]
    if pid in allowed_ids:
        for k in before:
            if k not in allowed_fields: assert before[k] == after[k], (pid, k)
    else:
        assert before == after, f"Out-of-scope place changed: {pid}"

roots = {ref["location_id"] for r in data["characters"][start:end] for ref in r["place_refs"]}
roots.update(p["id"] for p in additions)
roots.update(u["id"] for u in updates)
state, reached = {}, set()
def visit(pid, trail):
    assert pid in place_map, f"Dangling parent: {pid}"
    if state.get(pid) == 1: raise AssertionError("Place parent cycle: " + " -> ".join(trail + [pid]))
    if state.get(pid) == 2: return
    state[pid] = 1
    reached.add(pid)
    parent = place_map[pid].get("parent_place_id")
    if parent is not None:
        assert parent in place_map, f"Dangling parent: {pid} -> {parent}"
        visit(parent, trail + [pid])
    state[pid] = 2
for pid in roots: visit(pid, [])

for i, (before, after) in enumerate(zip(baseline["characters"], data["characters"])):
    if not start <= i < end: assert before == after, f"Character out of scope changed: {i}"

serialized = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
json.loads(serialized)
Path(JSON_PATH).write_text(serialized, encoding="utf-8")
assert json.loads(Path(JSON_PATH).read_text(encoding="utf-8"))["characters"][start:end] == patch["records"]

Path(PATCH_PATH).unlink()
Path(WORKFLOW_PATH).unlink()
Path(SCRIPT_PATH).unlink()
subprocess.run(["git", "config", "user.name", "github-actions[bot]"], check=True)
subprocess.run(["git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com"], check=True)
subprocess.run(["git", "add", "--", JSON_PATH], check=True)
subprocess.run(["git", "add", "-u", "--", PATCH_PATH, WORKFLOW_PATH, SCRIPT_PATH], check=True)
staged = git("diff", "--cached", "--name-only").splitlines()
expected_staged = sorted([JSON_PATH, PATCH_PATH, WORKFLOW_PATH, SCRIPT_PATH])
assert staged == expected_staged, f"Unexpected staged paths: {staged}"
subprocess.run(["git", "diff", "--cached", "--check"], check=True)
subprocess.run(["git", "commit", "-m", "Enrich Batch 77 characters and places"], check=True)
changed = git("diff", "--name-only", f"{BASE}...HEAD").splitlines()
assert changed == [JSON_PATH], f"Net diff vs current main must only be JSON: {changed}"
subprocess.run(["git", "diff", "--check", f"{BASE}...HEAD"], check=True)
subprocess.run(["git", "push", "origin", f"HEAD:refs/heads/{BRANCH}"], check=True)
print(json.dumps({"batch":77,"range":[start,end-1],"processed":24,"needs_review":6,
                  "new_places":len(additions),"updated_places":len(updates),
                  "place_refs":sum(len(r["place_refs"]) for r in patch["records"]),
                  "parent_closure_count":len(reached),"characters":len(data["characters"]),
                  "places":len(data["places"]),"changed_files_vs_base":changed}))
