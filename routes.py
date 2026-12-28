# SPDX-License-Identifier: GPL-3.0-only
"""Additional descriptive analyses of the restored curriculum records. Python 3.12.
Usage: python routes.py --data replay/data --output routes
Optional --plot uses Matplotlib to render the revised Figure 2.
"""
import argparse, csv, json, re, unicodedata
from collections import Counter
from pathlib import Path
from fractions import Fraction
from hashlib import sha256
from decimal import Decimal, ROUND_HALF_UP

domains=['D1','D2','D3','D4','D5']
labels=['Quantitative foundations','AI and machine learning','Data science','Health informatics','Clinical AI application']
fields=['individual_required','mandatory_pool_option','elective_offering','conditional_required','conditional_pool_option','requirement_unknown']
groups=['Overall','Medicine','Dentistry','Korean Medicine']
phases=['pre_professional','professional','']
def read(f):
    with f.open(encoding='utf-8-sig',newline='') as h:return list(csv.DictReader(h))
def save(p,rows):
    with p.open('w',encoding='utf-8',newline='') as h:
        w=csv.DictWriter(h,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def pct(n,d):
    if not d: return ""
    v=Fraction(n)*100/Fraction(d)
    return str((Decimal(v.numerator)/Decimal(v.denominator)).quantize(Decimal('0.1'),rounding=ROUND_HALF_UP))
def credited(x,split=False):
    return sum((Fraction(c['Credits'])/(sum(int(c[d]) for d in domains) if split else 1) for c in x if c['Credits']),Fraction())
def has_ai(s):
    t=re.sub(r'\s+','',unicodedata.normalize('NFKC',s).casefold())
    return any(k in t for k in ('인공지능','ai','artificialintelligence','머신러닝','기계학습','machinelearning','딥러닝','deeplearning'))
def summarize(data,out,plot=False):
    m=json.loads((data/'dataset_manifest.json').read_text('utf8'))
    for name,h in m['files_sha256'].items():
        assert sha256((data/name).read_bytes()).hexdigest()==h
    records=read(data/'courses.csv')
    progs={p['Program_ID']:p['Profession'] for p in read(data/'programs.csv')}
    assert progs and len(records)==len({r['Course_ID'] for r in records})
    assert all(c['Requirement_State'] in fields and c['Training_Phase'] in phases and c['Program_ID'] in progs for c in records)
    out.mkdir(parents=True,exist_ok=True)
    route=[];credit=[];counts=[];check=[];cross=[]
    for g in groups:
        pids={k for k,v in progs.items() if g=='Overall' or v==g}
        sub=[c for c in records if c['Program_ID'] in pids]
        counts.append(dict(group=g,programs=len(pids),courses=len(sub),credits=float(credited(sub)),unknown_credits=sum(not c['Credits'] for c in sub),**{r:sum(c['Requirement_State']==r for c in sub) for r in fields}))
        for d in domains:
            x=[c for c in sub if c[d]=='1']
            paths={p:{c['Requirement_State'] for c in x if c['Program_ID']==p} for p in pids}
            paths={p:r for p,r in paths.items() if r}
            a=sum(fields[0] in r for r in paths.values())
            u=sum(fields[0] not in r and fields[-1] in r for r in paths.values())
            b=len(paths)-a-u
            route.append(dict(group=g,domain=d,frame=len(pids),listed=len(paths),required=a,other_only=b,unresolved_without_required=u,unlisted=len(pids)-len(paths),required_if_unknown=a+u,required_pct_listed=pct(a,len(paths)),required_pct_frame=pct(a,len(pids))))
            if d=='D2' and g=='Overall':
                check.append(dict(ai_program_paths=dict(Counter('|'.join(sorted(v)) for v in paths.values()))))
            credit.append(dict(group=g,domain=d,full=float(credited(x)),denominator=float(credited(sub)),full_pct=pct(credited(x),credited(sub)),fractional_exact=str(credited(x,True)),fractional_pct=pct(credited(x,True),credited(sub))))
        assert sum(Fraction(t['fractional_exact']) for t in credit if t['group']==g)==credited(sub)
    for d in ['All']+domains:
        x=[c for c in records if d=='All' or c[d]=='1']
        for r in fields+['All']:
            z=[c for c in x if r=='All' or c['Requirement_State']==r]
            n=[sum(c['Training_Phase']==p for c in z) for p in phases]
            cross.append(dict(domain=d,designation=r,pre=n[0],professional=n[1],unresolved=n[2],all_courses=len(z),programs=len({c['Program_ID'] for c in z}),known_credits=float(credited(z))))
    ai=[c for c in records if c['D2']=='1']
    req=[c for c in ai if c['Requirement_State']==fields[0]]
    matched=[c for c in records if has_ai(c['Course_Title'])]
    assert ai==matched
    restricted=[c for c in records if c['Coding_Provenance']=='original_human_workbook']
    checks=dict(literal_title_matches=len(matched),literal_matches_equal_D2=ai==matched,
        original_coding_only_n=len(restricted),original_coding_only_by_domain={d:[len({c['Program_ID'] for c in restricted if c[d]=='1' and (r is None or c['Requirement_State']==r)}) for r in [None,fields[0]]] for d in domains},
        programs_with_any_unknown=len({c['Program_ID'] for c in records if c['Requirement_State']==fields[-1]}),
        required_AI_coding_patterns=dict(Counter(' '.join(d for d in domains if c[d]=='1') for c in req)),
        required_AI_pre_programs=len({c['Program_ID'] for c in req if c['Training_Phase']==phases[0]}),
        required_AI_unmapped_programs=len({c['Program_ID'] for c in req if not c['Training_Phase']}),
        ai_and_application_courses=sum(c['D5']=='1' for c in ai),
        ai_and_application_required=sum(c['D5']=='1' for c in req),
        ai_and_application_required_programs=len({c['Program_ID'] for c in req if c['D5']=='1'}),
        credit_by_designation={r:float(credited([c for c in records if c['Requirement_State']==r])) for r in fields},
        period_counts=dict(Counter(c['Evidence_Period_State'] for c in records)),**check[0])
    most=max(([c for c in records if c['Program_ID']==p] for p in progs),key=credited)
    checks['largest_catalog']=[float(credited(most)),len(most),dict(Counter(c['Requirement_State'] for c in most))]
    (out/'checks.json').write_text(json.dumps(checks,indent=2,sort_keys=True)+'\n',encoding='utf8')
    for name,rows in [('routes',route),('credits',credit),('designation_by_phase',cross),('profession',counts)]:save(out/(name+'.csv'),rows)
    if plot:
        from panel_counts import build
        build(data,out)
        draw(out,out)
def draw(source,out):
    from publication_plots import figure2
    figure2(source,out)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--plot',action='store_true')
    args=p.parse_args();summarize(args.data,args.output,args.plot)
