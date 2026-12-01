"""Strict closed-world schema. All race rules in this project are hypothetical."""
from dataclasses import dataclass, asdict
import re

class RuleError(ValueError):
    pass

@dataclass(frozen=True)
class Rule:
    min_stops: int = 1
    max_stops: int = 2
    required_compounds: tuple = ()
    min_compounds: int = 2
    pit_window: tuple = (1, 56)
    min_stint: int = 1

    def dict(self):
        d = asdict(self)
        return {k:list(v) if isinstance(v,tuple) else v for k,v in d.items()}

    @classmethod
    def parse(cls, data):
        if not isinstance(data,dict): raise RuleError('Rule must be an object.')
        fields = {'min_stops','max_stops','required_compounds','min_compounds','pit_window','min_stint'}
        if set(data) != fields: raise RuleError('Provide exactly these fields: '+', '.join(sorted(fields)))
        for key in ['min_stops','max_stops','min_compounds','min_stint']:
            if type(data[key]) is not int: raise RuleError(key+' must be an integer, not a boolean or fraction.')
        lo,hi=data['min_stops'],data['max_stops']
        if not 0<=lo<=hi<=2: raise RuleError('Supported stop counts are 0–2; minimum cannot exceed maximum.')
        if not 1<=data['min_compounds']<=3: raise RuleError('Use 1–3 distinct dry compounds.')
        if not 1<=data['min_stint']<=57: raise RuleError('Minimum stint must be 1–57 laps.')
        req=data['required_compounds']; window=data['pit_window']
        if not isinstance(req,(list,tuple)) or any(x not in ('S','M','H') for x in req) or len(set(req))!=len(req):
            raise RuleError('Required compounds must be a unique list drawn from S, M, H.')
        if not isinstance(window,(list,tuple)) or len(window)!=2 or any(type(x) is not int for x in window) or not 1<=window[0]<=window[1]<=56:
            raise RuleError('Pit window must be two inclusive pit-in laps from 1 to 56.')
        if max(data['min_compounds'],len(req))>hi+1: raise RuleError('Too few stints to use the required compounds.')
        # Exact temporal feasibility including first AND last stint, for every possible stop count.
        feasible=False
        from itertools import combinations
        for n in range(lo,hi+1):
            for pits in combinations(range(window[0],window[1]+1),n):
                edges=(0,)+pits+(57,)
                if min(b-a for a,b in zip(edges,edges[1:]))>=data['min_stint']: feasible=True; break
            if feasible: break
        if not feasible: raise RuleError('No feasible strategy: stop count, window and minimum stint contradict each other.')
        return cls(lo,hi,tuple(sorted(req)),data['min_compounds'],tuple(window),data['min_stint'])

BASELINE=Rule()
OBJECTIVES={'diversity','close_finishes','meaningful_stints'}

# These intentionally limited sentences keep offline demos honest. Vertex handles varied language online.
PRESETS={
 'Require two pit stops to encourage strategic variety.':Rule(2,2),
 'Require two stops and all three compounds.':Rule(2,2,('H','M','S'),3),
 'Require two stops between laps 20 and 25 with a minimum stint of 10 laps.':None,
}

def offline_interpret(text):
    if text in PRESETS:
        rule=PRESETS[text]
        if rule is None: raise RuleError('Infeasible: two stops between laps 20–25 cannot be separated by 10 laps.')
        return rule
    # Deliberately narrow, anchored grammar; unknown clauses must never silently disappear.
    t=text.lower().strip().rstrip('.')
    t=re.sub(r'\bzero\b','0',t);t=re.sub(r'\bone\b','1',t);t=re.sub(r'\btwo\b','2',t);t=re.sub(r'\bthree\b','3',t)
    m=re.fullmatch(r'require (\d+) (?:pit )?stops?(?: and (?:use )?(all three compounds|soft and hard))?(?: between laps (\d+) and (\d+))?(?: with a minimum stint of (\d+) laps)?',t)
    if not m: raise RuleError('Offline interpreter supports the example sentences and “Require N stops [and all three compounds] [between laps A and B] [with a minimum stint of N laps]”. Other language needs Vertex AI. DRS, points, wet tyres, penalties and safety-car rules are unsupported.')
    n=int(m[1]); d=BASELINE.dict();d.update(min_stops=n,max_stops=n)
    if m[2]: d.update(required_compounds=['S','M','H'] if m[2]=='all three compounds' else ['S','H'],min_compounds=3 if m[2]=='all three compounds' else 2)
    if n==0 and not m[2]: d['min_compounds']=1
    if m[3]:d['pit_window']=[int(m[3]),int(m[4])]
    if m[5]:d['min_stint']=int(m[5])
    return Rule.parse(d)
