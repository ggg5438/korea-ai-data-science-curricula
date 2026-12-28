# SPDX-License-Identifier: GPL-3.0-only
"""Generate descriptive tables from one finalized, hash-bound 2025 input set."""
from pathlib import Path
from decimal import Decimal
import argparse
import csv
import hashlib
import json
import platform

from validated_inputs_v2 import load_dataset, program_domain_summary, PROFESSIONS, REQUIREMENTS, STAGES


def credit_summary(courses):
    known = sum((c.credits for c in courses if c.credits is not None), Decimal(0))
    missing = sum(c.credits is None for c in courses)
    return {'course_instances': len(courses), 'known_credit_sum': str(known),
            'courses_missing_credits': missing,
            'total_credits_of_observed_courses': None if missing else str(known)}


def write_csv(path, rows):
    with path.open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def generate(input_dir, output_dir):
    data = load_dataset(input_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=False)
    programs = {p.program_id: p for p in data.programs}
    groups = [('All', set(programs))] + [
        (profession, {p.program_id for p in data.programs if p.profession == profession})
        for profession in PROFESSIONS]
    totals = []
    domains = []
    requirements = []
    stages = []
    for profession, pids in groups:
        group_courses = [c for c in data.courses if c.program_id in pids]
        totals.append({'profession': profession, 'programs_in_frame': len(pids),
                       'programs_with_documented_courses': len({c.program_id for c in group_courses}),
                       'programs_with_complete_inventory': sum(programs[p].inventory_status == 'complete' for p in pids),
                       **credit_summary(group_courses)})
        for domain in range(1, 6):
            courses = [c for c in group_courses if c.domains[domain - 1]]
            program_rows = [program_domain_summary(data, p, domain) for p in sorted(pids)]
            domains.append({'profession': profession, 'domain': f'D{domain}',
                            'programs_in_frame': len(pids),
                            'documented_presence_n': sum(r['documented_presence'] == 1 for r in program_rows),
                            'complete_inventory_absence_n': sum(r['documented_presence'] == 0 for r in program_rows),
                            'absence_not_established_n': sum(r['documented_presence'] is None for r in program_rows),
                            'unresolved_evidence_period_courses': sum(c.evidence_period == 'unresolved_period' for c in courses),
                            **credit_summary(courses)})
            for state in sorted(REQUIREMENTS):
                for scope in ['general_pathway', 'specified_track', 'specified_pathway', 'unknown']:
                    selected = [c for c in courses if c.requirement_state == state and c.requirement_scope == scope]
                    requirements.append({'profession': profession, 'domain': f'D{domain}',
                                         'requirement_state': state, 'requirement_scope': scope,
                                         'programs_with_documented_records': len({c.program_id for c in selected}),
                                         **credit_summary(selected)})
            for stage in ['Pre-1', 'Pre-2+', 'Med-1', 'Med-2', 'Med-3', 'Med-4', 'unresolved']:
                selected = [c for c in courses if (c.common_stage or 'unresolved') == stage]
                stages.append({'profession': profession, 'domain': f'D{domain}',
                               'common_stage': stage, **credit_summary(selected)})
    matrix = []
    for pid in sorted(programs):
        for domain in range(1, 6):
            row = program_domain_summary(data, pid, domain)
            row.pop('requirement_counts')
            row.pop('requirement_scope_counts')
            matrix.append({'profession': programs[pid].profession, **row})
    tables = {'corpus_summary.csv': totals, 'domain_summary.csv': domains,
              'requirements_by_scope.csv': requirements, 'stage_distribution.csv': stages,
              'program_domain_matrix.csv': matrix}
    for name, rows in tables.items():
        write_csv(output_dir / name, rows)
    summary = {'analysis_revision': data.revision, 'study_year': 2025,
               'program_frame_n': len(data.programs), **credit_summary(data.courses),
               'multi_domain_courses': sum(sum(c.domains) > 1 for c in data.courses),
               'domain_counts_are_nonexclusive': True,
               'unit_of_credits': 'catalogue credits per distinct documented course unit, not student exposure',
               'undocumented_is_not_confirmed_absent': True,
               'stage_is_documented_placement_not_student_attainment': True}
    (output_dir / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    outputs = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
               for p in sorted(output_dir.iterdir()) if p.is_file()}
    receipt = {'analysis_revision': data.revision, 'python': platform.python_version(),
               'input_manifest_sha256': hashlib.sha256((Path(input_dir) / 'dataset_manifest.json').read_bytes()).hexdigest(),
               'source_code_sha256': {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                                      for name in [Path(__file__).name, 'validated_inputs_v2.py']},
               'output_sha256': outputs, 'inferential_tests_executed': False,
               'figures_and_manuscript_generated': False}
    (output_dir / 'run_receipt.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    generate(args.input, args.output)
