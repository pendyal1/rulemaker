"""Re-fetch only the small attributed OpenF1 projection used by the model."""
import datetime,hashlib,json,time,urllib.request
from pathlib import Path
root=Path(__file__).resolve().parents[1]
file=root/'data/bahrain-2024.json';previous=json.loads(file.read_text());sources=previous['sources']
def get(url):
 with urllib.request.urlopen(url,timeout=30) as response:rows=json.load(response)
 if not isinstance(rows,list) or not rows:raise RuntimeError('Missing data at '+url)
 time.sleep(.4)
 return rows
session=get(sources[0])[0];assert session['session_key']==9472
stints=get(sources[4]);pits=get(sources[5]);drivers=[]
for old,url in zip(previous['drivers'],sources[1:4]):
 rows=sorted(get(url),key=lambda x:x['lap_number']);num=old['number']
 assert [r['lap_number'] for r in rows]==list(range(1,len(rows)+1))
 ss=sorted([s for s in stints if s['driver_number']==num],key=lambda s:s['stint_number'])
 ps=sorted([p for p in pits if p['driver_number']==num],key=lambda p:p['lap_number'])
 assert len(ss)==3 and len(ps)==2
 assert [r['lap_number'] for r in rows if r['is_pit_out_lap']]==[p['lap_number']+1 for p in ps]
 drivers.append({'number':num,'name':old['name'],'stints':[[s['compound'],s['lap_start'],s['lap_end'],s['tyre_age_at_start']] for s in ss],
  'pits':[[p['lap_number'],p.get('lane_duration',p.get('pit_duration'))] for p in ps],'laps':[r['lap_duration'] for r in rows]})
assert [len(d['laps']) for d in drivers]==[57,57,56]
previous.update(drivers=drivers,retrieved_utc=datetime.datetime.now(datetime.timezone.utc).date().isoformat())
file.write_text(json.dumps(previous,indent=2)+'\n')
(root/'data/SHA256SUMS').write_text(hashlib.sha256(file.read_bytes()).hexdigest()+'  bahrain-2024.json\n')
print('Refreshed 170 lap records, 9 stints, 6 pit records. Re-run validation before accepting changed data.')
