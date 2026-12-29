import json
import os
import pathlib
import re
import subprocess
import tempfile

BASE_SHA = "c76bf51ef6270a2e907a903f38c85f1dd9c2da23"
BASE_BLOB_SHA = "da5d7660756221290ecab8e6bbcf1e6f985acc5e"
JSON_PATH = pathlib.Path("Toril-Codex-portable/data/Inhabitants-of-Toril.json")
PATCH_PATH = pathlib.Path("temp/batch-92-patch.json")
START = 2730
END = 2760
REFERENCE_YEAR = 1495
RELATIONSHIPS = {
    "homeland", "birthplace", "residence", "active_region", "important_location",
    "visited", "worked_at", "death_location", "mentioned"
}
HISTORICAL = {"current", "historical", "ancient", "unknown"}
WEALTH = {"destitute", "poor", "modest", "comfortable", "wealthy", "very_wealthy", "immense"}
CONFIDENCE = {"high", "moderate", "low", "insufficient_evidence"}
SPELL = {"survived", "died", "not_applicable"}
SPELL_CONFIDENCE = {"canon", "high", "moderate", "low"}
STATUSES = {
    "confirmed_alive", "presumed_alive", "presumed_alive_in_astral", "imprisoned",
    "irreversibly_dead", "presumed_in_afterlife", "undead"
}
ALIVE = {"confirmed_alive", "presumed_alive", "presumed_alive_in_astral"}
NOTE_KEYS = [
    "general", "deepdive_spellplague_arguments", "race_subrace_note",
    "deepdive_astral_arguments", "deepdive_afterlife_arguments", "life_extension_notes"
]

def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()

def require(condition, message):
    if not condition:
        raise SystemExit(message)

require(git("branch", "--show-current") == os.environ.get("GITHUB_REF_NAME", ""), "Unexpected working branch.")
require(BASE_SHA == git("rev-parse", "origin/main"), "main advanced after patch preparation; rebuild from fresh main.")
require(git("rev-parse", f"{BASE_SHA}:{JSON_PATH.as_posix()}") == BASE_BLOB_SHA, "Baseline DB blob SHA mismatch.")
require(git("rev-parse", f"HEAD:{JSON_PATH.as_posix()}") == BASE_BLOB_SHA, "Working branch DB is not pristine baseline.")

baseline = json.loads(subprocess.check_output(
    ["git", "show", f"{BASE_SHA}:{JSON_PATH.as_posix()}"], text=True
))
current_text = JSON_PATH.read_text(encoding="utf-8")
current = json.loads(current_text)
patch = json.loads(PATCH_PATH.read_text(encoding="utf-8"))

require(current == baseline, "Current DB differs from baseline before patch application.")
require(patch["base_sha"] == BASE_SHA, "Patch BASE_SHA mismatch.")
require(patch["base_blob_sha"] == BASE_BLOB_SHA, "Patch DB blob SHA mismatch.")
require(patch["db_path"] == JSON_PATH.as_posix(), "Patch DB path mismatch.")
require(patch["target_start"] == START and patch["target_end"] == END, "Patch target range mismatch.")
require(len(current["characters"]) == 19622, "Character count baseline mismatch.")
require(len(current["places"]) == len(baseline["places"]), "Places count differs from the refreshed baseline.")
require(isinstance(current.get("characters"), list) and isinstance(current.get("places"), list), "Root collections missing.")

expected = patch["expected_ids"]
require(len(expected) == 30, "Expected target ID count is not 30.")
baseline_slice = current["characters"][START:END]
require([c.get("id_name") for c in baseline_slice] == expected, "Exact target ID/index order mismatch.")
for i, old in enumerate(baseline_slice):
    require(old.get("processing_status") == "unprocessed", f"Target {old.get('id_name')} is no longer unprocessed.")
    require("batch_id" not in old, f"Target {old.get('id_name')} already has batch_id.")
    require(set(old.keys()) == {"id_name", "wiki_link", "processing_status"}, f"Unexpected pre-existing fields on target index {START+i}.")

records = patch["characters"]
require(len(records) == 30, "Patch must contain exactly 30 character records.")
by_id = {}
for rec in records:
    cid = rec.get("id_name")
    require(cid not in by_id, f"Duplicate patch record: {cid}")
    by_id[cid] = rec
