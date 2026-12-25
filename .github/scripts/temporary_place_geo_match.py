import copy, json, os, pathlib, re, subprocess, unicodedata

BASE_SHA = os.environ["BASE_SHA"]
JSON_PATH = pathlib.Path(os.environ["JSON_PATH"])
ROOT = pathlib.Path("toril-gis-geojson/layers")
VERSION = "2026-12-18_2"

MATCHES = {
0:("Gullykin_7lunc","srf_civ_populated_places_pt.geojson","07f1b359-856c-47da-b0a3-f8dbbdd680c0","exact_name",None),
2:("Western_Heartlands_vp9kf","srf_con_named_regions_pg.geojson","fc854eb1-e59d-42cc-8741-bcb15c3b58e8","exact_name",None),
3:("Cormanthor_54rm6","srf_nat_land_cover_pg.geojson","abe12b8c-9305-4de5-bd39-a1dcd8bc9a09","exact_name",None),
7:("Athkatla_wwsld","srf_civ_populated_places_pt.geojson","e162f00e-964c-4965-beb0-297280abb303","exact_name",None),
10:("Amn_3bhqt","srf_con_named_regions_pg.geojson","21d05246-f36f-4050-b706-ee4459f8f1d1","exact_name",None),
11:("Trackless_Sea_qe2d8","srf_nat_ocean_pg.geojson","3f0f606b-d6c2-4289-afce-b04bf041a390","exact_name",None),
12:("Ulatos_e7pax","srf_civ_populated_places_pt.geojson","6cb5a6e7-2ca5-4e35-9151-f32246f9ff87","exact_name",None),
14:("Kultaka_vewly","srf_civ_populated_places_pt.geojson","2cc403e4-50f2-49d8-ab6a-9472e7912e3c","exact_name",None),
15:("Palul_uwci1","srf_civ_populated_places_pt.geojson","4ed7325c-f1fa-43cf-be6c-4a42c5b385d2","exact_name",None),
16:("Nexal_qebhf","srf_civ_populated_places_pt.geojson","fa06c746-beaa-433c-bf2a-4c8c4814afa2","exact_name",None),
17:("Maztica_37mly","srf_nat_land_pg.geojson","1e1722c5-a4a3-4e8a-afd3-69adef46431d","exact_name",None),
18:("Waterdeep_w28l0","srf_civ_populated_places_pt.geojson","e37dd71f-f84a-4ba1-a21c-2c98f6ad3cc2","exact_name",None),
19:("Daggerford_39ah0","srf_civ_populated_places_pt.geojson","82948b0c-b1ec-4b31-87f0-38970ec2807d","exact_name",None),
21:("Harpshield_Castle_d2fqd","srf_civ_important_sites_pt.geojson","da2205b2-23ed-406e-a1b2-32351dd84958","contextual_match","Matched to 'Ruins of Harpshield Castle'; the source adds the descriptor 'Ruins of' while identifying the same Sword Coast castle site."),
22:("Sword_Coast_3e9kq","srf_con_named_regions_pg.geojson","e5621e05-1753-433e-b94a-1038bac7dddd","exact_name",None),
26:("Ormpetarr_vzpbd","srf_civ_populated_places_pt.geojson","36fb2195-f408-4b88-92f1-d22dff9724ef","exact_name",None),
27:("Sespech_d2lfs","srf_con_named_regions_pg.geojson","589faeb7-3523-5a0b-b010-37484f739af2","exact_name",None),
28:("Baldurs_Gate_krnvj","srf_civ_populated_places_pt.geojson","0543bb91-3dd2-43f0-aea9-889787538ad4","exact_name",None),
29:("Calaunt_gwgnp","srf_civ_populated_places_pt.geojson","a34cd8d2-1170-4614-9592-9240df127db0","exact_name",None),
30:("Sheirtalar_hl9py","srf_civ_populated_places_pt.geojson","a13c5fb9-6826-4fa8-9c5c-3d8370376bd0","exact_name",None),
31:("Milvarune_71sre","srf_civ_populated_places_pt.geojson","5123eaf5-8329-4d6e-9a55-92020963ad95","exact_name",None),
32:("Almraiven_0w2y0","srf_civ_populated_places_pt.geojson","22201675-76dd-4d04-a70f-7ca287f5f3a4","exact_name",None),
33:("Everlund_6qhaa","srf_civ_populated_places_pt.geojson","a61a1659-7b17-4d47-955c-08286e5e1ad5","exact_name",None),
34:("Huzuz_qacx5","srf_civ_populated_places_pt.geojson","5e280ce7-aff7-419b-b14a-ef9812851ba2","exact_name",None),
37:("Zakhara_1kirt","srf_nat_land_pg.geojson","b15aca2b-631c-4b5f-a26a-8024bbe08bc0","exact_name",None),
38:("Ravens_Bluff_jhz1p","srf_civ_populated_places_pt.geojson","03f54f2c-4dac-488c-9c20-23c69054f4ce","exact_name",None),
39:("the_Vast_vbgug","srf_con_named_regions_pg.geojson","7bc0874d-f4cb-485c-b824-dd1ff30910dc","exact_name",None),
40:("Dragon_Reach_1iyer","srf_nat_marine_regions_pg.geojson","4f426bfe-7042-50ef-9c7e-cc67adc6e6af","exact_name",None),
42:("Sea_of_Swords_fioi7","srf_nat_ocean_pg.geojson","31423293-c110-4bae-955d-7051a61e062a","exact_name",None),
43:("Eveningstar_cv1fl","srf_civ_populated_places_pt.geojson","4cf38176-b19d-4103-8756-e2ec13b71b89","exact_name",None),
45:("Cormyr_xtg4f","srf_con_named_regions_pg.geojson","df91d7cb-43ad-466b-9f11-7abd5e4d7653","exact_name",None),
48:("Essembra_jc3dd","srf_civ_important_sites_pt.geojson","df7127ef-3145-4cbd-ad45-0ef1242c7038","exact_name",None),
51:("Sea_of_Fallen_Stars_g09b6","srf_nat_lakes_pg.geojson","23572a9a-72a6-4b54-966b-4718a1a72235","exact_name",None),
53:("Thay_nn3e1","srf_con_named_regions_pg.geojson","1f1d3d17-ea3e-4276-9749-17ada12321c5","exact_name",None),
54:("Pirate_Isles_9zd8y","srf_nat_land_regions_pg.geojson","dd6c18ee-fbdb-517f-95dd-b5295cdc4c9e","exact_name",None),
55:("Dalelands_3szrf","srf_con_named_regions_pg.geojson","548b8349-4cef-47a8-925f-14b3bdb09a64","exact_name",None),
56:("Saerloon_7ivds","srf_civ_populated_places_pt.geojson","cbd2e024-5daf-4dd5-b28c-2579de6f534f","exact_name",None),
59:("Sembia_zh5km","srf_con_named_regions_pg.geojson","5e65c5db-82b1-488d-8e23-a0f1230c103a","exact_name",None),
63:("Underdark_03t0v","udk_con_named_regions_pg.geojson","3dc3b996-54c7-4544-86d2-ecaeda515529","exact_name",None),
64:("Airspur_egpwh","srf_civ_populated_places_pt.geojson","3f5934b5-06f7-43b0-8272-b9ab7485f8dd","exact_name",None),
68:("Faerun_qwze2","srf_nat_land_pg.geojson","0b786ca2-0cb5-413e-9e75-a7962ca03cfe","exact_name",None),
71:("Bezantur_dtql2","srf_civ_populated_places_pt.geojson","5b69fb79-bf87-4b7b-a781-bb22f0ee3162","exact_name",None),
74:("QXorlarrin_xcusz","udk_civ_important_sites_pt.geojson","d610a7aa-0c52-46b0-b30d-86ef5cf7e9ad","alternate_name","The feature explicitly lists Q'Xorlarrin as an alternate name for the Gauntlgrym site."),
79:("Silverymoon_s4jnc","srf_civ_populated_places_pt.geojson","16f47dee-5685-4185-a916-b77ac232fe10","exact_name",None),
83:("Mosstone_rsryl","srf_civ_populated_places_pt.geojson","35f82c6d-6537-4478-a130-52770def076c","exact_name",None),
84:("Tethyr_fha93","srf_con_named_regions_pg.geojson","18bd83ef-809a-4709-b0fb-7c2d5e8f4fe8","exact_name",None),
86:("Lake_of_Steam_sbxn1","srf_nat_ocean_pg.geojson","9c1c8291-015b-4798-b1bf-d0be642a6bde","exact_name","Selected the exact-named waterbody feature, not the homonymous named-region feature, because this place record represents the inland sea itself."),
87:("Maskyrs_Eye_kec24","srf_civ_populated_places_pt.geojson","046eaf0d-52c7-477e-b654-30baa886a3e0","exact_name",None),
89:("Westgate_8bp4z","srf_civ_populated_places_pt.geojson","156b98f9-625c-41a8-9d90-5e49c3653cd0","exact_name",None),
90:("Dragon_Coast_ksxc2","srf_con_named_regions_pg.geojson","5392cc5d-f851-43b2-8cbb-4ea20fbb7f9c","exact_name",None),
93:("Malatra_z9erj","srf_con_named_regions_pg.geojson","766c57cf-5ed4-4545-b69c-b052abed03f0","exact_name",None),
97:("River_Rauvin_n45ho","srf_nat_rivers_ln.geojson","a4d9c2e7-3b81-4f5a-9c6e-1d7b8e4a2f31","exact_name",None),
98:("Evermeet_jc4y4","srf_nat_land_pg.geojson","ebd926cc-22f8-4e1e-95ab-7ab91011c1af","exact_name",None),
99:("Myth_Drannor_i5fr1","srf_civ_important_sites_pt.geojson","cc1000dc-e1c3-4ca7-9ca3-1ff6c16b0fd3","exact_name",None),
}

