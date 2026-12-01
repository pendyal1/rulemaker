"""Transparent additive free-air timing model; no interactions or equilibrium."""
from dataclasses import dataclass, asdict
from functools import lru_cache
from itertools import combinations, product
from pathlib import Path
from statistics import median
import json, math
from .schema import Rule, RuleError

DATA=json.loads((Path(__file__).resolve().parent.parent/'data/bahrain-2024.json').read_text())
LAPS=57
FUEL=-0.045  # assumed seconds per race lap, not identifiable independently of degradation


def calibrate():
    samples={c:[] for c in ('S','H')}; residuals={}; pit_samples=[]
    for driver in DATA['drivers']:
        pits={p[0] for p in driver['pits']}
        for comp,start,end,initial in driver['stints']:
            c=comp[0]
            # Remove lap 1, in/out laps, first two laps on a stint, and extreme slow laps.
            clean=[(lap,driver['laps'][lap-1]) for lap in range(max(2,start+2),end+1) if lap not in pits and 90<driver['laps'][lap-1]<105]
            slopes=[(tb-ta)/(b-a)-FUEL for i,(a,ta) in enumerate(clean) for b,tb in clean[i+1:] if b-a>=5]
            if slopes:samples[c].append(median(slopes))
            residuals[(driver['number'],start)]=(c,initial,clean)
        for pit,_ in driver['pits']:
            # In+out pair minus two adjacent clean reference laps on either side.
            laps=driver['laps']; before=laps[max(1,pit-4):pit-1];after=laps[pit+1:pit+4]
            if before and after:pit_samples.append(laps[pit-1]+laps[pit]-median(before)-median(after))
    deg={c:round(max(.02,min(.25,median(samples[c]))),6) for c in samples}
    by_driver={}
    for (driver,start),(c,initial,clean) in residuals.items():
        if clean:by_driver.setdefault(driver,{}).setdefault(c,[]).extend(t-FUEL*lap-deg[c]*(initial+lap-start) for lap,t in clean)
    offsets=[median(v['S'])-median(v['H']) for v in by_driver.values() if 'S'in v and 'H'in v]
    soft=round(median(offsets),6)
    base=round(median(by_driver[1]['H']),6)
    return {'base_lap':base,'fuel_per_lap':FUEL,'pit_loss':round(median(pit_samples),6),
      'pace':{'S':soft,'M':round(soft/2+.8,6),'H':0.0},
      'degradation':{'S':deg['S'],'M':round((deg['S']+deg['H'])/2,6),'H':deg['H']},
      'pit_loss_samples':pit_samples,'stint_slope_samples':samples,
      'medium_assumption':'No medium laps in the retained sample. Its fresh pace is midpoint(S,H) + 0.8 s/lap and its degradation is the midpoint. This deliberately uncertain assumption is stress-tested.',
      'pit_estimator':'Median(in-lap + out-lap − median(3 preceding laps) − median(3 following laps)); pit-lane duration is recorded separately and is NOT treated as net pit loss.',
      'fit_warning':'Descriptive calibration, not causal tyre identification. Fuel burn is assumed, pace management and traffic confound estimates. No fit to medium tyres.'}

CAL=calibrate()

@dataclass(frozen=True)
class Assumptions:
    degradation: float=1.0
    pit_delta: float=0.0
    medium_delta: float=0.0
    def dict(self):return asdict(self)
    @classmethod
    def parse(cls,d):
        if d is None:return cls()
        if not isinstance(d,dict) or set(d)-{'degradation','pit_delta','medium_delta'}:raise RuleError('Unsupported assumption.')
        bounds={'degradation':(.5,1.5),'pit_delta':(-5,5),'medium_delta':(-1.5,1.5)}
        for k,v in d.items():
            if type(v) not in (int,float) or not math.isfinite(v) or not bounds[k][0]<=v<=bounds[k][1]:raise RuleError(k+' is outside the supported sensitivity range.')
        return cls(**d)

@dataclass(frozen=True)
class Strategy:
    pits: tuple
    compounds: tuple
    @property
    def lengths(self):
        edges=(0,)+self.pits+(LAPS,)
        return tuple(b-a for a,b in zip(edges,edges[1:]))
    @property
    def id(self):return '-'.join(self.compounds)+'@'+','.join(map(str,self.pits))
    def dict(self):return {'id':self.id,'pits':list(self.pits),'compounds':list(self.compounds),'lengths':list(self.lengths)}

@dataclass(frozen=True)
class Team:
    id: str
    name: str
    pace: float
    wear: float
    mission: str

TEAMS=(Team('front','Apex / front-runner',0,.90,'Minimize nominal free-air race time.'),
       Team('mid','Vector / midfield',.95,1.10,'Minimize worst-case time at +20% degradation and +3 s per stop.'),
       Team('dog','Wildcard / underdog',1.85,1.0,'Minimize nominal time plus 2 s utility penalty per stop within 2 laps of the frozen rival schedule.'))
# Historical pit-in laps from drivers 1 and 4; fixed across all rule comparisons.
RIVALS=(13,17,33,37)

