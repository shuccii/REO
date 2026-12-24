#!/usr/bin/env python3
"""Re.O local entry point. Inspection is read-only unless --save/--out is explicit."""
import argparse
import csv
import hashlib
import importlib.util
import json
import math
import os
import re
import sys
import tempfile
import unicodedata
import zipfile
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path
from xml.etree.ElementTree import ParseError

from execution import execute
from reo_profile import load, resolve_path
from review_io import render_markdown, scaffold_graph, scaffold_review
from review_plan import plan
from review_routing import RISK_KINDS, TASK_KINDS, route_review
from review_state import build, compare

ROOT = Path(__file__).resolve().parents[1]
NUMBER_RE = re.compile(
    r'(?<![A-Za-z_\d,])[-+−－＋]?(?:(?:\d{1,3}(?:,\d{3})+|\d+)(?:[.．]\d+)?|[.．]\d+)'
    r'(?:[eEＥｅ][-+−－＋]?\d+)?\s*(?:[%％件]|[A-Za-zμ°]+(?:/[A-Za-z]+)?)?'
)
FIG_TAB_REF_RE = re.compile(r'\b(fig(?:ure)?\.?|table)\s*(\d+)\b|(図|表)\s*(\d+)', re.IGNORECASE)
TEX_LABEL_RE = re.compile(r'\\label\{([^}]+)\}')
TEX_REF_RE = re.compile(r'\\(?:eq)?ref\{([^}]+)\}')
TEX_BIBITEM_RE = re.compile(r'\\bibitem(?:\[[^\]]*\])?\{([^}]+)\}')
TEX_CITE_RE = re.compile(r'\\cite[tp]?\*?\{([^}]+)\}')
TOTAL_ROW_RE = re.compile(r'^(?:total|合計|総計)$', re.IGNORECASE)


def version():
    return json.loads((ROOT / '.codex-plugin/plugin.json').read_text())['version']


def doctor(workspace):
    deps = {
        name: importlib.util.find_spec(module) is not None
        for name, module in [
            ('numpy', 'numpy'), ('scipy', 'scipy'), ('pint', 'pint'),
            ('uncertainties', 'uncertainties'), ('statsmodels', 'statsmodels'),
            ('biopython', 'Bio'), ('rdkit', 'rdkit'),
            ('pypdf', 'pypdf'), ('pymupdf', 'fitz'),
        ]
    }
    supported = sys.version_info >= (3, 12)
    return {
        'plugin_version': version(),
        'python': {'version': sys.version.split()[0], 'supported': supported, 'executable': sys.executable},
        'dependencies': deps,
        'profile': load(resolve_path(workspace=workspace)),
        'notes': ['No dependency installation performed. Missing optional domain packages do not block text review.'],
    }


def _check_figure_table_refs(blocks, caption_re):
    defined = {'fig': set(), 'table': set()}
    referenced = {'fig': set(), 'table': set()}
    for _, text in blocks:
        is_cap = bool(caption_re.search(text))
        for m in FIG_TAB_REF_RE.finditer(text):
            kind_raw = (m.group(1) or m.group(3)).lower()
            num = int(m.group(2) or m.group(4))
            kind = 'table' if kind_raw in ('table', '表') else 'fig'
            if is_cap and m.start() < 20:
                defined[kind].add(num)
            else:
                referenced[kind].add(num)
    missing_captions = []
    unreferenced = []
    gaps = []
    for kind in ('fig', 'table'):
        for n in sorted(referenced[kind] - defined[kind]):
            missing_captions.append(f'{kind}:{n}')
        for n in sorted(defined[kind] - referenced[kind]):
            unreferenced.append(f'{kind}:{n}')
        if defined[kind]:
            top = max(defined[kind])
            for n in range(1, top + 1):
                if n not in defined[kind]:
                    gaps.append(f'{kind}:{n}')
    return {
        'defined': {k: sorted(v) for k, v in defined.items()},
        'referenced': {k: sorted(v) for k, v in referenced.items()},
        'missing_captions': missing_captions,
        'unreferenced_captions': unreferenced,
        'numbering_gaps': gaps,
    }


def _parse_md_row(line):
    stripped = line.strip()
    if stripped.startswith('|'):
        stripped = stripped[1:]
    if stripped.endswith('|'):
        stripped = stripped[:-1]
    return [cell.strip() for cell in re.split(r'(?<!\\)\|', stripped)]