require(set(by_id) == set(expected), "Patch IDs differ from exact target set.")

for offset, cid in enumerate(expected):
    old = current["characters"][START + offset]
    new = by_id[cid]
    require(new.get("id_name") == old["id_name"], f"id_name changed at {START+offset}.")
    require(new.get("wiki_link") == old["wiki_link"], f"wiki_link changed at {START+offset}.")
    require(new.get("processing_status") in {"processed", "needs_review"}, f"Target {cid} left unprocessed.")
    require(new.get("batch_id") == (START + offset) // 30 + 1, f"Wrong batch_id on {cid}.")
    require(isinstance(new.get("place_refs"), list), f"place_refs missing or invalid on {cid}.")
    require(isinstance(new.get("agent_notes"), dict), f"agent_notes missing on {cid}.")
    for key in NOTE_KEYS:
        require(isinstance(new["agent_notes"].get(key), str) and new["agent_notes"][key].strip(), f"Missing agent_notes.{key} on {cid}.")
    for ref in new["place_refs"]:
        require(ref.get("relationship") in RELATIONSHIPS, f"Invalid place relationship on {cid}.")
        require(isinstance(ref.get("source_fields"), list) and ref["source_fields"], f"Missing source_fields on {cid}.")

    if new["processing_status"] == "processed":
        require(isinstance(new.get("race"), str) and new["race"], f"Processed target {cid} missing race.")
        require(isinstance(new.get("birth_year_min"), int) and isinstance(new.get("birth_year_max"), int), f"Processed target {cid} missing numeric birth range.")
        require(new["birth_year_min"] <= new["birth_year_max"], f"Invalid birth range on {cid}.")
        require(new.get("race_confidence") in CONFIDENCE, f"Invalid race confidence on {cid}.")
        require(new.get("subrace_confidence") in CONFIDENCE, f"Invalid subrace confidence on {cid}.")
        require(new.get("actual_alignment_confidence") in CONFIDENCE, f"Invalid alignment confidence on {cid}.")
        require(new.get("wealth_level") in WEALTH, f"Invalid wealth level on {cid}.")
        require(isinstance(new.get("power_tier"), int) and 1 <= new["power_tier"] <= 7, f"Invalid power_tier on {cid}.")
        require(isinstance(new.get("domination_level"), int) and 1 <= new["domination_level"] <= 100, f"Invalid domination_level on {cid}.")
        require(new.get("status") in STATUSES, f"Invalid status on {cid}.")
        require(new.get("spellplague_outcome") in SPELL, f"Invalid Spellplague outcome on {cid}.")
        require(new.get("spellplague_outcome_confidence") in SPELL_CONFIDENCE, f"Invalid Spellplague confidence on {cid}.")
        for field in ("avg_estimated_lifespan", "max_estimated_lifespan"):
            obj = new.get(field)
            require(isinstance(obj, dict) and "lifespan" in obj and "potential_end_dr" in obj, f"Missing {field} object on {cid}.")
            if isinstance(obj["lifespan"], int):
                midpoint = (new["birth_year_min"] + new["birth_year_max"]) / 2
                require(obj["potential_end_dr"] == int(midpoint + obj["lifespan"] + 0.5), f"Incorrect {field}.potential_end_dr on {cid}.")
            else:
                require(isinstance(obj["lifespan"], str) and isinstance(obj["potential_end_dr"], str), f"Non-numeric lifespan explanation malformed on {cid}.")
        if new["status"] in ALIVE:
            require(isinstance(new.get("active_regions"), list) and new["active_regions"], f"Alive target {cid} lacks active_regions.")
            require(isinstance(new.get("personal_base_location"), dict), f"Alive target {cid} lacks personal_base_location.")
            require(isinstance(new.get("most_likely_location"), dict), f"Alive target {cid} lacks most_likely_location.")
        if new["status"] == "presumed_in_afterlife":
            require(new.get("afterlife_plane") is None or isinstance(new.get("afterlife_plane"), str), f"Invalid afterlife_plane on {cid}.")
            if new.get("afterlife_plane") is None:
                require(len(new["agent_notes"]["deepdive_afterlife_arguments"]) >= 100, f"Unexplained null afterlife plane on {cid}.")
        else:
            require(new.get("afterlife_plane") is None, f"Non-afterlife target {cid} has afterlife_plane.")
        require(isinstance(new.get("wiki_paragraph_count"), int), f"Invalid wiki_paragraph_count on {cid}.")
    current["characters"][START + offset] = new

# New places are append-only. Preserve every original place object byte-semantically.
new_places = patch["places"]
require(len(new_places) == 8, "Unexpected number of new Batch 92 places.")
existing_ids = {p["id"] for p in baseline["places"]}
existing_names = {p["name"].casefold() for p in baseline["places"]}
for place in new_places:
    require(place.get("id") not in existing_ids, f"Place ID collision: {place.get('id')}.")
    require(place.get("name","").casefold() not in existing_names, f"Place name collision: {place.get('name')}.")
    require(re.fullmatch(r"[A-Za-z0-9_]+_[A-Za-z0-9]{5}", place["id"]) is not None, f"Invalid internal place ID: {place['id']}.")
    require(place.get("historical_period") in HISTORICAL, f"Invalid historical_period on {place['name']}.")
    require("parent_place_id" in place, f"Missing parent_place_id on {place['name']}.")
    require(place.get("geo_match", {}).get("status") == "pending", f"New place must be GIS-pending: {place['name']}.")
    require(place["geo_match"].get("dataset_version") is None and place["geo_match"].get("layer_id") is None, f"Unexpected GIS metadata on {place['name']}.")
    require(place["geo_match"].get("feature_uuid") is None and place["geo_match"].get("candidates") == [], f"Unexpected GIS feature/candidate on {place['name']}.")
    current["places"].append(place)
    existing_ids.add(place["id"])
    existing_names.add(place["name"].casefold())

place_by_id = {p["id"]: p for p in current["places"]}
for place in new_places:
    parent = place.get("parent_place_id")
    require(parent is not None and parent in place_by_id, f"Missing direct parent for {place['name']}.")

# All character place refs must resolve; check the full ancestor closure for historical periods and cycles.
closure = set()
for cid in expected:
    rec = by_id[cid]
    for ref in rec["place_refs"]:
        loc_id = ref["location_id"]
        require(loc_id in place_by_id, f"Dangling place_ref {loc_id} on {cid}.")
        current_node = place_by_id[loc_id]
        seen = set()
        while current_node is not None:
            require(current_node["id"] not in seen, f"Parent cycle reachable from {loc_id}.")
            seen.add(current_node["id"])
            closure.add(current_node["id"])
            require(current_node.get("historical_period") in HISTORICAL, f"Missing/invalid historical_period on reachable place {current_node['id']}.")
            require("parent_place_id" in current_node, f"Missing parent_place_id on reachable place {current_node['id']}.")
            parent_id = current_node.get("parent_place_id")
            current_node = place_by_id.get(parent_id) if parent_id else None

# Cross-scope invariants.
require(len(current["characters"]) == len(baseline["characters"]), "Character count changed.")
require(len(current["places"]) == len(baseline["places"]) + len(new_places), "Places count mismatch.")
for i, (old, new) in enumerate(zip(baseline["characters"], current["characters"])):
    if i < START or i >= END:
        require(old == new, f"Out-of-scope character changed at index {i}: {old.get('id_name')}.")
for old, now in zip(baseline["places"], current["places"]):
    require(old == now, f"Existing place was modified: {old.get('id')}.")
for key in baseline:
    if key not in {"characters", "places"}:
        require(current.get(key) == baseline[key], f"Out-of-scope root field changed: {key}.")

serialized = json.dumps(current, ensure_ascii=False, indent=2) + "\n"
json.loads(serialized)
tmp_path = JSON_PATH.with_suffix(JSON_PATH.suffix + ".tmp")
tmp_path.write_text(serialized, encoding="utf-8")
tmp_path.replace(JSON_PATH)

print(f"Applied Batch 92: {len(records)} character records; "
      f"{sum(x['processing_status']=='processed' for x in records)} processed; "
      f"{sum(x['processing_status']=='needs_review' for x in records)} needs_review.")
print(f"New places: {len(new_places)}; reachable place/ancestor closure checked: {len(closure)}.")
print("JSON syntax, batch membership, place refs, parent chains, formulas, and out-of-scope invariants passed.")
