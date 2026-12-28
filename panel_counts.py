# SPDX-License-Identifier: GPL-3.0-only
"""Regenerate the plotting frequencies for the main figures from the final records.

Run on finalized CSV files. Input and output folders must be separate. No program
codes, school names, titles or links across panels are written to these files.
"""
from collections import Counter, defaultdict
from pathlib import Path
import argparse, csv, json, hashlib
from fractions import Fraction

PROFESSIONS = ['Medicine','Dentistry','Korean Medicine']
DOMAINS = ['D1','D2','D3','D4','D5']
YEARS = ['Pre-1','Pre-2+','Med-1','Med-2','Med-3','Med-4']
PHASES = ['pre_professional','professional']
REQ = 'individual_required'
UNK = 'requirement_unknown'

def read(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))

def count_file(out,name,keys,frequencies):
    with (out/(name+'.csv')).open('w',encoding='utf-8',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(keys.split()+['frequency'])
        for key,n in sorted(frequencies.items()):
            writer.writerow([*key,n])

def credits(rr):
    return float(sum(Fraction(r['Credits']) for r in rr if r['Credits']))

def domains(rr):
    return tuple(d for d in DOMAINS if any(r[d]=='1' for r in rr))

def build(data,out):
    manifest=json.loads((data/'dataset_manifest.json').read_text(encoding='utf-8'))
    assert manifest['analysis_status']=='final'
    for f in ['programs.csv','courses.csv']:
        assert hashlib.sha256((data/f).read_bytes()).hexdigest()==manifest['files_sha256'][f]
    programs=read(data/'programs.csv')
    rows=read(data/'courses.csv')
    assert len(rows)==len(set(r['Course_ID'] for r in rows))
    assert len(programs)==len(set(p['Program_ID'] for p in programs))
    assert all(not r['Common_Stage'] or
               (r['Common_Stage'] in YEARS and r['Training_Phase']==PHASES[int(r['Common_Stage'] in YEARS[2:])]) for r in rows)
    by=defaultdict(list)
    for r in rows:
        by[r['Program_ID']].append(r)
    assert set(by)=={p['Program_ID'] for p in programs}
    courses,subject,combos,volumes,sequence,stages=[Counter() for _ in range(6)]
    for p in programs:
        a=by[p['Program_ID']]
        g=p['Profession']
        req=[r for r in a if r['Requirement_State']==REQ]
        unclear=int(any(r['Requirement_State']==UNK for r in a))
        courses[g,len(a),len(req),len(domains(a)),unclear]+=1
        for key,group in [('listed',a),('required',req)]:
            combos[key,g,'+'.join(domains(group)) or 'none']+=1
        volumes[g,credits(a),credits(req),int(any(not r['Credits'] for r in a)),unclear]+=1
        for d in ['D2','D3']:
            dd=[r for r in a if r[d]=='1']
            if not dd:continue
            assert all(r['Credits'] for r in dd)
            status={r['Requirement_State'] for r in dd}
            kind='required' if REQ in status else 'unclear' if UNK in status else 'other'
            subject[d,g,kind,credits(dd)]+=1
        pre,pro=[sum(r['Training_Phase']==ph for r in a) for ph in PHASES]
        if pre+pro:
            sequence[g,pre,pro,int(pre+pro<len(a))]+=1
        for r in a:
            if r['Common_Stage']:
                for d in domains([r]):
                    stages[d,r['Common_Stage'],int(r['Requirement_State']==REQ)]+=1
    out.mkdir(parents=True,exist_ok=True)
    totals = {'all':sum(bool(r['Common_Stage']) for r in rows),
              'required':sum(bool(r['Common_Stage']) and r['Requirement_State']==REQ for r in rows)}
    (out/'year_denominators.json').write_text(json.dumps(totals),encoding='utf-8')
    count_file(out,'course_counts','profession listed required domains unclear',courses)
    count_file(out,'subject_credits','domain profession status credits',subject)
    count_file(out,'combinations','scope profession combination',combos)
    count_file(out,'credit_counts','profession known required missing unclear',volumes)
    count_file(out,'phase_counts','profession pre professional incomplete',sequence)
    count_file(out,'year_counts','domain year required',stages)
    print('Program counts:',sum(courses.values()),'with known phase:',sum(sequence.values()))
    print('Domains vs. number of courses:',sorted((k, sum(v for (g,x,y,z,t),v in courses.items() if z==k)) for k in range(1,5)))
    print('Identifiable year:',sum(bool(r['Common_Stage']) for r in rows),
          'of which required:',sum(bool(r['Common_Stage']) and r['Requirement_State']==REQ for r in rows))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    build(args.data,args.output)
