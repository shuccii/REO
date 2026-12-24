#!/usr/bin/env python3
"""Scaffold review graphs/JSON drafts and deterministically render output-template Markdown."""
import datetime
import re
from pathlib import Path

TEN_DIMENSIONS = (
    'question_significance',
    'novelty_literature',
    'logic_claims',
    'design_identifiability',
    'data_measurement',
    'statistics_uncertainty',
    'domain_validity',
    'reproducibility',
    'communication_defense',
    'ethics_governance',
)

ALWAYS_REVIEW_RE = re.compile(r'abstract|要旨|概要|conclusion|結論|まとめ|summary', re.IGNORECASE)
SEVERITY_MAP = {
    'critical': ('致命的', 0),
    '致命的': ('致命的', 0),
    'major': ('重大', 1),
    '重大': ('重大', 1),
    'medium': ('中', 2),
    '中': ('中', 2),
    'minor': ('軽', 3),
    '軽': ('軽', 3),
}
CLAIM_STATUS_JA = {
    'supported': '支持される',
    'limited': '限定的',
    'unsupported': '根拠不足',
    'invalidated': '矛盾',
    'not_assessed': '根拠不足',
}
DISCLAIMER = 'このレビューは助言です。指導教員の判断や承認、提出の可否の代わりにはなりません。'


def _slug(text, fallback):
    s = re.sub(r'[^A-Za-z0-9]+', '-', text).strip('-').lower()
    return s[:32] or fallback


def _relative_to_workspace(path, workspace):
    root = Path(workspace).resolve()
    resolved = Path(path).resolve()
    if not resolved.is_relative_to(root):
        raise ValueError(f'path must remain inside workspace: {path}')
    return resolved.relative_to(root).as_posix()


def scaffold_graph(document, workspace, extra_files=()):
    """Build a review_state graph.json skeleton with section line spans for text/md."""
    doc_path = Path(document).resolve()
    rel_doc = _relative_to_workspace(doc_path, workspace)
    nodes = []
    suffix = doc_path.suffix.lower()

    if suffix in ('.md', '.txt'):
        lines = doc_path.read_text(encoding='utf-8', errors='replace').splitlines()
        headings = []
        for idx, line in enumerate(lines, 1):
            m = re.match(r'^(#{1,6})\s+(.*)', line)
            if m:
                headings.append((idx, m.group(2).strip()))
        if headings:
            seen_ids = set()
            section_ids = []
            for pos, (start, title) in enumerate(headings):
                end = headings[pos + 1][0] - 1 if pos + 1 < len(headings) else len(lines)
                base_id = f'sec-{pos + 1}-{_slug(title, "section")}'
                node_id = base_id
                n = 2
                while node_id in seen_ids:
                    node_id = f'{base_id}-{n}'
                    n += 1
                seen_ids.add(node_id)
                section_ids.append((node_id, title))
                nodes.append({
                    'id': node_id,
                    'path': rel_doc,
                    'lines': [start, max(start, end)],
                    'depends_on': [],
                    'always_review': bool(ALWAYS_REVIEW_RE.search(title)),
                })
            # Sections that synthesize claims depend on all non-always-review sections.
            body_ids = [nid for nid, title in section_ids if not ALWAYS_REVIEW_RE.search(title)]
            for node in nodes:
                if node['always_review']:
                    node['depends_on'] = [bid for bid in body_ids if bid != node['id']]
        else:
            nodes.append({
                'id': 'doc-main',
                'path': rel_doc,
                'depends_on': [],
                'always_review': True,
            })
    else:
        nodes.append({
            'id': 'doc-main',
            'path': rel_doc,
            'depends_on': [],
            'always_review': True,
        })

    existing_ids = {n['id'] for n in nodes}
    for idx, extra in enumerate(extra_files, 1):
        rel_extra = _relative_to_workspace(extra, workspace)
        nid = f'extra-{idx}-{_slug(Path(extra).stem, "file")}'
        while nid in existing_ids:
            nid = f'{nid}-x'
        existing_ids.add(nid)
        nodes.append({
            'id': nid,
            'path': rel_extra,
            'depends_on': [],
            'always_review': False,
        })

    return {'nodes': nodes}