def _is_separator_row(cells):
    return bool(cells) and all(re.fullmatch(r':?-{2,}:?', c) for c in cells)


def _to_decimal(text):
    cleaned = unicodedata.normalize('NFKC', text).replace('−', '-').replace(',', '').strip()
    if not cleaned:
        return None
    m = re.fullmatch(r'[-+]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][-+]?\d+)?', cleaned)
    if not m:
        return None
    try:
        val = Decimal(m.group())
        return val if val.is_finite() else None
    except InvalidOperation:
        return None


def _check_markdown_tables(path):
    lines = path.read_text(encoding='utf-8', errors='replace').splitlines()
    tables = []
    cur = []
    start_line = 0
    for idx, line in enumerate(lines, 1):
        if line.strip().startswith('|') and line.count('|') >= 2:
            if not cur:
                start_line = idx
            cur.append(line)
        else:
            if len(cur) >= 2:
                tables.append((start_line, cur))
            cur = []
    if len(cur) >= 2:
        tables.append((start_line, cur))

    ragged = []
    sum_mismatches = []
    for line_no, raw_rows in tables:
        parsed = [_parse_md_row(r) for r in raw_rows]
        if len(parsed) < 2 or not _is_separator_row(parsed[1]):
            continue
        header = parsed[0]
        width = len(header)
        data_rows = parsed[2:]
        for r_idx, row in enumerate(data_rows, 1):
            if len(row) != width:
                ragged.append({'line': line_no, 'row': r_idx, 'expected': width, 'actual': len(row)})
        if len(data_rows) >= 2 and all(len(r) == width for r in data_rows):
            last = data_rows[-1]
            if TOTAL_ROW_RE.match(last[0]):
                body = data_rows[:-1]
                for col in range(1, width):
                    reported = _to_decimal(last[col])
                    if reported is None:
                        continue
                    vals = [_to_decimal(r[col]) for r in body]
                    if vals and all(v is not None for v in vals):
                        total = sum(vals, Decimal('0'))
                        if total != reported:
                            sum_mismatches.append({
                                'line': line_no,
                                'column': header[col],
                                'expected_sum': str(total),
                                'reported_total': str(reported),
                            })
    return {'table_count': len(tables), 'ragged_tables': ragged, 'sum_mismatches': sum_mismatches}


def _check_latex_refs(path):
    raw = path.read_text(encoding='utf-8', errors='replace')
    labels = set(TEX_LABEL_RE.findall(raw))
    refs = set(TEX_REF_RE.findall(raw))
    bibitems = set(TEX_BIBITEM_RE.findall(raw))
    cites = set()
    for grp in TEX_CITE_RE.findall(raw):
        for key in grp.split(','):
            if key.strip():
                cites.add(key.strip())
    return {
        'undefined_refs': sorted(refs - labels),
        'undefined_cites': sorted(cites - bibitems) if bibitems else [],
    }


def check_document(path):
    sys.path.insert(0, str(ROOT / 'scripts'))
    from thesis_skeleton import CAPTION, CLAIM, SUPPORTED_SUFFIXES, audit_notebook, read_blocks

    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise ValueError('supported documents: ' + ', '.join(SUPPORTED_SUFFIXES))
    blocks = read_blocks(path)
    numbers = []
    current_section = ''
    for i, (level, text) in enumerate(blocks, 1):
        if level:
            current_section = text
        for match in NUMBER_RE.finditer(text):
            start = max(0, match.start() - 20)
            end = min(len(text), match.end() + 20)
            numbers.append({
                'block': i,
                'text': match.group().strip(),
                'section': current_section,
                'context': text[start:end].strip(),
            })

    doc_checks = {'figure_table_refs': _check_figure_table_refs(blocks, CAPTION)}
    if suffix == '.md':
        doc_checks['markdown_tables'] = _check_markdown_tables(path)
    if suffix == '.tex':
        doc_checks['latex_refs'] = _check_latex_refs(path)
    if suffix == '.ipynb':
        doc_checks['notebook_audit'] = audit_notebook(path)

    doc_result = {
        'path': str(path),
        'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
        'blocks': len(blocks),
        'headings': [{'block': i, 'level': level, 'text': text} for i, (level, text) in enumerate(blocks, 1) if level],
        'captions': [{'block': i, 'text': text} for i, (_, text) in enumerate(blocks, 1) if CAPTION.search(text)],
        'claim_candidates': [{'block': i, 'text': text[:240]} for i, (_, text) in enumerate(blocks, 1) if CLAIM.search(text)],
        'number_ledger': numbers,
        'document_checks': doc_checks,
        'locator_note': 'Block indices identify parser blocks, not page or line numbers. Open the full block before a finding.',
    }
    if suffix == '.pdf':
        doc_result['visual_inspection_required'] = True
        doc_result['pdf_visual_hint'] = (
            'PDF text extraction omits figures/plots and can garble math exponents; '
            'inspect figures visually via Read(file_path) without pages= if page-range rendering is unavailable.'
        )
    return doc_result


