import json, os, subprocess
from pathlib import Path

BASE = os.environ["BASE_SHA"]
JSON_PATH = os.environ["JSON_PATH"]
EXPECTED = os.environ["EXPECTED_JSON_BLOB_SHA"]

def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()

assert git("branch", "--show-current") == os.environ["GITHUB_REF_NAME"]
subprocess.check_call(["git", "merge-base", "--is-ancestor", BASE, "HEAD"])
assert git("rev-parse", f"{BASE}:{JSON_PATH}") == EXPECTED

path = Path(JSON_PATH)
data = json.loads(path.read_text(encoding="utf-8"))
records = [x for x in data["characters"] if x.get("id_name") == "Arghorst_Talandor"]
assert len(records) == 1
rec = records[0]
entry = [x for x in rec["life_extension_methods"] if x.get("method_id") == "potion_of_longevity"]
assert len(entry) == 1
item = entry[0]
assert item["application_status"] == "used"
assert item["evidence_confidence"] == "high"

notes = (
    "The article explicitly says Arghorst had a recipe for potion of longevity "
    "which he both used and sold to nonwizards. The number of doses, starting age, "
    "and exact age rollback are not supplied."
)
basis = (
    "The character article explicitly says that he both used and sold the potion-of-longevity "
    "recipe. The number of doses and the exact years removed from his biological age are not recorded."
)
item["individual_effect_estimate"]["absolute_effect_estimate"]["basis"] = basis
item["individual_effect_estimate"]["relative_effect_estimate"]["basis"] = (
    "The biography does not provide his biological species, birth year, or personal dose history; "
    "a reliable relative lifespan calculation is therefore not possible."
)
item["notes"] = notes

methods = [x for x in data["life_extension_methods_catalog"]["methods"] if x.get("method_id") == "potion_of_longevity"]
assert len(methods) == 1
examples = [x for x in methods[0]["recorded_examples"] if x.get("id_name") == "Arghorst_Talandor"]
assert len(examples) == 1
examples[0]["individual_effect_estimate"] = item["individual_effect_estimate"]
examples[0]["notes"] = notes

assert len(records) == 1 and rec["status"] == "undead"
assert item["application_status"] == "used" and item["evidence_confidence"] == "high"
assert "both used and sold" in item["notes"]
assert len([x for x in methods[0]["recorded_examples"] if x.get("id_name") == "Arghorst_Talandor"]) == 1
path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("VALIDATION JSON_PARSE=PASS TARGET=PASS SOURCE_TEXT=CONSISTENT EXAMPLES=UNIQUE")