def scaffold_review(doc_check, data_check=None, mode='peer_review', lite=False):
    """Build a valid v0.4.0 (research-review) or v0.1.0 (review-lite) draft JSON."""
    if mode not in ('audit', 'peer_review', 'defense', 'supervision'):
        raise ValueError('invalid review mode: ' + str(mode))
    doc_path = doc_check['path']
    doc_name = Path(doc_path).name
    doc_sha = doc_check['sha256'][:12]
    now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

    candidates = doc_check.get('claim_candidates') or []
    if lite:
        claims = [
            {
                'id': f'C{i}',
                'text': c['text'],
                'locator': f"{doc_name}#block-{c['block']}",
                'evidence': '未確認',
                'status': '未評価',
            }
            for i, c in enumerate(candidates[:5], 1)
        ] or [
            {
                'id': 'C1',
                'text': '中心主張(原稿確認後に記入)',
                'locator': doc_name,
                'evidence': '未確認',
                'status': '未評価',
            }
        ]
        tools_note = f"reo.py check ({doc_name} sha256:{doc_sha}"
        if data_check:
            tools_note += f", {Path(data_check['path']).name} sha256:{data_check['sha256'][:12]}"
        tools_note += ')'
        return {
            'schema_version': '0.1.0',
            'target': doc_name,
            'mode': mode,
            'premises': {
                'scope': f"{doc_name} (blocks: {doc_check.get('blocks', 0)}) / 意味的読解は未実施",
                'profile': '未確認',
                'tools': tools_note,
                'independent_review': '未実施',
            },
            'strengths': [],
            'claims': claims,
            'findings': [],
            'previous_changes': [],
            'coverage': '評価していない(下書き段階。全10観点の確認が必要)',
            'next_actions': ['中心主張と根拠ファイルを精読し、claims/findings を埋める。'],
        }

    sources = [
        {
            'source_id': 'src-doc',
            'title': doc_name,
            'locator': f'{doc_path} (sha256:{doc_sha})',
            'access': 'private',
            'observed_at': now,
            'status': 'partial',
            'limitations': ['Draft scaffolded from deterministic extraction; semantic reading not completed.'],
        }
    ]
    if data_check:
        sources.append({
            'source_id': 'src-data',
            'title': Path(data_check['path']).name,
            'locator': f"{data_check['path']} (sha256:{data_check['sha256'][:12]})",
            'access': 'private',
            'observed_at': now,
            'status': 'partial',
            'limitations': ['Draft scaffolded from CSV summary; semantic inspection not completed.'],
        })

    claims = [
        {
            'claim_id': f'claim-{i}',
            'text': c['text'],
            'locator': f"{doc_name}#block-{c['block']}",
            'status': 'not_assessed',
            'evidence_refs': [],
            'material_limitations': ['Scaffolded candidate; confirm wording and evidence before assessing.'],
        }
        for i, c in enumerate(candidates[:5], 1)
    ] or [
        {
            'claim_id': 'claim-1',
            'text': 'Central claim to be confirmed from the manuscript.',
            'locator': doc_name,
            'status': 'not_assessed',
            'evidence_refs': [],
            'material_limitations': ['Placeholder created by scaffold-review; replace with actual central claim.'],
        }
    ]

    coverage = [
        {
            'dimension': dim,
            'status': 'not_assessed',
            'reason': 'Scaffolded draft; semantic review of this dimension has not yet been performed.',
            'evidence_refs': [],
        }
        for dim in TEN_DIMENSIONS
    ]

    return {
        'schema_version': '0.4.0',
        'report_id': f'review-{_slug(Path(doc_name).stem, "doc")}-{doc_sha[:8]}',
        'review_mode': mode,
        'scope': {
            'subject': doc_name,
            'included': [f'{doc_name} (sha256:{doc_sha})'],
            'excluded': [],
            'limitations': ['Scaffold generated automatically; no scientific validity assessment performed.'],
        },
        'sources': sources,
        'claims': claims,
        'coverage': coverage,
        'findings': [],
        'questions': [],
        'unresolved': [
            {
                'issue': 'Initial scaffold only; full semantic review and independent verification are pending.',
                'affected_claims': [claims[0]['claim_id']],
                'evidence_needed': ['Full reading of manuscript and underlying evidence'],
                'impact': 'material',
            }
        ],
        'next_actions': [
            {
                'action': 'Inspect primary manuscript passages and supporting data to assess all claims and coverage dimensions.',
                'related_findings': [],
                'acceptance_condition': 'All claims carry evidence_refs and all 10 dimensions are assessed or justified N/A.',
            }
        ],
        'readiness': 'insufficient_evidence',
        'faculty_approval': {'status': 'not_assessed', 'evidence_refs': []},
    }


