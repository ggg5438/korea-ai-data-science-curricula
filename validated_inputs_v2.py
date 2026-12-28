# SPDX-License-Identifier: GPL-3.0-only
"""Read a finalized 2025 snapshot without converting uncertainty into zero.

This successor does not use the legacy binary mandatory loader. It contains
no curriculum data and does not authorize the current working review roster.
"""
from pathlib import Path
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import csv, hashlib, json

PROFESSIONS=('Medicine','Dentistry','Korean Medicine')
STAGES={'Pre-1','Pre-2+','Med-1','Med-2','Med-3','Med-4'}
REQUIREMENTS={'individual_required','mandatory_pool_option','elective_offering',
              'conditional_required','conditional_pool_option','requirement_unknown'}
SCOPES={'general_pathway','specified_track','specified_pathway','unknown'}
INVENTORIES={'complete','partial','unverified'}
PERIODS={'explicit_2025','retained_2025_observation','unresolved_period'}

@dataclass(frozen=True)
class Program:
    program_id: str
    profession: str
    inventory_status: str

@dataclass(frozen=True)
class Course:
    course_id: str
    program_id: str
    unit_key: str
    title: str
    credits: Decimal | None
    requirement_state: str
    requirement_scope: str
    common_stage: str | None
    training_phase: str | None
    evidence_period: str
    domains: tuple[int, ...]

@dataclass(frozen=True)
class Dataset:
    programs: tuple[Program, ...]
    courses: tuple[Course, ...]
    revision: str

def _read(path,required):
    with path.open(encoding='utf-8-sig',newline='') as handle:
        reader=csv.DictReader(handle)
        if not required.issubset(set(reader.fieldnames or [])):
            raise ValueError(f'Missing required CSV columns in {path.name}')
        return list(reader)

def _required(row,field):
    value=row.get(field,'').strip()
    if not value:raise ValueError(f'Missing {field}')
    return value

def _credits(raw):
    if raw is None or not raw.strip():return None
    try:value=Decimal(raw)
    except InvalidOperation as error:raise ValueError(f'Invalid credit value: {raw}') from error
    if not value.is_finite() or value<0:raise ValueError(f'Invalid credit value: {raw}')
    return value

