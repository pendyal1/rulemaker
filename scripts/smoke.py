"""Verify an actual HTTP service, including original approval and revised-rule comparison."""
import argparse,json,time,urllib.request
p=argparse.ArgumentParser();p.add_argument('url');p.add_argument('--require-vertex',action='store_true');args=p.parse_args()
base=args.url.rstrip('/')
def call(path,data=None):
 raw=json.dumps(data).encode() if data is not None else None
 req=urllib.request.Request(base+path,data=raw,headers={'Content-Type':'application/json'} if data is not None else {})
 with urllib.request.urlopen(req,timeout=240) as r:return json.load(r)
def wait(job):
 for _ in range(240):
  row=call('/api/jobs/'+job['job_id'])
  if row['status']=='complete':return row['result']
  if row['status']=='failed':raise RuntimeError(row['error'])
  time.sleep(.5)
 raise TimeoutError('Job did not finish')
health=call('/health');assert health['status']=='ok'
parsed=call('/api/interpret',{'text':'Require two pit stops to encourage strategic variety.','objective':'diversity'})
assert parsed['rule']['min_stops']==parsed['rule']['max_stops']==2
if args.require_vertex:assert parsed['mode'].startswith('Vertex AI'),parsed
run=call('/api/run',{'approval_token':parsed['approval_token'],'approved':True});x=wait(run)
assert x['critic']['legal'] and len(x['original']['teams'])==3
if args.require_vertex:
 assert all(t['agent_mode']=='Gemini proposal + exhaustive verification' for t in x['original']['teams']),[(t['team']['id'],t['agent_mode'],t.get('warning')) for t in x['original']['teams']]
 assert x['critic']['agent_mode'].startswith('Gemini')
 assert x['revision']['agent_mode'].startswith('Gemini')
revised=wait(call('/api/approve-revision',{'job_id':run['job_id'],'revision_hash':x['revision_hash'],'approved':True}))
assert revised['human_approved'] and revised['critic']['legal'] and len(revised['sensitivity'])==6
print(json.dumps({'url':base,'health':health,'interpreter':parsed['mode'],'original_metrics':x['original']['metrics'],'approved_revision_metrics':revised['metrics'],'verified':'full HTTP design cycle'},indent=2))