def _escape_cell(value):
    return str(value).replace('|', '\\|').replace('\n', ' ').strip()


def render_markdown(data):
    """Deterministically render v0.4.0 or v0.1.0 review JSON into output-template.md format."""
    if not isinstance(data, dict):
        raise ValueError('review JSON must be an object')
    ver = data.get('schema_version')
    if ver == '0.1.0':
        return _render_lite(data)
    if ver == '0.4.0':
        return _render_v04(data)
    raise ValueError('unsupported review schema_version: ' + str(ver))


def _render_findings_section(items):
    if not items:
        return ['該当なし']
    ordered = sorted(items, key=lambda x: SEVERITY_MAP.get(x['severity'], ('軽', 9))[1])
    lines = []
    for idx, f in enumerate(ordered, 1):
        sev_label = SEVERITY_MAP.get(f['severity'], (f['severity'], 9))[0]
        header_loc = f"{f['locator']} → {f['claim_id']}" if f.get('locator') and f.get('claim_id') else (f.get('locator') or f.get('claim_id') or '箇所未指定')
        lines.append(f"### {idx}. 【{sev_label}】{f['summary']}({header_loc})")
        lines.append(f"- 問題点: {f['mechanism']}")
        if f.get('alternative'):
            lines.append(f"- 別の説明: {f['alternative']}")
        if f.get('computation'):
            lines.append(f"- 計算による確認: {f['computation']}")
        lines.append(f"- 修正案: {f['correction']}")
        lines.append(f"- 修正できたと判断する条件: {f['acceptance_condition']}")
        lines.append('')
    return lines[:-1] if lines and lines[-1] == '' else lines


def _render_lite(data):
    p = data.get('premises', {})
    lines = [
        f"# {data['target']}のレビュー",
        '',
        '## 前提',
        f"- 対象と範囲: {p.get('scope', '未記載')}",
        f"- プロファイル / 推定: {p.get('profile', '未記載')}",
        f"- 使用ツール: {p.get('tools', '未実行')}",
        f"- 独立した確認の有無: {p.get('independent_review', '未実施')}",
        '',
        '## 良い点',
    ]
    lines += [f'- {s}' for s in data.get('strengths', [])] or ['- 該当なし']
    lines += ['', '## 主張と根拠の対応', '| ID | 主張(場所) | 根拠 | 判定 |', '|---|---|---|---|']
    for c in data.get('claims', []):
        loc = f" ({c['locator']})" if c.get('locator') else ''
        lines.append(f"| {_escape_cell(c['id'])} | {_escape_cell(c['text'] + loc)} | {_escape_cell(c.get('evidence', '未確認'))} | {_escape_cell(c.get('status', '未評価'))} |")
    lines += ['', '## 指摘(重大な順)']
    lines += _render_findings_section(data.get('findings', []))
    lines += ['', '## 前回からの変化']
    prev = data.get('previous_changes', [])
    if prev:
        lines += ['| 前回の指摘 | 今回の状態 | 根拠 |', '|---|---|---|']
        for item in prev:
            lines.append(f"| {_escape_cell(item['finding_id'])} | {_escape_cell(item['status'])} | {_escape_cell(item['evidence'])} |")
    else:
        lines.append('前回のレビューなし')
    lines += ['', '## 10観点の確認状況', data.get('coverage', '評価していない')]
    lines += ['', '## 次にやること(優先順)']
    lines += [f'{i}. {a}' for i, a in enumerate(data.get('next_actions', []), 1)] or ['1. 該当なし']
    lines += ['', DISCLAIMER]
    return '\n'.join(lines) + '\n'