def load_dataset(directory: Path) -> Dataset:
    directory=Path(directory)
    manifest=json.loads((directory/'dataset_manifest.json').read_text(encoding='utf-8'))
    if manifest.get('schema_version')!='2025_snapshot_v2' or manifest.get('study_year')!=2025:
        raise ValueError('Expected the 2025 snapshot input schema')
    if manifest.get('analysis_status')!='final' or manifest.get('course_list_finalized') is not True or manifest.get('coding_finalized') is not True:
        raise ValueError('Working or incompletely coded data cannot produce final results')
    revision=manifest.get('analysis_revision')
    if not isinstance(revision,str) or not revision.strip():raise ValueError('Missing analysis revision')
    files=manifest.get('files_sha256',{})
    if set(files)!={'programs.csv','courses.csv'}:raise ValueError('Unexpected input file set')
    for name,expected in files.items():
        if hashlib.sha256((directory/name).read_bytes()).hexdigest()!=expected:
            raise ValueError(f'Input hash mismatch: {name}')
    if hashlib.sha256((directory/'placement_reconciliation.csv').read_bytes()).hexdigest()!=manifest.get('placement_reconciliation_sha256'):
        raise ValueError('Placement reconciliation hash mismatch')
    programs=[];program_ids=set();counts={p:0 for p in PROFESSIONS}
    for row in _read(directory/'programs.csv',{'Program_ID','Profession','Inventory_Status'}):
        pid=_required(row,'Program_ID');profession=_required(row,'Profession');status=_required(row,'Inventory_Status')
        if pid in program_ids:raise ValueError('Duplicate program identity')
        if profession not in PROFESSIONS or status not in INVENTORIES:raise ValueError('Invalid program metadata')
        program_ids.add(pid);counts[profession]+=1;programs.append(Program(pid,profession,status))
    courses=[];course_ids=set();units=set()
    course_columns={'Course_ID','Program_ID','Course_Unit_Key','Course_Title','Credits',
                    'Requirement_State','Requirement_Scope','Common_Stage','Training_Phase','Evidence_Period_State','D1','D2','D3','D4','D5'}
    for row in _read(directory/'courses.csv',course_columns):
        cid=_required(row,'Course_ID');pid=_required(row,'Program_ID');unit=_required(row,'Course_Unit_Key')
        if pid not in program_ids:raise ValueError('Course refers to an unknown program')
        if cid in course_ids or (pid,unit) in units:raise ValueError('Duplicate course unit')
        title=_required(row,'Course_Title');req=_required(row,'Requirement_State');scope=_required(row,'Requirement_Scope')
        if req not in REQUIREMENTS or scope not in SCOPES:raise ValueError('Invalid requirement category or scope')
        if req.startswith('conditional_') and scope=='general_pathway':raise ValueError('Conditional requirement must retain its restricted scope')
        stage=row.get('Common_Stage','').strip() or None
        if stage is not None and stage not in STAGES:raise ValueError('Common stage must be source-reconciled; raw M3 is not accepted')
        phase=row.get('Training_Phase','').strip() or None
        if phase not in {None,'pre_professional','professional'}:raise ValueError('Invalid training phase')
        if stage and phase!=('pre_professional' if stage.startswith('Pre-') else 'professional'):
            raise ValueError('Common year and training phase disagree')
        period=_required(row,'Evidence_Period_State')
        if period not in PERIODS:raise ValueError('Future projections are not 2025 observations')
        vector=tuple(row.get(f'D{i}','').strip() for i in range(1,6))
        if any(v not in {'0','1'} for v in vector):raise ValueError('Missing or invalid human domain coding')
        domains=tuple(int(v) for v in vector)
        if not any(domains):raise ValueError('The included-course file contains an out-of-domain title')
        courses.append(Course(cid,pid,unit,title,_credits(row.get('Credits')),req,scope,stage,phase,period,domains))
        course_ids.add(cid);units.add((pid,unit))
    return Dataset(tuple(programs),tuple(courses),revision)

def program_domain_summary(dataset: Dataset, program_id: str, domain: int) -> dict:
    """Describe documented records while retaining credit and inventory gaps.

    Requirement categories remain separate. A mandatory choice option is never
    converted into an individually required course. No student completion or
    exposure is inferred from these fields.
    """
    if domain not in range(1,6):raise ValueError('Domain must be 1 to 5')
    program=next((p for p in dataset.programs if p.program_id==program_id),None)
    if program is None:raise KeyError(program_id)
    rows=[c for c in dataset.courses if c.program_id==program_id and c.domains[domain-1]]
    missing=sum(c.credits is None for c in rows)
    known=sum((c.credits for c in rows if c.credits is not None),Decimal(0))
    absent_and_uncertain=not rows and program.inventory_status!='complete'
    requirements={state:sum(c.requirement_state==state for c in rows) for state in sorted(REQUIREMENTS)}
    scopes={scope:sum(c.requirement_scope==scope for c in rows) for scope in sorted(SCOPES)}
    return {'Program_ID':program_id,'domain':domain,'inventory_status':program.inventory_status,
            'documented_presence':1 if rows else None if absent_and_uncertain else 0,
            'observed_courses':len(rows),'observed_courses_with_unknown_credits':missing,
            'sum_of_known_credits':known if not absent_and_uncertain else None,
            'credit_total_for_observed_courses':None if missing or absent_and_uncertain else known,
            'courses_with_unknown_stage':sum(c.common_stage is None for c in rows),
            'courses_with_unresolved_evidence_period':sum(c.evidence_period=='unresolved_period' for c in rows),
            'requirement_counts':requirements,'requirement_scope_counts':scopes}