def check_csv(path, unit=None, split=None, target=None, mapping=None, ledger=None):
    with path.open(newline='', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f, strict=True)
        cols = reader.fieldnames or []
        if len(cols) != len(set(cols)):
            raise ValueError('duplicate CSV column names')
        for column in (unit, split, target):
            if column and column not in cols:
                raise ValueError('missing column: ' + column)
        rows = list(reader)
    if not cols or not rows:
        raise ValueError('CSV requires header and data rows')
    if any(None in row or any(v is None for v in row.values()) for row in rows):
        raise ValueError('ragged CSV rows')
    duplicates = sum(n - 1 for n in Counter(tuple(r[c] for c in cols) for r in rows).values())
    missing = {c: sum(not r[c].strip() for r in rows) for c in cols}
    if any(missing[c] for c in (unit, split) if c):
        raise ValueError('missing unit/split identifiers')
    nonfinite = {}
    for c in cols:
        n = 0
        for row in rows:
            try:
                n += not math.isfinite(float(row[c]))
            except ValueError:
                pass
        if n:
            nonfinite[c] = n
    overlap = None
    if unit and split:
        assignments = defaultdict(set)
        for r in rows:
            assignments[r[unit]].add(r[split])
        overlap = sorted(u for u, s in assignments.items() if len(s) > 1)
    result = {
        'path': str(path),
        'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
        'n_rows': len(rows),
        'columns': cols,
        'duplicate_rows': duplicates,
        'missing': missing,
        'nonfinite': nonfinite,
        'cross_split_units': overlap,
        'roles': {'unit': unit, 'split': split, 'target': target},
    }
    if unit and split:
        variants = defaultdict(set)
        for row in rows:
            variants[row[unit].strip()].add(row[unit])
        result['unit_variants'] = {k: sorted(v) for k, v in variants.items() if len(v) > 1}
        result['padded_ids'] = sum(any(row[c] != row[c].strip() for c in (unit, split)) for row in rows)
    if target:
        from choose_evaluation import recommend
        if nonfinite.get(target) or missing.get(target):
            result['evaluation_recommendation'] = {
                'status': 'not_run',
                'reason': 'Target contains missing or nonfinite values; inspect source before recommending evaluation.',
            }
        else:
            result['evaluation_recommendation'] = recommend(rows, target, unit, None, 'auto')
    if mapping:
        result['comparisons'] = compare_cells(mapping, rows, ledger)
    return result


def _parse_scale(scale):
    if scale is None:
        return Decimal('1')
    if scale == 'ratio_to_percent':
        return Decimal('100')
    if scale == 'percent_to_ratio':
        return Decimal('0.01')
    if isinstance(scale, bool) or not isinstance(scale, (int, float)):
        raise ValueError('scale must be a positive finite number, ratio_to_percent, or percent_to_ratio')
    dec = Decimal(str(scale))
    if not dec.is_finite() or dec <= 0:
        raise ValueError('scale must be positive and finite')
    return dec


def _decimal_places(num_str):
    if 'e' in num_str.lower():
        mantissa, exp = re.split(r'[eE]', num_str)
        mant_places = len(mantissa.split('.')[1]) if '.' in mantissa else 0
        return max(0, mant_places - int(exp))
    return len(num_str.split('.')[1]) if '.' in num_str else 0


