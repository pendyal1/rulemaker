"""Reproducible demonstrations with an independent dynamic-programming oracle."""
import json,math,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.schema import Rule,BASELINE
from app.model import Assumptions,TEAMS,CAL,FUEL,objective_value
from app.agents import run_experiment,compare_revision

SCENARIOS=[('two-stop-mandate','Require two pit stops to encourage strategic variety.','diversity',Rule(2,2)),
 ('all-compounds','Require two stops and all three compounds.','meaningful_stints',Rule(2,2,('H','M','S'),3)),
 ('one-stop-window','Require one stop between laps 20 and 40 with a minimum stint of 10 laps.','close_finishes',Rule(1,1,(),2,(20,40),10))]

def independent_optimum(team,rule,a):
    """DP on (race lap, stints, compound bitmask), not the production enumerator or timing functions."""
    if team.id=='mid':a=Assumptions(a.degradation*1.2,a.pit_delta+3,a.medium_delta)
    dp={(0,0,0):0.0}
    for stints in range(1,rule.max_stops+2):
        for (start,count,mask),value in list(dp.items()):
            if count!=stints-1:continue
            for end in range(start+rule.min_stint,58):
                if end<57 and not rule.pit_window[0]<=end<=rule.pit_window[1]:continue
                for i,c in enumerate('SMH'):
                    # Sum individual race laps. No production Strategy or tables used.
                    increment=sum(CAL['base_lap']+team.pace+FUEL*lap+CAL['pace'][c]+(a.medium_delta if c=='M' else 0)+CAL['degradation'][c]*team.wear*a.degradation*(lap-start-1) for lap in range(start+1,end+1))
                    if end<57:
                        increment+=CAL['pit_loss']+a.pit_delta
                        if team.id=='dog' and any(abs(end-r)<=2 for r in (13,17,33,37)):increment+=2
                    key=(end,stints,mask|(1<<i));dp[key]=min(dp.get(key,math.inf),value+increment)
    req=sum(1<<'SMH'.index(c) for c in rule.required_compounds)
    return min(v for (end,stints,mask),v in dp.items() if end==57 and rule.min_stops<=stints-1<=rule.max_stops and bin(mask).count('1')>=rule.min_compounds and mask&req==req)

def main():
    out=[]
    for key,text,objective,rule in SCENARIOS:
        x=run_experiment(rule,objective,Assumptions());checks=[]
        for team,result in zip(TEAMS,x['original']['teams']):
            oracle=independent_optimum(team,rule,Assumptions());difference=abs(result['score']-oracle)
            assert difference<.00011,(key,team.id,difference)
            checks.append({'team':team.id,'independent_dp_optimum':round(oracle,6),'exhaustive_utility':result['score'],'absolute_error':difference})
        if key=='two-stop-mandate':
            # Adding an already-selected constraint must not change any clock or metric.
            assert [r['winner']['id'] for r in x['original']['teams']]==[r['winner']['id'] for r in x['baseline']['teams']]
        if key=='all-compounds':assert all(set(r['winner']['compounds'])=={'S','M','H'} for r in x['original']['teams'])
        if key=='one-stop-window':assert all(len(r['winner']['pits'])==1 and 20<=r['winner']['pits'][0]<=40 and min(r['winner']['lengths'])>=10 for r in x['original']['teams'])
        revised=compare_revision(x) if x['revision'] else None
        out.append({'id':key,'text':text,'objective':objective,'experiment':x,'revised':revised,'independent_checks':checks})
        print(key,x['original']['metrics'],'revision',x['revision']['label'] if x['revision'] else None,flush=True)
    destination=Path(__file__).resolve().parents[1]/'tests/fixtures/scenarios.json';destination.parent.mkdir(exist_ok=True);destination.write_text(json.dumps(out,indent=2))
    print('Saved',destination)
if __name__=='__main__':main()
