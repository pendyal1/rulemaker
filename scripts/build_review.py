"""Generate a portable UI review from simulator outputs, explicitly labeled as fixture playback."""
from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.model import DATA,CAL
from app.schema import BASELINE
from app.server import fingerprint
root=Path(__file__).resolve().parents[1]
rows=json.loads((root/'tests/fixtures/scenarios.json').read_text())
for row in rows:
 row['experiment']['revision_hash']=fingerprint(row['experiment']['revision'])
config={'baseline':BASELINE.dict(),'calibration':CAL,'data':DATA,'vertex_enabled':False,'model':'gemini-3.5-flash-lite'}
js=(root/'static/app.js').read_text()
start=js.index('async function api(');end=js.index('\nfunction summary',start)
review=r'''const REVIEW_ROWS=__ROWS__; const REVIEW_CONFIG=__CONFIG__; let reviewChoice=null,reviewPhase='original';
async function api(path,data){
 if(path==='/api/config')return REVIEW_CONFIG;
 if(path==='/api/interpret'){
  reviewChoice=REVIEW_ROWS.find(row=>row.text===data.text&&row.objective===data.objective);
  if(!reviewChoice)throw new Error(data.text.includes('20 and 25')?'Infeasible: two stops in laps 20–25 cannot satisfy a 10-lap minimum stint.':'This portable review supports the three exact scenario buttons only. Start the Python server for new rule searches.');
  return {rule:reviewChoice.experiment.rule,mode:'Portable review / recorded simulator outputs',warning:'No live API or Gemini call. Exact scenario replay only.',explanation:'Review the structured rule. These outputs were produced by the Python engine and independently checked by dynamic programming.',approval_token:'fixture',objective:data.objective,assumptions:reviewChoice.experiment.assumptions};
 }
 if(path==='/api/run'){if(!data.approved)throw new Error('Approval required');reviewPhase='original';return {job_id:'fixture-original'};}
 if(path==='/api/approve-revision'){if(!data.approved)throw new Error('Approval required');reviewPhase='revised';return {job_id:'fixture-revised'};}
 if(path.startsWith('/api/jobs/'))return {status:'complete',events:[{message:'Recorded exhaustive engine result loaded for portable UI review',elapsed:0}],result:reviewPhase==='original'?reviewChoice.experiment:reviewChoice.revised};
 throw new Error('Unknown review action');
}
'''.replace('__ROWS__',json.dumps(rows,separators=(',',':'))).replace('__CONFIG__',json.dumps(config,separators=(',',':')))
js=js[:start]+review+js[end:]
js+='\n["degradation","pit-delta","medium-delta"].forEach(id=>(document.getElementById(id).disabled=true,document.getElementById(id).dataset.reviewLocked="true"));'
html=(root/'static/index.html').read_text().replace('<link rel="stylesheet" href="/style.css"><script defer src="/app.js"></script>','<style>'+(root/'static/style.css').read_text()+'</style>').replace('<link rel="icon" href="/mark.svg" type="image/svg+xml">','')
html=html.replace('<body>','<body><div style="padding:12px 20px;background:#252942;color:white;font:13px ui-monospace;text-align:center">PORTABLE REVIEW · 3 recorded simulator scenarios · No live cloud or Gemini calls</div>')
html=html.replace('</body>','<script>'+js.replace('</script','<\\/script')+'</script></body>')
out=root/'docs/rulemaker-review.html';out.write_text(html)
print(out)