OOS = {
50:("Myth_Nantar_uj0wr","Myth Nantar is an aquatic city beneath the Sea of Fallen Stars. This export contains surface and Underdark layers but no undersea settlement layer."),
82:("Elfsongs_unofficial_sailors_bank_1u8yf","The unofficial sailors' bank is an informal service associated with Elfsong Tavern, not a separately mappable geographic feature."),
88:("Maskyrs_Eye_village_council_3ph57","A village council is an institution, not an independently mappable geographic feature."),
}
GENERIC = "No identity-compatible feature was found in the relevant surface and Underdark GIS layers reviewed. Similar, broader, nearby, or differently typed features were not accepted as substitutes."
NOT_FOUND = {
1:("Temple_of_Yondalla_and_Alvanhendars_Fine_Wines_6vci5",GENERIC),
4:("Morvaeril_Manor_fy8ul",GENERIC),
5:("Morvaeril_Manor_catacombs_qzxxm",GENERIC),
6:("Interior_Faerun_hdg4c",GENERIC),
8:("Temple_of_Lathander_Athkatla_xxcui",GENERIC),
9:("Temple_District_k4t8s",GENERIC),
13:("Payit_dvfqe",GENERIC),
20:("Morninglow_Tower_uxwj4",GENERIC),
23:("Driftwood_Tavern_b8br3",GENERIC),
24:("Margaster_estate_zayev",GENERIC),
25:("Sword_Coast_North_ue4j5","The dataset includes the broader Sword Coast region but no distinct Sword Coast North feature; the broader region is not treated as an identity match."),
35:("Grand_Caliphs_Palace_p250h",GENERIC),
36:("Cities_of_the_Heart_9kmw2",GENERIC),
41:("City_of_Caverns_vlyqj",GENERIC),
44:("The_Lonesome_Tankard_Inn_and_Tavern_8abv5",GENERIC),
46:("Haunted_Halls_of_Eveningstar_w3k41",GENERIC),
47:("Heartlands_b66bp","The dataset includes Western Heartlands, but the generic Heartlands label does not establish that it is the same region."),
49:("Battledale_9j3mh",GENERIC),
52:("Old_Empires_joush",GENERIC),
57:("Tower_of_Mystery_uxqp8",GENERIC),
58:("Temple_of_Mystra_wcp89",GENERIC),
60:("Skullport_txkkn",GENERIC),
61:("Hobbled_Lamia_9g4bz",GENERIC),
62:("Lower_Port_29r7f",GENERIC),
65:("Akanul_zynod",GENERIC),
66:("Airspur_weapons_market_gia30",GENERIC),
67:("Eastern_Faerun_qacj6",GENERIC),
69:("Vale_of_Lost_Voices_649yz",GENERIC),
70:("House_Ursequarra_enclave_vwh7e",GENERIC),
72:("Temple_of_Umberlee_Bezantur_xuqhz",GENERIC),
73:("Unapproachable_East_ml1wh",GENERIC),
75:("Fell_Fortress_o0gjg",GENERIC),
76:("Silver_Marches_o6z69",GENERIC),
77:("Swordsfall_House_qneeo",GENERIC),
78:("Northbank_3ackg","Silverymoon is mapped, but no separate Northbank district feature was found; the city point is not used as a substitute."),
80:("North_Faerun_6bjbz",GENERIC),
81:("Elfsong_Tavern_bc9uh",GENERIC),
85:("Rumnthoryghs_Welcoming_House_ztcia",GENERIC),
91:("Eastern_Heartlands_9hah9","The mapped Western Heartlands feature is a different region and was not treated as an identity match."),
92:("Kuong_Kingdom_u0f9m",GENERIC),
94:("Kataburi_furqw",GENERIC),
95:("Rippling_Grass_iyhuo",GENERIC),
96:("Buyan_l1mmi",GENERIC),
}

