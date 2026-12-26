import copy, json, os, pathlib, subprocess, unicodedata
from collections import Counter, defaultdict

BASE=os.environ["BASE_SHA"]
PATH=pathlib.Path(os.environ["JSON_PATH"])
VERSION=os.environ["DATASET_VERSION"]
BASE_DOC=json.loads(subprocess.run(["git","show",BASE+":"+str(PATH)],check=True,capture_output=True).stdout)
DOC=json.loads(PATH.read_text(encoding="utf-8"))
assert DOC==BASE_DOC
PLACES=DOC["places"]
assert len(PLACES)>=300
assert all(PLACES[i].get("geo_match",{}).get("status")=="pending" for i in range(100,300))
assert len({p["id"] for p in PLACES})==len(PLACES)

def norm(s):
    s=unicodedata.normalize("NFKD",str(s or ""))
    s="".join(c for c in s if not unicodedata.combining(c))
    s=s.replace("’","'").replace("‘","'").replace(chr(96),"'").replace("´","'").replace("&"," and ").casefold()
    return " ".join("".join(c if c.isalnum() else " " for c in s).split())

def aliases(s):
    if not isinstance(s,str): return []
    return [x.strip() for x in s.replace("|",",").replace(";",",").split(",") if x.strip()]

SURFACE={
"settlement":{"srf_civ_populated_places_pt"},"important_site":{"srf_civ_important_sites_pt"},
"district":{"srf_civ_important_sites_pt"},"region":{"srf_con_named_regions_pg","srf_nat_land_regions_pg"},
"natural_landmark":{"srf_nat_landmarks_pt","srf_nat_land_regions_pg","srf_nat_lakes_pg","srf_nat_rivers_ln","srf_nat_linear_landmarks_ln"},
"landform":{"srf_nat_land_regions_pg","srf_nat_landmarks_pt","srf_nat_lakes_pg","srf_nat_marine_regions_pg","srf_nat_ocean_pg","srf_nat_linear_landmarks_ln","srf_civ_pathways_ln"},
"marine_region":{"srf_nat_marine_regions_pg","srf_nat_ocean_pg"},"river":{"srf_nat_rivers_ln"},
"lake":{"srf_nat_lakes_pg"},"peninsula":{"srf_con_named_regions_pg","srf_nat_land_regions_pg"},
"island":{"srf_nat_lake_islands_pg","srf_nat_land_regions_pg"},"world":set()}
UDK={
"settlement":{"udk_civ_populated_places_pt"},"important_site":{"udk_civ_important_sites_pt"},
"district":{"udk_civ_important_sites_pt"},"region":{"udk_con_named_regions_pg","udk_nat_domains_pg","udk_nat_landforms_pg"},
"natural_landmark":{"udk_nat_landmarks_pt","udk_nat_landforms_pg","udk_nat_lakes_pg","udk_nat_rivers_ln"},
"landform":{"udk_nat_landforms_pg","udk_nat_landmarks_pt","udk_nat_lakes_pg","udk_nat_rivers_ln","udk_nat_tunnels_ln"},
"river":{"udk_nat_rivers_ln"},"lake":{"udk_nat_lakes_pg"}}

INDEX=defaultdict(list)
FEATURES={}
LAYER_COUNTS={}
for fp in sorted(pathlib.Path("toril-gis-geojson/layers").glob("*.geojson")):
    stem=fp.stem
    fs=json.loads(fp.read_text(encoding="utf-8")).get("features",[])
    LAYER_COUNTS[stem]=len(fs)
    for f in fs:
        p=f.get("properties") or {}
        uid=p.get("uuid")
        if not uid: continue
        FEATURES[(stem,uid)]=p
        names=[(p.get(k),k) for k in ("name_en","label_en","name_abb_en") if p.get(k)]
        names += [(a,"alias") for a in aliases(p.get("name_alt_en_str"))]
        for name,typ in names:
            if norm(name): INDEX[(stem,norm(name))].append({"stem":stem,"uuid":uid,"props":p,"type":typ})

def layers_for(record):
    kind=record.get("kind_hint") or "other"
    scope=record.get("scope_hint") or "unknown"
    if scope=="underdark": return UDK.get(kind,UDK.get("other",set()))
    if scope=="surface": return SURFACE.get(kind,SURFACE.get("other",set()))
    return SURFACE.get(kind,set()) | UDK.get(kind,set())

