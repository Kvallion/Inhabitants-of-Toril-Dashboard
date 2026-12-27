import copy,json,re,subprocess
from pathlib import Path
BASE="8fd564d9e78968d9c4dae20760ce491b7dffe7ef"
BRANCH="batch-77-rebased-current-main-20261227"
FILE="Toril-Codex-portable/data/Inhabitants-of-Toril.json"
PATCH=".github/batch-77-patch.json"
WF=".github/workflows/temporary-large-json-update.yml"
SCRIPT=".github/run_batch77_surgical.py"
A,B=2280,2310
def git(*a): return subprocess.check_output(["git",*a],text=True).strip()
def arr(text,key):
 m=re.search('"'+re.escape(key)+r'"\s*:\s*\[',text); assert m,key
 op=text.index("[",m.start()); dec=json.JSONDecoder(); spans=[]; i=op+1
 while True:
  while text[i].isspace(): i+=1
  if text[i]=="]": return spans,i
  v,e=dec.raw_decode(text,i); spans.append((i,e)); i=e
  while text[i].isspace(): i+=1
  if text[i]==",": i+=1; continue
  assert text[i]=="]",(key,i,text[i])
  return spans,i
def indent(text,pos):
 line=text.rfind("\n",0,pos)+1; s=text[line:pos]; assert not s.strip(); return s
def dump(obj,ind): return json.dumps(obj,ensure_ascii=False,indent=2).replace("\n","\n"+ind)

assert git("branch","--show-current")==BRANCH
base_raw=subprocess.check_output(["git","show",f"{BASE}:{FILE}"]).decode()
base=json.loads(base_raw); staged=json.loads(Path(FILE).read_text())
assert staged["life_extension_methods_catalog"]==base["life_extension_methods_catalog"]
bc,ec=base["characters"],staged["characters"]
assert len(bc)==len(ec)==19622
assert [x["id_name"] for x in bc[A:B]]==[x["id_name"] for x in ec[A:B]]
assert all(x.get("processing_status")=="unprocessed" and "batch_id" not in x for x in bc[A:B])
records=copy.deepcopy(ec[A:B])
assert len(records)==30 and all(x["batch_id"]==77 for x in records)
assert sum(x["processing_status"]=="processed" for x in records)==24
assert sum(x["processing_status"]=="needs_review" for x in records)==6
bp={x["id"]:x for x in base["places"]}; ep={x["id"]:x for x in staged["places"]}
new=[copy.deepcopy(x) for x in staged["places"] if x["id"] not in bp]
assert len(new)==17
updates={}
for pid,old in bp.items():
 now=ep[pid]; changed=[k for k in old if old[k]!=now.get(k)]
 if changed:
  assert set(changed)<={"historical_period","parent_place_id"},(pid,changed)
  updates[pid]=copy.deepcopy(now)
assert len(updates)==4

cs,cc=arr(base_raw,"characters"); ps,pc=arr(base_raw,"places")
assert len(cs)==len(bc) and len(ps)==len(bp)
edits=[]
for i in range(A,B):
 s,e=cs[i]; edits.append((s,e,dump(records[i-A],indent(base_raw,s))))
pidx={p["id"]:i for i,p in enumerate(base["places"])}
for pid,obj in updates.items():
 s,e=ps[pidx[pid]]; edits.append((s,e,dump(obj,indent(base_raw,s))))
last_s,last_e=ps[-1]; ind=indent(base_raw,last_s)
ins=",\n"+ind+(",\n"+ind).join(dump(x,ind) for x in new)
edits.append((last_e,last_e,ins))
result=base_raw
for s,e,repl in sorted(edits,key=lambda x:(x[0],x[1]),reverse=True):
 result=result[:s]+repl+result[e:]
out=json.loads(result)
assert out["characters"][A:B]==records and len(out["places"])==len(bp)+17
ncs,_=arr(result,"characters"); nps,_=arr(result,"places")
for i in range(len(bc)):
 if not A<=i<B:
  s,e=ncs[i]; x,y=cs[i]; assert result[s:e]==base_raw[x:y],("raw character",i)
for pid,i in pidx.items():
 if pid not in updates:
  s,e=nps[i]; x,y=ps[i]; assert result[s:e]==base_raw[x:y],("raw place",pid)
places={x["id"]:x for x in out["places"]}
for r in records:
 for ref in r["place_refs"]: assert ref["location_id"] in places,(r["id_name"],ref["location_id"])
 for k in ("avg_estimated_lifespan","max_estimated_lifespan"):
  assert "lifespan" in r[k] and "potential_end_dr" in r[k]
 assert r["wealth_level"] and 1<=r["power_tier"]<=7 and 1<=r["domination_level"]<=100
roots={x["location_id"] for r in records for x in r["place_refs"]}|{x["id"] for x in new}|set(updates)
state=set(); done=set()
def walk(pid,path):
 assert pid in places,pid
 if pid in state: raise AssertionError("parent cycle "+str(path+[pid]))
 if pid in done:return
 state.add(pid); par=places[pid].get("parent_place_id")
 if par: walk(par,path+[pid])
 state.remove(pid); done.add(pid)
for pid in roots:walk(pid,[])
Path(FILE).write_text(result)
assert json.loads(Path(FILE).read_text())==out
Path(PATCH).unlink(missing_ok=True);Path(WF).unlink(missing_ok=True);Path(SCRIPT).unlink(missing_ok=True)
subprocess.run(["git","config","user.name","github-actions[bot]"],check=True)
subprocess.run(["git","config","user.email","41898282+github-actions[bot]@users.noreply.github.com"],check=True)
subprocess.run(["git","add","--",FILE],check=True)
subprocess.run(["git","add","-u","--",PATCH,WF,SCRIPT],check=True)
names=git("diff","--cached","--name-only").splitlines()
assert names==sorted([FILE,PATCH,WF,SCRIPT]),names
subprocess.run(["git","diff","--cached","--check"],check=True)
subprocess.run(["git","commit","-m","Enrich Batch 77 characters and places"],check=True)
changed=git("diff","--name-only",f"{BASE}...HEAD").splitlines()
assert changed==[FILE],changed
subprocess.run(["git","diff","--check",f"{BASE}...HEAD"],check=True)
print(json.dumps({"batch":77,"processed":24,"needs_review":6,"new_places":len(new),
 "updated_places":len(updates),"place_refs":sum(len(r["place_refs"]) for r in records),
 "parent_closure_count":len(done),"characters":len(out["characters"]),"places":len(out["places"]),
 "raw_outside_characters_preserved":len(bc)-30,"raw_outside_places_preserved":len(bp)-7,
 "changed_files_vs_base":changed}))
subprocess.run(["git","push","origin",f"HEAD:refs/heads/{BRANCH}"],check=True)