def compare_cells(mapping, rows, ledger):
    """Compare declared values with optional rounding tolerance and unit scaling."""
    rules = json.loads(Path(mapping).read_text(encoding='utf-8'))
    if not isinstance(rules, list) or not rules:
        raise ValueError('expected a nonempty comparison list')
    required = {'block', 'text', 'row', 'column'}
    optional = {'tolerance', 'scale'}
    results = []
    for rule in rules:
        if not isinstance(rule, dict):
            raise ValueError('comparison entries must be objects')
        keys = set(rule)
        if not required <= keys or keys - (required | optional):
            raise ValueError('expected block, text, row, column (optional: tolerance, scale)')
        row = rule['row']
        if type(row) != int or not 1 <= row <= len(rows) or type(rule['block']) != int:
            raise ValueError('invalid row or block')
        if not any(item.get('block') == rule['block'] and item.get('text') == rule['text'] for item in ledger):
            raise ValueError('number not found in specified block')
        cell = rows[row - 1][rule['column']]
        token = unicodedata.normalize('NFKC', rule['text']).replace('−', '-').replace(',', '')
        number = re.match(r'[-+]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][-+]?\d+)?', token)
        try:
            value = Decimal(cell)
            if not value.is_finite() or not number:
                raise ValueError('expected finite numbers')
            manuscript_num = number.group()
            manuscript_val = Decimal(manuscript_num)
            scale_factor = _parse_scale(rule.get('scale'))
            scaled = value * scale_factor
            diff = abs(manuscript_val - scaled)
            tol_spec = rule.get('tolerance')
            if tol_spec is None:
                matched = manuscript_val == scaled
            elif tol_spec == 'rounding':
                places = _decimal_places(manuscript_num)
                half_ulp = Decimal('0.5') * (Decimal('10') ** (-places))
                matched = diff <= half_ulp
            else:
                if isinstance(tol_spec, bool) or not isinstance(tol_spec, (int, float)):
                    raise ValueError('tolerance must be "rounding" or a finite nonnegative number')
                tol = Decimal(str(tol_spec))
                if not tol.is_finite() or tol < 0:
                    raise ValueError('tolerance must be finite and nonnegative')
                matched = diff <= tol
            entry = dict(rule, csv_value=cell, match=matched)
            if 'scale' in rule or 'tolerance' in rule:
                entry['scaled_csv_value'] = str(scaled)
                entry['diff'] = str(diff)
            results.append(entry)
        except InvalidOperation as exc:
            raise ValueError('expected numeric CSV cell') from exc
    return results


def save_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile('w', dir=path.parent, delete=False, encoding='utf-8')
    try:
        with handle:
            json.dump(data, handle, ensure_ascii=False, indent=2, allow_nan=False)
            handle.write('\n')
        os.replace(handle.name, path)
    finally:
        if Path(handle.name).exists():
            Path(handle.name).unlink()