def find_candidates(record):
    primary=norm(record.get("name"))
    keys=[primary] if primary else []
    keys += [norm(x) for x in record.get("observed_names",[]) if norm(x) and norm(x) not in keys]
    found={}
    for layer in layers_for(record):
        for key in keys:
            for c in INDEX.get((layer,key),[]): found[(c["stem"],c["uuid"])]=c
    vals=list(found.values())
    canonical=[c for c in vals if norm(c["props"].get("name_en"))==primary]
    if len(canonical)==1: return canonical[0],[],vals
    if len(canonical)>1: vals=canonical
    if len(vals)==1: return vals[0],[],vals
    if len(vals)>1: return None,vals,vals
    return None,[],[]

def geo(status,layer=None,uid=None,name=None,method=None,confidence=None,review=None,review_notes=None,notes=None,candidates=None):
    return {"status":status,"dataset_version":VERSION,"layer_id":layer,"feature_uuid":uid,
            "matched_name":name,"match_method":method,"match_confidence":confidence,
            "source_needs_review":review,"source_review_notes":review_notes,"match_notes":notes,
            "candidates":candidates or []}

def matched(record,c,method=None,confidence=None,notes=None):
    p=c["props"]
    if method is None:
        method="exact_name" if norm(p.get("name_en"))==norm(record.get("name")) else ("alternate_name" if c["type"]=="alias" else "normalized_name")
    if confidence is None: confidence="high" if method=="exact_name" else "medium"
    return geo("matched",p.get("layer_id") or c["stem"],p.get("uuid") or c["uuid"],p.get("name_en"),
               method,confidence,p.get("needs_review"),p.get("review_notes") or None,notes)

COUNTS=Counter()
AMB={}
for i in range(100,300):
    rec=PLACES[i]
    one,many,_=find_candidates(rec)
    if one:
        rec["geo_match"]=matched(rec,one); COUNTS["matched"]+=1
    elif many:
        rec["geo_match"]=geo("ambiguous",notes="Multiple identity-compatible features remain after checking canonical names, aliases, type, and scope.",
           candidates=[{"layer_id":c["props"].get("layer_id") or c["stem"],"feature_uuid":c["uuid"],
             "matched_name":c["props"].get("name_en"),"match_confidence":"medium",
             "reason":"The name is compatible, but multiple distinct features remain plausible."} for c in many])
        COUNTS["ambiguous"]+=1; AMB[i]=many
    else:
        rec["geo_match"]=geo("not_found",notes="No identity-compatible feature was found in the relevant surface/Underdark GeoJSON layers reviewed. Similar, broader, nearby, or differently typed features were not accepted as substitutes.")
        COUNTS["not_found"]+=1

OVERRIDES={
101:("srf_civ_populated_places_pt","98a5cafa-1c82-4f70-9c52-09e4c748ef2b","exact_name","medium","The canonical feature identifies the same named site, but its GIS feature class is Village while this places record is typed as a natural landmark. Retain the point as a useful approximate location with the type discrepancy explicit."),
108:("srf_civ_important_sites_pt","976a41a9-2333-4e4b-9eaa-9bc09c886886","exact_name","medium","The exact-named feature is classified as Ruins rather than an inhabited settlement. It represents the same historical site, so its own point geometry is retained."),
109:("srf_civ_important_sites_pt","1a98b16f-efa6-4798-b3e8-d79a3f78a967","exact_name","medium","The exact-named feature represents the ruins of the former Shoon Imperium capital complex. It is the same historical site, not a substitute settlement geometry."),
111:("srf_civ_populated_places_pt","1ebd879f-7d32-4cb0-a225-8c4042635214","alternate_name","medium","Fort Karlag is recorded as a historical alternate name of the same locality represented in GIS as Zazesspur. This reuses the locality geometry; it does not claim a separate surviving fort structure."),
147:("srf_civ_populated_places_pt","ea8e276b-fa05-4abb-8748-beaa27a8a881","exact_name","medium","The exact-named GIS feature is classified as a Village, while the places record is typed as a natural landmark. Retain the point as a provisional same-name location with the type discrepancy noted."),
154:("srf_civ_populated_places_pt","a7df73d2-35dc-4f5a-a070-30904128bf5f","exact_name","medium","The GIS export represents Candlekeep with a populated-place point (feature class Town), rather than an important-site point. The canonical name and identity agree; this is a settlement-scale map representation."),
155:("srf_nat_land_regions_pg","f43230aa-d130-41f8-8a85-8582ec3d0e7f","exact_name","medium","The GIS feature represents Lantan as an archipelago/land area rather than a settlement point. Retain it as a broad geographic representation; do not interpret the polygon as an individual town."),
167:("srf_civ_important_sites_pt","e874f43e-c745-40aa-a150-b97402ce695d","exact_name","medium","The GIS feature classifies Darkhold as a Fortification, while the places record is typed as a settlement. The exact-named fortification is the same stronghold and is retained as its map point."),
197:("srf_civ_populated_places_pt","275a8b8f-a6d0-4ebf-befb-244a136cd06c","exact_name","medium","The GIS feature represents Zhentil Keep as a populated-place Town point. It is the same named fortified settlement; the record's important-site hint is broader than the GIS feature class."),
199:("srf_con_named_regions_pg","7bb56cc8-c092-4b4a-bb1b-21ae7673475d","exact_name","medium","The GIS feature represents Aglarond as a regional/political area, not as a settlement point. Retain the same-named regional geometry as a broad map representation, not as the capital city."),
272:("srf_con_named_regions_pg","acbf2e2d-5738-5ed5-bff6-1cb59409679e","exact_name","medium","The GIS feature describes Purang as a tribal territory/region, while the places record is typed as a settlement. Retain the same-named area as a broad geographic representation, not as a town point.")
}
for i,(layer,uid,method,confidence,note) in OVERRIDES.items():
    p=FEATURES.get((layer,uid))
    assert p is not None, "Missing manual feature override at index "+str(i)
    c={"stem":layer,"uuid":uid,"props":p,"type":"alias"}
    PLACES[i]["geo_match"]=matched(PLACES[i],c,method,confidence,note)
    COUNTS["matched"]+=1
    if i in AMB: COUNTS["ambiguous"]-=1