def _render_v04(data):
    scope = data['scope']
    sources_by_id = {s['source_id']: s for s in data.get('sources', [])}
    included = ', '.join(scope.get('included', []))
    excluded = ', '.join(scope.get('excluded', [])) or 'なし'
    lims = '; '.join(scope.get('limitations', [])) or 'なし'
    approval = data.get('faculty_approval', {}).get('status', 'not_assessed')

    lines = [
        f"# {scope['subject']}のレビュー",
        '',
        '## 前提',
        f"- 対象と範囲: {included} / 除外: {excluded}",
        f"- 制約: {lims}",
        f"- レビュー形式 / readiness: {data['review_mode']} / {data['readiness']}",
        f"- 教員承認の状態: {approval}",
        '',
        '## 良い点',
        '- 該当なし(v0.4.0 JSON では strengths を別管理)',
        '',
        '## 主張と根拠の対応',
        '| ID | 主張(場所) | 根拠 | 判定 |',
        '|---|---|---|---|',
    ]
    for c in data.get('claims', []):
        refs = ', '.join(
            f"{rid}({sources_by_id[rid]['locator']})" if rid in sources_by_id else rid
            for rid in c.get('evidence_refs', [])
        ) or '未確認'
        status = CLAIM_STATUS_JA.get(c['status'], c['status'])
        lines.append(f"| {_escape_cell(c['claim_id'])} | {_escape_cell(c['text'] + ' (' + c['locator'] + ')')} | {_escape_cell(refs)} | {status} |")

    norm_findings = []
    for f in data.get('findings', []):
        norm_findings.append({
            'severity': f['severity'],
            'summary': f"{f['finding_id']}: {f['mechanism'][:60]}",
            'locator': ', '.join(f.get('evidence_refs', [])) or '未指定',
            'claim_id': ', '.join(f.get('affected_claims', [])),
            'mechanism': f['mechanism'],
            'correction': f['correction'],
            'acceptance_condition': f['acceptance_condition'],
        })
    lines += ['', '## 指摘(重大な順)']
    lines += _render_findings_section(norm_findings)

    resolved_items = [f for f in data.get('findings', []) if f.get('resolution') == 'resolved']
    lines += ['', '## 前回からの変化']
    if resolved_items:
        lines += ['| 前回の指摘 | 今回の状態 | 根拠 |', '|---|---|---|']
        for f in resolved_items:
            ev = ', '.join(f.get('resolution_evidence_refs', [])) or '未記載'
            lines.append(f"| {_escape_cell(f['finding_id'])} | 解消 | {_escape_cell(ev)} |")
    else:
        lines.append('前回のレビューなし')

    lines += ['', '## 10観点の確認状況']
    for cov in data.get('coverage', []):
        lines.append(f"- {cov['dimension']}: {cov['status']} ({cov['reason']})")

    lines += ['', '## 次にやること(優先順)']
    actions = data.get('next_actions', [])
    if actions:
        for i, a in enumerate(actions, 1):
            lines.append(f"{i}. {a['action']} (完了条件: {a['acceptance_condition']})")
    else:
        lines.append('1. 該当なし')

    lines += ['', DISCLAIMER]
    return '\n'.join(lines) + '\n'
