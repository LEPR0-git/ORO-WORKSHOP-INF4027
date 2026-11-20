"""Simple data shift illustration: compares distribution of incidents over simulated periods."""
import json,sqlite3,sys
from pathlib import Path
DB=Path('ml/outputs/oro_demo.sqlite3')
if not DB.exists():sys.exit('Seed API first: POST /api/v1/demo/seed')
db=sqlite3.connect(DB)
rows=db.execute("SELECT kind,created_at FROM reports WHERE source='simulation' ORDER BY created_at").fetchall()
if len(rows)<20:sys.exit('Not enough simulated reports')
mid=len(rows)//2
labels=['bac_plein','depot_sauvage','dechets_visibles']
def prop(chunk):return {x:sum(r[0]==x for r in chunk)/len(chunk) for x in labels}
a,b=prop(rows[:mid]),prop(rows[mid:]);diff={x:round(b[x]-a[x],4) for x in labels}
out={'mode':'SIMULATED_DATA_DRIFT','old':a,'new':b,'delta':diff,'alert':any(abs(x)>.15 for x in diff.values()),'method':'proportion difference (>0.15) demonstrator, not a validated drift test'}
p=Path('ml/outputs/drift_report.json');p.write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