REJECTED={
179:"The only same-named GIS feature is a fortification point, while this places record describes the Moonshae region/island. A fortification is not a suitable geometry substitute.",
212:"The only text match is an alternate name on the Shadovar cultural/region feature. City of Shade is a distinct flying city, so the Shadovar regional feature is not accepted as its geometry.",
297:"The only text match is an alternate name on the Aglarond regional polygon. Veltalar is a separate capital city; the regional boundary is not accepted as city geometry."
}
for i,note in REJECTED.items(): PLACES[i]["geo_match"]=geo("not_found",notes=note)

FORCED={
136:("manual_review","The record explicitly describes Halaster's meeting location as unspecified. The available information does not identify a unique Toril site or a defensible parent location."),
145:("manual_review","Aman's sitting room is an interior/private room without a securely identified parent building or unique geographic site in the available evidence."),
156:("out_of_scope","Toril is a planet-scale world object. The available GIS export contains local and regional surface/Underdark layers, not a planet-level feature."),
157:("out_of_scope","This record represents multiple Ilmater temples distributed across Toril rather than one unique geographic object or geometry."),
277:("manual_review","The record names a Sahuagin royal district, but its precise location and whether it is represented in the surface/Underdark export are not established well enough to assign a feature.")
}
for i,(status,note) in FORCED.items(): PLACES[i]["geo_match"]=geo(status,notes=note)

def find_place(name):
    key=norm(name)
    return [p for p in PLACES if any(norm(v)==key for v in [p.get("name")]+(p.get("observed_names") or []) if v)]
tier_matches=find_place("Tier Breche")
assert len(tier_matches)<=1
if tier_matches:
    tier=tier_matches[0]
else:
    tier={"id":"Tier_Breche_N7s4Q","name":"Tier Breche","observed_names":["Tier Breche","The Academy"],
          "kind_hint":"important_site","scope_hint":"underdark","historical_period":"current",
          "parent_place_id":"Menzoberranzan_e0CH5","geo_match":geo("pending")}
    assert all(p["id"]!=tier["id"] for p in PLACES)
    PLACES.append(tier)
one,many,_=find_candidates(tier)
if one: tier["geo_match"]=matched(tier,one)
elif many:
    tier["geo_match"]=geo("ambiguous",notes="Multiple plausible Underdark features match Tier Breche.",
      candidates=[{"layer_id":c["props"].get("layer_id") or c["stem"],"feature_uuid":c["uuid"],
      "matched_name":c["props"].get("name_en"),"match_confidence":"medium","reason":"Name-compatible feature; identity remains ambiguous."} for c in many])
else:
    tier["geo_match"]=geo("not_found",notes="No identity-compatible feature was found in the relevant Underdark GIS layers reviewed. The verified parent relationship to Menzoberranzan is stored separately.")

by_name=defaultdict(set)
for p in PLACES:
    for v in [p.get("name")]+(p.get("observed_names") or []):
        if v: by_name[norm(v)].add(p["id"])
def pid(name):
    found=by_name[norm(name)]
    assert len(found)==1,"Missing or ambiguous parent "+name
    return next(iter(found))

