# SPDX-License-Identifier: GPL-3.0-only
"""Summarize the preserved collection with corrected placement harmonization."""
from pathlib import Path
from collections import Counter
import json

from validated_inputs_v2 import load_dataset
import re, csv, unicodedata

def key(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s).casefold())
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def dump(p,obj):p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def csvwrite(p,rows):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

LABELS = ['Quantitative foundations','AI and machine learning','Data science','Health informatics','Clinical AI application']
REQ = ['individual_required','mandatory_pool_option','elective_offering','conditional_required','conditional_pool_option','requirement_unknown']
STAGES = ['Pre-1','Pre-2+','Med-1','Med-2','Med-3','Med-4',None]


def nonplacement_view(value):
    if isinstance(value, dict):
        stage_fields = {'stage_counts','Unresolved_courses'} | {s+'_courses' for s in STAGES if s}
        return {k:nonplacement_view(v) for k,v in value.items()
                if k not in stage_fields and not k.startswith(('phase_','single_year_'))}
    if isinstance(value, list):
        return [nonplacement_view(v) for v in value]
    return value


def summarize(courses, denominator):
    known = sum(float(c.credits) for c in courses if c.credits is not None)
    domains = []
    for i, name in enumerate(LABELS):
        cc = [c for c in courses if c.domains[i]]
        d = {'domain':f'D{i+1}','label':name,'courses':len(cc),
             'programs':len({c.program_id for c in cc}),
             'known_credits':sum(float(c.credits) for c in cc if c.credits is not None),
             'missing_credit_courses':sum(c.credits is None for c in cc)}
        d['program_percent'] = 100*d['programs']/denominator
        d['percent_of_known_volume'] = 100*d['known_credits']/known
        for req in REQ:
            selected = [c for c in cc if c.requirement_state==req]
            d[req+'_courses'] = len(selected)
            d[req+'_programs'] = len({c.program_id for c in selected})
        for s in STAGES:
            d[(s or 'Unresolved')+'_courses'] = sum(c.common_stage==s for c in cc)
        for p in ['pre_professional','professional',None]:
            d['phase_'+(p or 'unknown')+'_courses'] = sum(c.training_phase==p for c in cc)
        d['phase_known_courses'] = d['phase_pre_professional_courses']+d['phase_professional_courses']
        d['single_year_known_courses'] = sum(c.common_stage is not None for c in cc)
        domains.append(d)
    return {
        'courses':len(courses),'programs':len({c.program_id for c in courses}),
        'known_credits':known,'missing_credit_courses':sum(c.credits is None for c in courses),
        'unique_normalized_titles':len({key(c.title) for c in courses}),
        'multi_domain_courses':sum(sum(c.domains)>1 for c in courses),
        'requirement_counts':dict(Counter(c.requirement_state for c in courses)),
        'stage_counts':dict(Counter(c.common_stage or 'Unresolved' for c in courses)),
        'phase_counts':dict(Counter(c.training_phase or 'unknown' for c in courses)),
        'phase_known_programs':len({c.program_id for c in courses if c.training_phase}),
        'single_year_known_programs':len({c.program_id for c in courses if c.common_stage}),
        'period_counts':dict(Counter(c.evidence_period for c in courses)), 'domains':domains,
    }


def run(inp, out, exclude_title):
    data = load_dataset(inp)
    out.mkdir(parents=True,exist_ok=False)
    n = len(data.programs)
    stats = summarize(data.courses, n)
    stats['groups'] = []
    for prof in ['Medicine','Dentistry','Korean Medicine']:
        pids = {p.program_id for p in data.programs if p.profession==prof}
        courses = [c for c in data.courses if c.program_id in pids]
        stats['groups'].append({'profession':prof,'programs':len(pids),**summarize(courses,len(pids))})
    stats['sensitivity'] = {
        'retained_records_only':summarize([c for c in data.courses if c.course_id.startswith('REC-')], n),
        'omit_unresolved_period':summarize([c for c in data.courses if c.evidence_period!='unresolved_period'], n),
        'omit_nonspecific_title':summarize([c for c in data.courses if key(c.title)!=key(exclude_title)], n),
    }
    dump(out/'manuscript_statistics.json', stats)
    csvwrite(out/'domain_reporting.csv', stats['domains'])
    credit_rows = []
    for p in data.programs:
        cc = [c for c in data.courses if c.program_id==p.program_id]
        credit_rows.append({'program':p.program_id,'profession':p.profession,
            'known_credits':sum(float(c.credits) for c in cc if c.credits is not None),
            'missing_credit_courses':sum(c.credits is None for c in cc),'courses':len(cc)})
    csvwrite(out/'program_credit_plot_data.csv', credit_rows)
    print(json.dumps({k:v for k,v in stats.items() if k not in ['domains','groups','sensitivity']},indent=2))
