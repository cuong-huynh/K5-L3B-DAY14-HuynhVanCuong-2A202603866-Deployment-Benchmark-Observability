import json
import re
import sys

best = None
mx = 0.0
for line in sys.stdin:
    if "llm_ms" not in line:
        continue
    m = re.search(r"\{.*\}", line)
    if not m:
        continue
    try:
        obj = json.loads(m.group(0))
    except json.JSONDecodeError:
        continue
    ms = float(obj.get("llm_ms") or 0)
    if ms > mx:
        mx = ms
        best = obj.get("trace_id")
print(f"{best or ''}\t{mx}")
