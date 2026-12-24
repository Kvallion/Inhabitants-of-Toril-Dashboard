import glob
import json
import os
import re

with open("current.json", "r", encoding="utf-8") as f:
    current_data = json.load(f)

characters = current_data.get("characters", current_data) if isinstance(current_data, dict) else current_data

char_index = {}
for idx, item in enumerate(characters):
    key = item.get("id_name") or item.get("wiki_link")
    if key:
        char_index[key] = idx

batch_files = sorted(glob.glob("*batch*.json"))
used_batches = set()

for filepath in batch_files:
    if os.path.basename(filepath) == "current_pFNMeI.json":
        continue
    
    match = re.search(r"batch(\d+)", filepath, re.IGNORECASE)
    batch_num = match.group(1) if match else filepath
    
    with open(filepath, "r", encoding="utf-8") as f:
        batch_data = json.load(f)
        
    batch_items = batch_data.get("characters", batch_data) if isinstance(batch_data, dict) else batch_data
    
    for item in batch_items:
        if item.get("processing_status") == "processed":
            key = item.get("id_name") or item.get("wiki_link")
            if key in char_index:
                idx = char_index[key]
                if characters[idx].get("processing_status") == "unprocessed":
                    characters[idx] = item
                    used_batches.add(batch_num)

if isinstance(current_data, dict) and "characters" in current_data:
    current_data["characters"] = characters
else:
    current_data = characters

with open("current_updated.json", "w", encoding="utf-8") as f:
    json.dump(current_data, f, ensure_ascii=False, indent=2)

total_processed = sum(1 for c in characters if c.get("processing_status") == "processed")
sorted_batches = ",".join(sorted(used_batches, key=lambda x: int(x) if x.isdigit() else x))

print(f"Батчи ({sorted_batches}) всего {total_processed}")