RELEVANT_FILES = [
"srf_civ_important_sites_pt.geojson","srf_civ_pathways_ln.geojson","srf_civ_populated_places_pt.geojson",
"srf_civ_structures_ln.geojson","srf_con_named_regions_pg.geojson","srf_nat_lake_islands_pg.geojson",
"srf_nat_lakes_pg.geojson","srf_nat_land_pg.geojson","srf_nat_land_cover_pg.geojson",
"srf_nat_land_regions_pg.geojson","srf_nat_landmarks_pt.geojson","srf_nat_linear_landmarks_ln.geojson",
"srf_nat_marine_regions_pg.geojson","srf_nat_ocean_pg.geojson","srf_nat_rivers_ln.geojson","srf_nat_sea_ice_pg.geojson",
"udk_civ_important_sites_pt.geojson","udk_civ_populated_places_pt.geojson","udk_con_named_regions_pg.geojson",
"udk_nat_domains_pg.geojson","udk_nat_lakes_pg.geojson","udk_nat_landforms_pg.geojson","udk_nat_landmarks_pt.geojson",
"udk_nat_rivers_ln.geojson","udk_nat_tunnels_ln.geojson","udk_nat_underground_cover_pg.geojson",
]

def norm(value):
    value = unicodedata.normalize("NFKD", str(value or ""))
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = value.lower().replace("&", " and ").replace("’", "'").replace(chr(96), "'")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", value)).strip()

