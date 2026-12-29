import copy, json, os, pathlib, subprocess, unicodedata

BASE = "9420b26bfeaef908ebb405a57bf803ae3a74dadd"
BRANCH = "batch/145-wip"
PATH_JSON = pathlib.Path("Toril-Codex-portable/data/Inhabitants-of-Toril.json")
PATH_PATCH = pathlib.Path("temp/batch145_patch.json")
START, END = 2880, 2900
IDS = ["Canthan_Doolittle","Canthraxis","Canthus","Canton_Karlesad","Cantos_Riverhorn","Cantoule","Canumbrax","Capnolithyl","Cappa_Delourese","Cara_Ghastkill","Carac","Caracatl","Caracoxa","Caramip","Carbos","Carbury","Carcroft_the_Long","Cardinal_(horse)","Carelman_Twopennies","Cargunn"]
def run(*a): return subprocess.run(["git",*a],check=True,capture_output=True,text=True).stdout.strip()
def norm(s): return "".join(c for c in unicodedata.normalize("NFKD",str(s)).casefold() if c.isalnum())
def check(ok,msg):
    if not ok: raise AssertionError(msg)

check(run("branch","--show-current")==BRANCH,"wrong working branch")
check(run("merge-base","HEAD",BASE)==BASE,"working branch not based on expected main")
subprocess.run(["git","fetch","origin","main"],check=True)
check(run("rev-parse","origin/main")==BASE,"main changed since baseline; stop and rebuild")
baseline=json.loads(subprocess.run(["git","show",f"{BASE}:{PATH_JSON.as_posix()}"],check=True,capture_output=True).stdout.decode("utf-8"))
doc=json.loads(PATH_JSON.read_text(encoding="utf-8"))
patch=json.loads(PATH_PATCH.read_text(encoding="utf-8"))
check(len(baseline["characters"])==19622 and len(doc["characters"])==19622,"character count mismatch")
check(len(baseline["places"])==2101 and len(doc["places"])==2101,"place count mismatch")
check(len(patch["records"])==20 and patch["meta"]["ids"]==IDS,"patch manifest mismatch")
orig=baseline["characters"][START:END]
check([x["id_name"] for x in orig]==IDS,"baseline range identity mismatch")
check(all(x["processing_status"]=="unprocessed" and "batch_id" not in x for x in orig),"target records are not all unprocessed")
check(doc["characters"][START:END]==orig,"working branch target block changed unexpectedly")
template=next(x for x in baseline["characters"] if x.get("processing_status")=="processed")
updated=[]
for p in patch["records"]:
    i=p["index"]; old=orig[i-START]
    check(i==START+len(updated) and p["id_name"]==old["id_name"],"patch index/id mismatch")
    r=copy.deepcopy(template); r.pop("life_extension_methods",None)
    r["wiki_link"]=old["wiki_link"]; r["id_name"]=old["id_name"]
    for k,v in p.items():
        if k not in ("index","id_name"): r[k]=copy.deepcopy(v)
    r["processing_status"]=p.get("processing_status","processed")
    r["batch_id"]=145
    if "life_extension_methods" not in p: r.pop("life_extension_methods",None)
    updated.append(r)
doc["characters"][START:END]=updated

new_places=patch["new_places"]; old_places=doc["places"]
old_ids={p["id"] for p in old_places}
old_names={norm(n) for p in old_places for n in [p.get("name",""),*(p.get("observed_names") or [])]}
newids=[p["id"] for p in new_places]
check(len(newids)==len(set(newids)) and not (set(newids)&old_ids),"new place IDs collide")
newnames=[norm(p["name"]) for p in new_places]
check(len(newnames)==len(set(newnames)) and not(set(newnames)&old_names),"new place name duplicate")
for p in new_places:
    check(p["geo_match"]["status"]=="pending","new place lacks pending geo status")
    check(all(p["geo_match"].get(k) is None for k in ("dataset_version","layer_id","feature_uuid")),"new place has invented GIS identifiers")
    check(p.get("parent_place_id") in old_ids|set(newids),"new place parent does not resolve")
doc["places"].extend(copy.deepcopy(new_places))
place_map={p["id"]:p for p in doc["places"]}
for u in patch["place_updates"]:
    check(u["id"] in old_ids,"place update ID missing")
    place_map[u["id"]].update(copy.deepcopy(u["fields"]))

# Register the two explicitly used methods in the shared method catalogue.
cat=doc["life_extension_methods_catalog"]["methods"]
for rec in updated:
    for m in rec.get("life_extension_methods",[]):
        method=next((x for x in cat if x["method_id"]==m["method_id"]),None)
        check(method is not None,f"unknown life-extension method {m['method_id']}")
        ex=method.setdefault("recorded_examples",[])
        check(not any(x["id_name"]==rec["id_name"] for x in ex),"duplicate life-method example")
        absolute=copy.deepcopy(m["individual_effect_estimate"]["absolute_effect_estimate"])
        relative=copy.deepcopy(m["individual_effect_estimate"]["relative_effect_estimate"])
        absolute["basis"]="The character's existence is classified as continued post-mortem undeath; no uniform duration can be calculated."
        relative["basis"]="Undead persistence is not an extension of a living body's natural lifespan."
        ex.append({"id_name":rec["id_name"],"batch_id":145,"application_status":m["application_status"],"evidence_confidence":m["evidence_confidence"],"individual_effect_estimate":{"absolute_effect_estimate":absolute,"relative_effect_estimate":relative},"notes":f"Recorded from documented {m['method_id']} status; persistence depends on undead vulnerabilities and anchors."})