def legal(strategy,rule):
    return (rule.min_stops<=len(strategy.pits)<=rule.max_stops and len(strategy.compounds)==len(strategy.pits)+1
      and all(type(x)is int and rule.pit_window[0]<=x<=rule.pit_window[1] for x in strategy.pits)
      and tuple(sorted(set(strategy.pits)))==strategy.pits
      and all(c in ('S','M','H') for c in strategy.compounds)
      and len(set(strategy.compounds))>=rule.min_compounds and set(rule.required_compounds)<=set(strategy.compounds)
      and min(strategy.lengths)>=rule.min_stint)

@lru_cache(maxsize=8)
def enumerate_strategies(rule):
    results=[]
    for n in range(rule.min_stops,rule.max_stops+1):
        compounds=[seq for seq in product(('S','M','H'),repeat=n+1) if len(set(seq))>=rule.min_compounds and set(rule.required_compounds)<=set(seq)]
        for pits in combinations(range(rule.pit_window[0],rule.pit_window[1]+1),n):
            edges=(0,)+pits+(LAPS,)
            if min(b-a for a,b in zip(edges,edges[1:]))<rule.min_stint:continue
            results.extend(Strategy(pits,seq) for seq in compounds)
    if not results:raise RuleError('No legal strategy exists under this rule.')
    return tuple(results)


def tables(team,assumptions):
    # Integrated timing for a stint; age starts at zero after each fresh set.
    table={}
    for c in ('S','M','H'):
        pace=CAL['pace'][c]+(assumptions.medium_delta if c=='M' else 0)
        deg=CAL['degradation'][c]*team.wear*assumptions.degradation
        table[c]=[n*pace+deg*n*(n-1)/2 for n in range(LAPS+1)]
    return table


def quick_time(strategy,team,assumptions,table=None):
    tab=table or tables(team,assumptions)
    return LAPS*(CAL['base_lap']+team.pace)+FUEL*LAPS*(LAPS+1)/2+sum(tab[c][n] for c,n in zip(strategy.compounds,strategy.lengths))+len(strategy.pits)*(CAL['pit_loss']+assumptions.pit_delta)


def simulate(strategy,team,assumptions,rule=None):
    if rule and not legal(strategy,rule):raise RuleError('Simulator rejected an illegal strategy.')
    times=[]; stints=[];start=1
    for c,n in zip(strategy.compounds,strategy.lengths):
        for age in range(n):
            lap=start+age
            times.append(CAL['base_lap']+team.pace+FUEL*lap+CAL['pace'][c]+(assumptions.medium_delta if c=='M' else 0)+CAL['degradation'][c]*team.wear*assumptions.degradation*age+(CAL['pit_loss']+assumptions.pit_delta if lap in strategy.pits else 0))
        stints.append({'compound':c,'start':start,'end':start+n-1,'length':n});start+=n
    cumulative=[];t=0
    for lap in times:t+=lap;cumulative.append(round(t,4))
    return {**strategy.dict(),'time':round(t,4),'lap_times':[round(x,4) for x in times],'cumulative':cumulative,'stints':stints}


def search(team,rule,assumptions):
    """One bounded optimization tool call: exhaustive over every legal integer-lap strategy."""
    candidates=enumerate_strategies(rule)
    scoring=Assumptions(assumptions.degradation*1.2,assumptions.pit_delta+3,assumptions.medium_delta) if team.id=='mid' else assumptions
    table=tables(team,scoring)
    def utility(s):
        value=quick_time(s,team,scoring,table)
        if team.id=='dog':value+=2*sum(any(abs(p-r)<=2 for r in RIVALS) for p in s.pits)
        return value
    ranked=sorted(((utility(s),s.id,s) for s in candidates),key=lambda x:(round(x[0],8),x[1]))
    score,_,best=ranked[0]
    return {'team':asdict(team),'tested':len(candidates),'search':'exhaustive, 1-lap resolution','winner':simulate(best,team,assumptions,rule),
      'score':round(score,4),'score_units':'seconds of modeled utility','alternatives':[{**s.dict(),'score':round(v,4),'time':round(quick_time(s,team,assumptions),4)} for v,_,s in ranked[1:4]],
      'optimality_gap':round(ranked[1][0]-score,6) if len(ranked)>1 else None,
      'scoring_assumptions':scoring.dict(),'fixed_rival_pits':list(RIVALS) if team.id=='dog' else []}


def metrics(results):
    winners=[r['winner'] for r in results]
    sequences=[]
    for w in winners:
        sequences.append([c for c,n in zip(w['compounds'],w['lengths']) for _ in range(n)])
    # Pairwise compound disagreement, directly interpretable: fraction of race laps on different compounds.
    disagreement=sum(sum(a!=b for a,b in zip(sequences[i],sequences[j]))/LAPS for i in range(3) for j in range(i+1,3))/3
    spread=max(w['time'] for w in winners)-min(w['time'] for w in winners)
    short=sum(sum(n<=2 for n in w['lengths']) for w in winners)
    return {'diversity':round(disagreement*100,3),'finish_spread':round(spread,3),'short_stints':short,'minimum_stint':min(min(w['lengths']) for w in winners),
      'mean_stops':round(sum(len(w['pits']) for w in winners)/3,3)}


def objective_value(m,objective):
    return m['diversity'] if objective=='diversity' else -m['finish_spread'] if objective=='close_finishes' else m['minimum_stint']