baseline_bytes = subprocess.run(["git","show",f"{BASE_SHA}:{JSON_PATH.as_posix()}"],check=True,capture_output=True).stdout
baseline = json.loads(baseline_bytes.decode("utf-8"))
assert JSON_PATH.read_bytes() == baseline_bytes, "Working JSON differs from baseline."
assert isinstance(baseline.get("characters"), list) and isinstance(baseline.get("places"), list)
assert len(baseline["characters"]) == 19622 and len(baseline["places"]) == 1070
assert len(MATCHES) == 54 and len(NOT_FOUND) == 43 and len(OOS) == 3
assert set(MATCHES) | set(NOT_FOUND) | set(OOS) == set(range(100))
assert not (set(MATCHES)&set(NOT_FOUND) or set(MATCHES)&set(OOS) or set(NOT_FOUND)&set(OOS))

doc = copy.deepcopy(baseline)
places = doc["places"]
all_ids = [p.get("id") for p in places]
assert len(all_ids) == len(set(all_ids)), "Duplicate place IDs."
for i in range(100):
    assert places[i].get("geo_match", {}).get("status") == "pending", f"Index {i} is not pending."
for i, (expected_id, *_rest) in {**MATCHES, **NOT_FOUND, **OOS}.items():
    assert places[i].get("id") == expected_id, f"Unexpected place ID at index {i}."

feature_index = {}
exact_names = set()
for filename in RELEVANT_FILES:
    path = ROOT / filename
    assert path.is_file(), f"Missing GIS layer: {filename}"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data.get("type") == "FeatureCollection", f"Bad GeoJSON type: {filename}"
    default_layer = path.stem
    for feature in data.get("features", []):
        props = feature.get("properties") or {}
        uuid = props.get("uuid")
        layer_id = props.get("layer_id") or default_layer
        if uuid:
            key = (layer_id, uuid)
            assert key not in feature_index, f"Duplicate GIS UUID key: {key}"
            feature_index[key] = (filename, props)
        for field in ("name_en","name_alt_en_str","label_en","name_abb_en","name_ru","name_alt_ru_str","label_ru","name_abb_ru"):
            raw = props.get(field)
            if raw:
                for token in re.split(r"[;,|]", str(raw)):
                    if norm(token):
                        exact_names.add(norm(token))

