# SPDX-License-Identifier: GPL-3.0-only
"""Within-program comparisons of nonexclusive domain labels. Standard library only."""
import argparse, csv, json, itertools
from collections import Counter
from pathlib import Path
from routes import read,save,domains,fields,phases,has_ai
def analyse(data,out,exclude_title):
    out.mkdir(exist_ok=True,parents=True)
    rec=read(data/'courses.csv')
    frame=read(data/'programs.csv')
    scenarios={
      'Full':rec,
      'No additions':[c for c in rec if c['Record_Origin']!='confirmed_omission'],
      'Period restriction':[c for c in rec if c['Evidence_Period_State']!='unresolved_period'],
      'Title restriction':[c for c in rec if c['Course_Title'].strip()!=exclude_title.strip()],
      'Worksheet codes only':[c for c in rec if c['Coding_Provenance']=='original_human_workbook']}
    summary=[];allpairs=[];sensitivity=[]
    for name,rows in scenarios.items():
        col={}
        for d in domains:
            sub=[r for r in rows if r[d]=='1']
            paths={}
            for r in sub:paths.setdefault(r['Program_ID'],set()).add(r['Requirement_State'])
            routes=Counter('required' if fields[0] in s else 'unknown' if fields[-1] in s else 'other' for s in paths.values())
            col[d]=dict(listed=len(paths),required=routes['required'],other=routes['other'],unknown=routes['unknown'])
            sensitivity.append(dict(scenario=name,domain=d,**col[d]))
        for x,y in itertools.combinations(domains,2):
            counts=Counter()
            for p in frame:
                courses=[c for c in rows if c['Program_ID']==p['Program_ID']]
                # Pairs are ordered by domain, never by calendar year.
                pair=[(a,b) for a,b in itertools.product(courses,repeat=2) if a[x]=='1' and b[y]=='1']
                if not pair: continue
                diff=[(a,b) for a,b in pair if a['Course_ID']!=b['Course_ID']]
                req=[(a,b) for a,b in pair if a['Requirement_State']==b['Requirement_State']==fields[0]]
                reqdiff=[(a,b) for a,b in req if a['Course_ID']!=b['Course_ID']]
                exclusive=[(a,b) for a,b in req if a[y]==b[x]=='0']
                eligible=[(a,b) for a,b in diff if a['Training_Phase'] and b['Training_Phase']]
                linked=[(a,b) for a,b in eligible if a['Training_Phase']==phases[0] and b['Training_Phase']==phases[1]]
                flags=[pair,diff,req,reqdiff,exclusive,eligible,linked,[q for q in linked if q in req]]
                for k,f in enumerate(flags):counts[k]+=bool(f)
            vals=[counts[i] for i in range(8)]
            assert vals[0]>=vals[1]>=vals[5]>=vals[6]>=vals[7] and vals[0]>=vals[2]>=vals[3]>=vals[4] and vals[1]>=vals[3]
            allpairs.append(dict(scenario=name,x=x,y=y,**dict(zip(['both','distinct','both_required','distinct_required','exclusive_required','known_phase_pair','pre_to_prof','both_required_pre_to_prof'],vals))))
            if (x,y)==('D1','D2'):a_row=vals
            if (x,y)==('D1','D5'):b_row=vals
        summary.append(dict(scenario=name,records=len(rows),**col['D2'],quant_AI_required=a_row[2],separate=a_row[3],exclusive=a_row[4],quant_applied_both=b_row[0],phase_pair=b_row[5],pre_prof=b_row[6],both_req_pre_prof=b_row[7]))
    save(out/'pairs.csv',allpairs);save(out/'checks_by_scenario.csv',summary);save(out/'routes_sensitivity.csv',sensitivity)
    profiles=[]
    for d in ['D1','D2','D3','D4','D5']:
        sub=[r for r in rec if r[d]=='1']
        for state in ['any','individual_required','remaining']:
            v=[r for r in sub if state=='any' or (r['Requirement_State']==fields[0])==(state==fields[0])]
            profiles.append(dict(domain=d,scope=state,courses=len(v),**{k:sum(r['Training_Phase']==phase for r in v) for k,phase in zip(['pre','professional','unknown'],phases)}))
    save(out/'placement.csv',profiles)
    print(json.dumps(summary,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--exclude-title',required=True)
    a=p.parse_args();analyse(a.data,a.output,a.exclude_title)