PARENTS={
100:"Silverymoon",104:"Athkatla",106:"Purskul",114:"Shoonach",127:"Citadel Umbra",
135:"Waterdeep",150:"Velen",161:"Shadowdale",170:"Parnast",175:"Cloak Wood",
177:"Helm's Hold",178:"Helm's Hold",186:"Breasal Marsh",204:"Calimport",
206:"Trades Ward",209:"Skullport",218:"Fox Ridge",221:"Cormanthor",
224:"Bakkal Sabban",225:"Shadowdale",235:"Temples District (Baldur's Gate)",
237:"Silverymoon",240:"Keltar",244:"Trades Ward",256:"Undermountain",
259:"Northbank",275:"Suzail",282:"Tier Breche",284:"Athkatla",
285:"Twilight Hall",287:"Baldur's Gate",289:"Proskur",292:"Waterdeep",
293:"Berdusk",298:"Athkatla"}
for i in range(100,300): PLACES[i]["parent_place_id"]=None
for i,name in PARENTS.items(): PLACES[i]["parent_place_id"]=pid(name)

OUTSIDE={"Northbank_3ackg":"Silverymoon_s4jnc","Skullport_txkkn":"Undermountain_ae440"}
for child,parent in OUTSIDE.items():
    p=next((x for x in PLACES if x["id"]==child),None)
    assert p is not None and p.get("parent_place_id") in (None,parent)
    p["parent_place_id"]=parent

ids=[p["id"] for p in PLACES]
assert len(ids)==len(set(ids))
idset=set(ids)
parent_map={}
for p in PLACES:
    parent=p.get("parent_place_id")
    assert parent is None or isinstance(parent,str)
    if parent is not None: assert parent in idset and parent!=p["id"]
    parent_map[p["id"]]=parent
for start in parent_map:
    seen=set(); cur=start
    while cur is not None:
        assert cur not in seen,"Cycle found at "+cur
        seen.add(cur); cur=parent_map[cur]

statuses=Counter()
for i in range(100,300):
    p=PLACES[i]; g=p["geo_match"]
    assert g["status"] in {"matched","ambiguous","not_found","out_of_scope","manual_review"}
    assert g["dataset_version"]==VERSION and "parent_place_id" in p
    statuses[g["status"]]+=1
    if g["status"]=="matched":
        assert g["layer_id"] and g["feature_uuid"] and g["matched_name"]
        assert g["match_confidence"] in {"high","medium","low"}
    elif g["status"]=="ambiguous": assert g["candidates"]
    else: assert g["layer_id"] is None and g["feature_uuid"] is None
assert sum(statuses.values())==200 and "pending" not in statuses
for c in DOC["characters"]:
    for r in c.get("place_refs") or []: assert r.get("location_id") in idset

assert DOC["characters"]==BASE_DOC["characters"]
assert len(PLACES)==len(BASE_DOC["places"])+(0 if tier_matches else 1)
OUTSIDE_I={i for i,p in enumerate(BASE_DOC["places"]) if p["id"] in OUTSIDE}
for i,old in enumerate(BASE_DOC["places"]):
    new=PLACES[i]
    if 100<=i<300:
        a,b=copy.deepcopy(old),copy.deepcopy(new)
        a.pop("geo_match",None); b.pop("geo_match",None)
        a.pop("parent_place_id",None); b.pop("parent_place_id",None)
        assert a==b,"Unexpected target field edit at "+str(i)
    elif i in OUTSIDE_I:
        a,b=copy.deepcopy(old),copy.deepcopy(new)
        a.pop("parent_place_id",None); b.pop("parent_place_id",None)
        assert a==b,"Unexpected edit on an existing parent node"
    else: assert old==new,"Out-of-scope place changed at "+str(i)
if not tier_matches:
    assert PLACES[-1]["name"]=="Tier Breche" and PLACES[-1]["geo_match"]["status"]!="pending"

PATH.write_text(json.dumps(DOC,ensure_ascii=False,indent=2)+chr(10),encoding="utf-8")
print("JSON syntax: PASS")
print("Target positions 100-299: 200")
print("Target statuses: "+json.dumps(dict(statuses),sort_keys=True))
print("GIS layers scanned: "+str(len(LAYER_COUNTS))+"; features scanned: "+str(sum(LAYER_COUNTS.values())))
print("New parent places: "+str(len(PLACES)-len(BASE_DOC["places"])))
print("Pre-existing parent links updated: "+str(len(OUTSIDE)))
print("Parent refs/cycle checks and character place_refs: PASS")
print("Out-of-scope delta checks: PASS")