used = set()
for i, (expected_id, filename, uuid, method, note) in MATCHES.items():
    record = places[i]
    layer = pathlib.Path(filename).stem
    source = feature_index.get((layer, uuid))
    assert source is not None, f"GIS feature {uuid} missing in {filename}."
    source_file, props = source
    assert props.get("uuid") == uuid
    assert (props.get("layer_id") or layer) == layer
    assert (layer, uuid) not in used, "Same GIS feature assigned to multiple places."
    used.add((layer, uuid))
    matched_name = props.get("name_en") or props.get("label_en")
    assert matched_name
    record["geo_match"] = {
        "status":"matched","dataset_version":VERSION,
        "layer_id":props.get("layer_id") or layer,"feature_uuid":props["uuid"],
        "matched_name":matched_name,"match_method":method,"match_confidence":"high",
        "source_needs_review":props.get("needs_review"),
        "source_review_notes":props.get("review_notes") or None,
        "match_notes":note,"candidates":[],
    }

for i, (expected_id, note) in NOT_FOUND.items():
    record = places[i]
    names = {norm(record.get("name"))}
    names.update(norm(x) for x in record.get("observed_names",[]) if x)
    assert not (names & exact_names), f"Exact/normalized GIS name found for {expected_id}."
    record["geo_match"] = {
        "status":"not_found","dataset_version":VERSION,"layer_id":None,
        "feature_uuid":None,"matched_name":None,"match_method":None,"match_confidence":None,
        "source_needs_review":None,"source_review_notes":None,"match_notes":note,"candidates":[],
    }

for i, (expected_id, note) in OOS.items():
    places[i]["geo_match"] = {
        "status":"out_of_scope","dataset_version":VERSION,"layer_id":None,
        "feature_uuid":None,"matched_name":None,"match_method":None,"match_confidence":None,
        "source_needs_review":None,"source_review_notes":None,"match_notes":note,"candidates":[],
    }

def strip_geo(place):
    result = copy.deepcopy(place)
    result.pop("geo_match", None)
    return result

assert doc.keys() == baseline.keys()
assert doc["characters"] == baseline["characters"]
assert [p.get("id") for p in doc["places"]] == all_ids
for i in range(100):
    assert strip_geo(doc["places"][i]) == strip_geo(baseline["places"][i]), f"Non-geo_match field changed at index {i}."
for i in range(100, len(places)):
    assert doc["places"][i] == baseline["places"][i], f"Place outside scope changed at index {i}."
valid_ids = set(all_ids)
for character in doc["characters"]:
    for ref in character.get("place_refs", []):
        assert ref.get("location_id") in valid_ids, f"Dangling place reference: {ref.get('location_id')}"

counts = {}
for p in doc["places"][:100]:
    status = p["geo_match"]["status"]
    counts[status] = counts.get(status, 0) + 1
    gm = p["geo_match"]
    if status == "matched":
        assert gm["layer_id"] and gm["feature_uuid"] and gm["matched_name"]
        assert gm["match_confidence"] in ("high","medium","low")
    else:
        assert gm["layer_id"] is None and gm["feature_uuid"] is None and gm["matched_name"] is None
        assert gm["match_notes"] and gm["candidates"] == []
assert counts == {"matched":54,"not_found":43,"out_of_scope":3}, counts
serialized = json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
json.loads(serialized)
JSON_PATH.write_text(serialized, encoding="utf-8")
needs_review = sum(1 for p in places[:100] if p["geo_match"]["status"]=="matched" and p["geo_match"]["source_needs_review"] is True)
print("Source features indexed:",len(feature_index))
print("Matched:",counts["matched"],"not_found:",counts["not_found"],"out_of_scope:",counts["out_of_scope"])
print("Matched features with source needs_review=true:",needs_review)
print("First-100 scope and geo_match-only validation: PASS")