def save_text(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile('w', dir=path.parent, delete=False, encoding='utf-8')
    try:
        with handle:
            handle.write(content)
        os.replace(handle.name, path)
    finally:
        if Path(handle.name).exists():
            Path(handle.name).unlink()


def _run_check(document, data=None, unit=None, split=None, target=None, compare=None):
    if not data and (compare or unit or split or target):
        raise ValueError('CSV options require --data')
    doc = check_document(Path(document))
    result = {
        'document': doc,
        'data': None,
        'scientific_validity_assessed': False,
        'limitations': ['Number ledger and claim candidates require semantic verification; no automated manuscript-to-data correspondence is inferred.'],
        'summary': [],
    }
    if doc.get('visual_inspection_required'):
        result['limitations'].append(doc['pdf_visual_hint'])
    doc_checks = doc.get('document_checks', {})
    refs = doc_checks.get('figure_table_refs', {})
    if refs.get('missing_captions'):
        result['summary'].append(f"referenced figures/tables without caption: {len(refs['missing_captions'])}")
    md_tables = doc_checks.get('markdown_tables', {})
    if md_tables.get('ragged_tables'):
        result['summary'].append(f"ragged markdown tables: {len(md_tables['ragged_tables'])}")
    if md_tables.get('sum_mismatches'):
        result['summary'].append(f"markdown table sum mismatches: {len(md_tables['sum_mismatches'])}")
    nb = doc_checks.get('notebook_audit', {})
    if nb:
        for label, key in [
            ('unexecuted notebook cells', 'unexecuted_code_cells'),
            ('out-of-order notebook cells', 'out_of_order_cells'),
            ('notebook error outputs', 'error_outputs'),
            ('notebook nonfinite outputs', 'nonfinite_outputs'),
        ]:
            if nb.get(key):
                result['summary'].append(f'{label}: {len(nb[key])}')

    mismatches = 0
    if data:
        data_res = check_csv(Path(data), unit, split, target, compare, doc['number_ledger'])
        result['data'] = data_res
        if compare:
            checks = data_res.pop('comparisons')
            result['comparisons'] = checks
            mismatches = sum(not item['match'] for item in checks)
            if mismatches:
                result['summary'].append(f'numeric mismatches: {mismatches}')
        if not (unit and split):
            result['limitations'].append('Unit/split roles not supplied; cross-split unit overlap not assessed.')
        for name, value in [
            ('rows with padded identifiers', data_res.get('padded_ids')),
            ('duplicate rows', data_res['duplicate_rows']),
            ('units spanning splits', len(data_res['cross_split_units'] or [])),
            ('missing cells', sum(data_res['missing'].values())),
            ('nonfinite numeric values', sum(data_res['nonfinite'].values())),
        ]:
            if value:
                result['summary'].append(f'{name}: {value}')
        if data_res.get('evaluation_recommendation', {}).get('warnings'):
            result['summary'] += data_res['evaluation_recommendation']['warnings']
    else:
        result['limitations'].append('No CSV supplied; data checks not assessed.')
    has_warnings = bool(result['summary'])
    if not has_warnings:
        result['summary'] = ['Deterministic checks completed; scientific validity is unassessed.']
    return result, (1 if has_warnings else 0), mismatches


def _filter_check(result, summary=False, ledger=None, full=False, mismatches=0):
    if summary or ledger:
        for key in ('headings', 'captions', 'claim_candidates', 'number_ledger'):
            if key != ledger:
                result['document'][key + '_total'] = len(result['document'].pop(key))
        if summary and 'comparisons' in result:
            result['comparison_count'] = len(result.pop('comparisons'))
            result['mismatch_count'] = mismatches
        if result.get('data') and summary:
            data = result['data']
            result['data'] = {k: data[k] for k in ('path', 'sha256', 'roles', 'n_rows')}
        result['limitations'].append('Filtered view; inspect complete evidence before review.')
    if not (full or summary or ledger):
        for key in ('headings', 'captions', 'claim_candidates', 'number_ledger'):
            values = result['document'][key]
            result['document'][key + '_total'] = len(values)
            result['document'][key] = values[:20]
        result['limitations'].append('Console ledgers show at most 20 entries each; use --full or --save for complete evidence.')
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)

    d = sub.add_parser('doctor')
    d.add_argument('--workspace', default='.')
    d.add_argument('--compact', action='store_true')

    profile = sub.add_parser('profile')
    profile.add_argument('--workspace', default='.')
    profile.add_argument('--path')
    profile.add_argument('--compact', action='store_true')

    c = sub.add_parser('check')
    c.add_argument('document')
    c.add_argument('--data')
    c.add_argument('--unit')
    c.add_argument('--split')
    c.add_argument('--target')
    c.add_argument('--save')
    c.add_argument('--full', action='store_true', help='Print complete ledgers; default prints first 20 entries with totals')
    c.add_argument('--compact', action='store_true')
    view = c.add_mutually_exclusive_group()
    view.add_argument('--summary', action='store_true')
    view.add_argument('--ledger', choices=['headings', 'captions', 'claim_candidates', 'number_ledger'])
    c.add_argument('--compare', help='JSON list of manuscript and CSV cell mappings')
    c.add_argument('--workspace', default='.')

    r = sub.add_parser('plan')
    r.add_argument('--mode', choices=['quick', 'standard', 'deep'], default='standard')
    r.add_argument('--task', choices=['audit', 'peer_review', 'defense', 'supervision'], default='peer_review')
    r.add_argument('--field', default='')
    r.add_argument('--methods', default='')
    r.add_argument('--long', action='store_true')
    r.add_argument('--previous', action='store_true')
    r.add_argument('--slim', action='store_true')
    r.add_argument('--available-reviewer', action='append')
    r.add_argument('--risk', choices=RISK_KINDS, action='append', default=[])
    r.add_argument('--budget-json')
    r.add_argument('--compact', action='store_true')

    st = sub.add_parser('start', help='Combined profile, plan/routing, and optional document check summary')
    st.add_argument('document', nargs='?')
    st.add_argument('--workspace', default='.')
    st.add_argument('--mode', choices=['quick', 'standard', 'deep'], default='standard')
    st.add_argument('--task', choices=['audit', 'peer_review', 'defense', 'supervision'], default='peer_review')
    st.add_argument('--field', default='')
    st.add_argument('--methods', default='')
    st.add_argument('--long', action='store_true')
    st.add_argument('--previous', action='store_true')
    st.add_argument('--slim', action='store_true')
    st.add_argument('--data')
    st.add_argument('--unit')
    st.add_argument('--split')
    st.add_argument('--target')
    st.add_argument('--available-reviewer', action='append')
    st.add_argument('--risk', choices=RISK_KINDS, action='append', default=[])
    st.add_argument('--budget-json')
    st.add_argument('--compact', action='store_true')

    routing = sub.add_parser('route')
    routing.add_argument('--task-kind', choices=TASK_KINDS, default='unknown')
    routing.add_argument('--mode', choices=['quick', 'standard', 'deep'], default='standard')
    routing.add_argument('--risk', choices=RISK_KINDS, action='append', default=[])
    routing.add_argument('--available-reviewer', action='append')
    routing.add_argument('--budget-json')
    routing.add_argument('--compact', action='store_true')

    state = sub.add_parser('state')
    state.add_argument('--summary', action='store_true')
    state.add_argument('--compact', action='store_true')
    state.add_argument('graph')
    state.add_argument('--workspace', default='.')
    state.add_argument('--context')
    state.add_argument('--previous')
    state.add_argument('--save')

    execution = sub.add_parser('execute', help='Run only explicit trusted commands with budgets and retained evidence')
    execution.add_argument('plan')
    execution.add_argument('--workspace', default='.')
    execution.add_argument('--save', required=True)
    execution.add_argument('--resume', action='store_true')
    execution.add_argument('--compact', action='store_true')

    sg = sub.add_parser('scaffold-graph', help='Generate a starter dependency graph.json for state checks')
    sg.add_argument('document')
    sg.add_argument('--workspace', default='.')
    sg.add_argument('--extra', action='append', default=[])
    sg.add_argument('--save')
    sg.add_argument('--compact', action='store_true')

    sr = sub.add_parser('scaffold-review', help='Generate a schema-valid v0.4.0 or v0.1.0 lite review JSON draft')
    sr.add_argument('document')
    sr.add_argument('--data')
    sr.add_argument('--mode', choices=['audit', 'peer_review', 'defense', 'supervision'], default='peer_review')
    sr.add_argument('--lite', action='store_true')
    sr.add_argument('--save')
    sr.add_argument('--compact', action='store_true')

    rd = sub.add_parser('render', help='Deterministically render review JSON (v0.4.0 or v0.1.0) to output-template Markdown')
    rd.add_argument('review_json')
    rd.add_argument('--out')
    rd.add_argument('--compact', action='store_true')

    a = p.parse_args(argv)
    code = 0
    try:
        if a.command == 'doctor':
            result = doctor(a.workspace)
            code = 0 if result['python']['supported'] else 1
        elif a.command == 'profile':
            result = load(resolve_path(a.path, a.workspace))
        elif a.command == 'execute':
            result = execute(
                json.loads(Path(a.plan).read_text()),
                a.workspace,
                Path(a.workspace) / a.save,
                resume=a.resume,
                protected=[a.plan],
            )
            code = 0 if result['status'] == 'completed' else 2
        elif a.command == 'start':
            prof = load(resolve_path(workspace=a.workspace))
            eff_field = a.field or (prof.get('profile', {}).get('field') or '')
            eff_methods = a.methods or (prof.get('profile', {}).get('methods') or '')
            routing_res = route_review(
                task_kind='research',
                mode=a.mode,
                risks=a.risk,
                available_reviewers=a.available_reviewer,
                budget=json.loads(a.budget_json) if a.budget_json else None,
            )
            plan_res = plan(
                mode=a.mode, task=a.task, field=eff_field, methods=eff_methods,
                long=a.long, previous=a.previous, slim=a.slim,
            )
            plan_res['review_route'] = routing_res
            result = {'profile': prof, 'plan': plan_res, 'document_check': None}
            check_code = 0
            if a.document:
                check_res, check_code, mismatches = _run_check(
                    a.document, a.data, a.unit, a.split, a.target, None,
                )
                result['document_check'] = _filter_check(check_res, summary=True, mismatches=mismatches)
            code = 2 if routing_res['status'] == 'blocked' else check_code
        elif a.command in ('plan', 'route'):
            routing_res = route_review(
                task_kind='research' if a.command == 'plan' else a.task_kind,
                mode=a.mode,
                risks=a.risk,
                available_reviewers=a.available_reviewer,
                budget=json.loads(a.budget_json) if a.budget_json else None,
            )
            if a.command == 'plan':
                result = plan(
                    mode=a.mode, task=a.task, field=a.field, methods=a.methods,
                    long=a.long, previous=a.previous, slim=a.slim,
                )
                result['review_route'] = routing_res
            else:
                result = routing_res
            code = 2 if routing_res['status'] == 'blocked' else 0
        elif a.command == 'check':
            result, code, mismatches = _run_check(
                a.document, a.data, a.unit, a.split, a.target, a.compare,
            )
            if a.save:
                protected = {
                    Path(a.document).resolve(),
                    resolve_path(workspace=a.workspace).resolve(),
                    (Path(a.workspace) / '.reo/profile.md').resolve(),
                    Path.home() / '.config/reo/profile.md',
                }
                if a.compare:
                    protected.add(Path(a.compare).resolve())
                if a.data:
                    protected.add(Path(a.data).resolve())
                if Path(a.save).resolve() in protected:
                    raise ValueError('save path must not overwrite input document or CSV, mapping or profile')
                save_json(a.save, result)
            result = _filter_check(result, summary=a.summary, ledger=a.ledger, full=a.full, mismatches=mismatches)
        elif a.command == 'scaffold-graph':
            result = scaffold_graph(a.document, a.workspace, extra_files=a.extra)
            if a.save:
                protected = {Path(a.document).resolve()} | {Path(e).resolve() for e in a.extra}
                if Path(a.save).resolve() in protected:
                    raise ValueError('save path must not overwrite input documents')
                save_json(a.save, result)
        elif a.command == 'scaffold-review':
            doc = check_document(Path(a.document))
            data_res = check_csv(Path(a.data)) if a.data else None
            result = scaffold_review(doc, data_check=data_res, mode=a.mode, lite=a.lite)
            if a.save:
                protected = {Path(a.document).resolve()}
                if a.data:
                    protected.add(Path(a.data).resolve())
                if Path(a.save).resolve() in protected:
                    raise ValueError('save path must not overwrite input document or CSV')
                save_json(a.save, result)
        elif a.command == 'render':
            data = json.loads(Path(a.review_json).read_text(encoding='utf-8'))
            md = render_markdown(data)
            if a.out:
                if Path(a.out).resolve() == Path(a.review_json).resolve():
                    raise ValueError('output path must not overwrite input JSON')
                save_text(a.out, md)
                result = {'written': str(a.out), 'schema_version': data.get('schema_version')}
            else:
                print(md, end='')
                return 0
        else:
            graph = json.loads(Path(a.graph).read_text())
            context = json.loads(Path(a.context).read_text()) if a.context else {}
            source_files = sorted(
                x for folder in ('tools', 'scripts', 'assets')
                for x in (ROOT / folder).rglob('*')
                if x.is_file() and x.suffix in ('.py', '.json')
            )
            tool_hash = hashlib.sha256(
                b''.join(str(x.relative_to(ROOT)).encode() + b'\0' + x.read_bytes() + b'\0' for x in source_files)
            ).hexdigest()
            profile_path = resolve_path(workspace=a.workspace)
            context = {
                **context,
                'plugin_version': version(),
                'tools_hash': tool_hash,
                'profile_hash': hashlib.sha256(profile_path.read_bytes()).hexdigest() if profile_path.is_file() else None,
            }
            current = build(graph, a.workspace, context)
            previous = json.loads(Path(a.previous).read_text()) if a.previous else None
            result = {'state': current, 'delta': compare(previous, current)}
            if a.save:
                inputs = {Path(a.graph).resolve(), *((Path(a.previous).resolve(),) if a.previous else ())}
                inputs |= {(Path(a.workspace) / n['path']).resolve() for n in current['nodes'].values()}
                inputs.add(profile_path.resolve())
                if a.context:
                    inputs.add(Path(a.context).resolve())
                if Path(a.save).resolve() in inputs:
                    raise ValueError('save path must not overwrite graph, previous state or evidence')
                save_json(a.save, current)
            if a.summary:
                result.pop('state')

        compact = getattr(a, 'compact', False) or (a.command in ('check', 'state') and getattr(a, 'summary', False))
        formatting = {'separators': (',', ':')} if compact else {'indent': 2}
        print(json.dumps(result, ensure_ascii=False, allow_nan=False, **formatting))
        return code
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile, ParseError, csv.Error) as error:
        print(json.dumps({'error': str(error)}, ensure_ascii=False))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