# Per-record schema, identity, status, references and confidence checks.
required=set(template.keys())
for r in updated:
    check(required.issubset(r.keys()),f"missing schema keys: {r['id_name']}")
    check(r["batch_id"]==145 and r["processing_status"] in ("processed","needs_review"),"bad batch status")
    check(r["status"] in ("confirmed_alive","presumed_alive","presumed_alive_in_astral","imprisoned","irreversibly_dead","presumed_in_afterlife","undead"),"bad status")
    check(r["spellplague_outcome"] in ("survived","died","not_applicable"),"bad Spellplague outcome")
    check(r["spellplague_outcome_confidence"] in ("canon","high","moderate","low"),"bad Spellplague confidence")
    check(r["wealth_level"] in ("destitute","poor","modest","comfortable","wealthy","very_wealthy","immense"),"bad wealth level")
    check(isinstance(r["wiki_paragraph_count"],int) and r["wiki_paragraph_count"]>=0,"bad paragraph count")
    check(isinstance(r["agent_notes"],dict) and set(r["agent_notes"])=={"general","deepdive_spellplague_arguments","deepdive_astral_arguments","deepdive_afterlife_arguments","race_subrace_note","life_extension_notes"},"bad notes schema")
    check(all(isinstance(v,str) for v in r["agent_notes"].values()),"non-string agent note")
    check(isinstance(r["place_refs"],list),"place_refs is not an array")
    for x in r["place_refs"]: check(x.get("location_id") in place_map,f"dangling place_ref {r['id_name']}")
    for region in r["active_regions"]:
        check(any(x.get("relationship")=="active_region" and x["location_id"] in place_map for x in r["place_refs"]),f"no active-region place refs for {r['id_name']}")
    if r["status"] in ("confirmed_alive","presumed_alive","presumed_alive_in_astral"):
        check(r["active_regions"],f"living record with no active region: {r['id_name']}")
        check(r["personal_base_location"] and r["personal_base_location"]["nearest_smallest_map_location"] in place_map,f"missing map anchor for {r['id_name']}")
        check(r["most_likely_location"] and r["most_likely_location"]["place_id"] in place_map,f"missing likely location for {r['id_name']}")
    if r["status"]!="presumed_in_afterlife": check(r["afterlife_plane"] is None,f"afterlife plane on non-afterlife record: {r['id_name']}")
    if r["processing_status"]=="processed" and r["id_name"]!="Canumbrax":
        check(r["birth_year_min"] is not None and r["birth_year_max"] is not None,"missing birth range")
        check(r["birth_year_min"]<=r["birth_year_max"],"invalid birth range")

# Exact scope: only selected characters, four existing place rows, five new places,
# and the two matching recorded_examples arrays may change.
check(doc["characters"][:START]==baseline["characters"][:START],"characters before target changed")
check(doc["characters"][END:]==baseline["characters"][END:],"characters after target changed")
check(len(doc["characters"])==len(baseline["characters"]),"character count changed")
check([r["id_name"] for r in doc["characters"][START:END]]==IDS,"target order changed")
check(sum(x["processing_status"]=="processed" for x in updated)==19,"processed count mismatch")
check(sum(x["processing_status"]=="needs_review" for x in updated)==1,"needs_review count mismatch")
check(len(doc["places"])==len(baseline["places"])+5,"place count mismatch after additions")
ids_all=[p["id"] for p in doc["places"]]; check(len(ids_all)==len(set(ids_all)),"duplicate place IDs")
for p in doc["places"]:
    par=p.get("parent_place_id")
    check(par is None or par in place_map,f"dangling parent on {p['id']}")
    seen=set(); cur=p
    while cur.get("parent_place_id") is not None:
        check(cur["id"] not in seen,f"place tree cycle at {cur['id']}")
        seen.add(cur["id"]); cur=place_map[cur["parent_place_id"]]
changed_place_ids=set(u["id"] for u in patch["place_updates"])
base_map={p["id"]:p for p in baseline["places"]}
for pid,old in base_map.items():
    expected=copy.deepcopy(old)
    u=next((u for u in patch["place_updates"] if u["id"]==pid),None)
    if u: expected.update(u["fields"])
    check(place_map[pid]==expected,f"undeclared existing-place change: {pid}")
for i,r in enumerate(doc["characters"]):
    if r.get("processing_status") in ("processed","needs_review"):
        check(r.get("batch_id")==i//20+1,f"batch_id mismatch at character index {i}")
    elif r.get("processing_status")=="unprocessed":
        check("batch_id" not in r,f"unprocessed row has batch_id at {i}")
serialized=json.dumps(doc,ensure_ascii=False,indent=2)+"\n"
json.loads(serialized)
PATH_JSON.write_text(serialized,encoding="utf-8")
print(json.dumps({"result":"PASS","batch_id":145,"indices":[START,END-1],"characters":len(doc["characters"]),"processed":19,"needs_review":1,"new_places":5,"place_updates":len(changed_place_ids),"place_refs":sum(len(r["place_refs"]) for r in updated),"life_extension_examples_added":sum(len(r.get("life_extension_methods",[])) for r in updated),"json_bytes":PATH_JSON.stat().st_size},ensure_ascii=False,indent=2))
