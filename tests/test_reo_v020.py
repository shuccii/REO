"""Comprehensive tests for Re.O v0.20.0 upgrades."""
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'scripts'))


def run_reo(*args, cwd=None):
    proc = subprocess.run(
        [sys.executable, '-B', str(ROOT / 'tools/reo.py'), *args],
        cwd=cwd, capture_output=True, text=True,
    )
    return proc.returncode, proc.stdout, proc.stderr


class ProfileAndPlanV020Tests(unittest.TestCase):
    def test_english_keywords_and_ml_fallback(self):
        from reo_profile import probes_for
        self.assertEqual(probes_for({'field': 'Materials Science'}), ['materials-ml.md'])
        self.assertEqual(probes_for({'field': 'Organic Chemistry'}), ['chemistry-synthesis.md'])
        self.assertEqual(probes_for({'field': 'Clinical Medicine'}), ['bio-experimental.md'])
        self.assertEqual(probes_for({'field': '', 'methods': 'Machine Learning'}), ['data-ml-general.md'])
        self.assertEqual(probes_for({'field': 'Machine Learning'}), ['data-ml-general.md'])

    def test_plan_methods_slim_and_routing(self):
        from review_plan import plan
        r = plan(mode='standard', task='peer_review', field='', methods='計算・シミュレーション', slim=True)
        self.assertNotIn('references/modes.md', r['references'])
        self.assertIn('references/probes/simulation-theory.md', r['references'])
        self.assertIn('mode_summary', r)
        self.assertIn('tier2_substantive_and_review', r['model_routing'])

    def test_start_command_combines_steps_and_compact(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p / 'draft.md').write_text('# Abstract\nAccuracy was 95.2% on 1,102 samples.\n')
            code, out, _ = run_reo('start', 'draft.md', '--mode', 'quick', '--slim', '--compact',
                                   '--available-reviewer', 'rev-1', cwd=d)
            self.assertEqual(code, 0, out)
            self.assertEqual(len(out.strip().splitlines()), 1)
            data = json.loads(out)
            self.assertIn('profile', data)
            self.assertIn('plan', data)
            self.assertIn('document_check', data)
            self.assertNotIn('references/modes.md', data['plan']['references'])
            self.assertEqual(data['plan']['review_route']['assigned_reviewers'], ['rev-1'])

    def test_statistical_tools_support_compact(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            csv_path = p / 'd.csv'
            csv_path.write_text('group,y\nA,1.1\nA,2.3\nA,3.7\nB,4.2\nB,5.8\nB,6.4\n')
            proc = subprocess.run(
                [sys.executable, '-B', str(ROOT / 'tools/choose_evaluation.py'), str(csv_path), '--target', 'y', '--compact'],
                capture_output=True, text=True,
            )
            self.assertIn(proc.returncode, (0, 1))
            self.assertEqual(len(proc.stdout.strip().splitlines()), 1)
            self.assertEqual(json.loads(proc.stdout)['task'], 'regression')


class MultiFormatAndCheckTests(unittest.TestCase):
    def test_pptx_parsing_with_notes(self):
        slide_xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
            'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
            '<p:cSld><p:spTree>'
            '<p:sp><p:nvSpPr><p:nvPr><p:ph type="title"/></p:nvPr></p:nvSpPr>'
            '<p:txBody><a:p><a:r><a:t>Results Overview</a:t></a:r></a:p></p:txBody></p:sp>'
            '<p:sp><p:txBody><a:p><a:r><a:t>MAE was 0.031 on 1,102 structures.</a:t></a:r></a:p></p:txBody></p:sp>'
            '</p:spTree></p:cSld></p:sld>'
        )
        notes_xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<p:notes xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
            'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
            '<p:cSld><p:spTree><p:sp><p:txBody><a:p><a:r><a:t>Speaker note 42.</a:t></a:r></a:p></p:txBody></p:sp></p:spTree></p:cSld></p:notes>'
        )
        with tempfile.TemporaryDirectory() as d:
            pptx = Path(d) / 'talk.pptx'
            with zipfile.ZipFile(pptx, 'w') as z:
                z.writestr('ppt/slides/slide1.xml', slide_xml)
                z.writestr('ppt/notesSlides/notesSlide1.xml', notes_xml)
            code, out, _ = run_reo('check', 'talk.pptx', '--full', cwd=d)
            self.assertEqual(code, 0, out)
            doc = json.loads(out)['document']
            self.assertEqual(doc['headings'][0]['text'], 'Results Overview')
            nums = [n['text'] for n in doc['number_ledger']]
            self.assertTrue(any('1,102' in t for t in nums), nums)
            self.assertTrue(any('0.031' in t for t in nums), nums)
            self.assertTrue(all('section' in n and 'context' in n for n in doc['number_ledger']))

    def test_tex_parsing_and_refs(self):
        tex_body = (
            '% ignored comment 999\n'
            '\\section{Introduction}\n'
            'As shown in Fig. 1 and \\ref{sec:missing}, accuracy reached 95\\%.\n'
            '\\caption{Figure 1 parity plot.}\n'
            '\\cite{known_key} and \\cite{missing_key}.\n'
            '\\bibitem{known_key} Ref text.\n'
        )
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'paper.tex').write_text(tex_body, encoding='utf-8')
            code, out, _ = run_reo('check', 'paper.tex', '--full', cwd=d)
            doc = json.loads(out)['document']
            self.assertEqual(doc['headings'][0]['text'], 'Introduction')
            self.assertNotIn('999', [n['text'] for n in doc['number_ledger']])
            self.assertEqual(doc['document_checks']['latex_refs']['undefined_refs'], ['sec:missing'])
            self.assertEqual(doc['document_checks']['latex_refs']['undefined_cites'], ['missing_key'])

    def test_ipynb_audit_detects_anomalies(self):
        nb = {
            'cells': [
                {'cell_type': 'markdown', 'source': ['# Analysis\n']},
                {'cell_type': 'code', 'execution_count': 2, 'outputs': [], 'source': ['x=1']},
                {'cell_type': 'code', 'execution_count': 1, 'outputs': [{'output_type': 'stream', 'text': ['loss=nan']}], 'source': ['print(x)']},
                {'cell_type': 'code', 'execution_count': None, 'outputs': [], 'source': ['y=2']},
                {'cell_type': 'code', 'execution_count': 3, 'outputs': [{'output_type': 'error', 'ename': 'ValueError'}], 'source': ['raise ValueError']},
            ]
        }
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'exp.ipynb').write_text(json.dumps(nb), encoding='utf-8')
            code, out, _ = run_reo('check', 'exp.ipynb', '--full', cwd=d)
            self.assertEqual(code, 1)
            audit = json.loads(out)['document']['document_checks']['notebook_audit']
            # Notebook cell indices are 1-based across all cells (cell 1 is markdown).
            self.assertEqual(audit['unexecuted_code_cells'], [4])
            self.assertEqual(audit['out_of_order_cells'], [3])
            self.assertEqual(audit['nonfinite_outputs'], [3])
            self.assertEqual(audit['error_outputs'], [5])

    def test_comma_numbers_fig_refs_and_md_table_sum(self):
        md = (
            '# Results\n'
            'We tested 11,240 genes across Figure 1 and Figure 2.\n\n'
            'Figure 1 expression distribution.\n\n'
            '| Group | Count |\n'
            '|---|---|\n'
            '| A | 10 |\n'
            '| B | 20 |\n'
            '| Total | 35 |\n'
        )
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'ms.md').write_text(md, encoding='utf-8')
            code, out, _ = run_reo('check', 'ms.md', '--full', cwd=d)
            self.assertEqual(code, 1)
            doc = json.loads(out)['document']
            self.assertTrue(any('11,240' in n['text'] for n in doc['number_ledger']))
            self.assertEqual(doc['document_checks']['figure_table_refs']['missing_captions'], ['fig:2'])
            self.assertEqual(len(doc['document_checks']['markdown_tables']['sum_mismatches']), 1)

    def test_compare_cells_rounding_and_scale(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p / 'a.md').write_text('Error was 0.031, gain was 16%.')
            (p / 'data.csv').write_text('err,gain\n0.0314,0.1602\n')
            (p / 'map.json').write_text(json.dumps([
                {'block': 1, 'text': '0.031', 'row': 1, 'column': 'err', 'tolerance': 'rounding'},
                {'block': 1, 'text': '16%', 'row': 1, 'column': 'gain', 'scale': 'ratio_to_percent', 'tolerance': 'rounding'},
            ]))
            code, out, _ = run_reo('check', 'a.md', '--data', 'data.csv', '--compare', 'map.json', cwd=d)
            self.assertEqual(code, 0, out)
            comps = json.loads(out)['comparisons']
            self.assertTrue(all(c['match'] for c in comps))
            # Strict mismatch still triggers exit 1 without tolerance.
            (p / 'strict.json').write_text(json.dumps([{'block': 1, 'text': '0.031', 'row': 1, 'column': 'err'}]))
            code_strict, _, _ = run_reo('check', 'a.md', '--data', 'data.csv', '--compare', 'strict.json', cwd=d)
            self.assertEqual(code_strict, 1)


class ScaffoldAndRenderTests(unittest.TestCase):
    def test_scaffold_graph_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p / 'draft.md').write_text('# Abstract\nSummary.\n\n# Methods\nStep 1.\n\n# Conclusion\nDone.\n')
            code, out, _ = run_reo('scaffold-graph', 'draft.md', '--save', 'graph.json', cwd=d)
            self.assertEqual(code, 0, out)
            graph = json.loads((p / 'graph.json').read_text())
            self.assertTrue(any(n['always_review'] for n in graph['nodes']))
            code2, out2, _ = run_reo('state', 'graph.json', '--summary', cwd=d)
            self.assertEqual(code2, 0, out2)

    def test_scaffold_review_v04_validates_and_renders(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p / 'draft.md').write_text('# Results\nWe demonstrated a lower error of 0.12.\n')
            code, out, _ = run_reo('scaffold-review', 'draft.md', '--save', 'review.json', cwd=d)
            self.assertEqual(code, 0, out)
            val = subprocess.run(
                [sys.executable, '-B', str(ROOT / 'scripts/validate_research_review.py'), '--json', str(p / 'review.json')],
                capture_output=True, text=True,
            )
            self.assertEqual(val.returncode, 0, val.stdout + val.stderr)
            rc, md_out, _ = run_reo('render', 'review.json', cwd=d)
            self.assertEqual(rc, 0, md_out)
            for heading in ('## 前提', '## 良い点', '## 主張と根拠の対応', '## 指摘(重大な順)',
                            '## 前回からの変化', '## 10観点の確認状況', '## 次にやること(優先順)'):
                self.assertIn(heading, md_out)

    def test_scaffold_review_lite_and_render(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            (p / 'draft.md').write_text('# Results\nWe proved X.\n')
            code, out, _ = run_reo('scaffold-review', 'draft.md', '--lite', '--save', 'lite.json', cwd=d)
            self.assertEqual(code, 0, out)
            lite = json.loads((p / 'lite.json').read_text())
            self.assertEqual(lite['schema_version'], '0.1.0')
            lite['findings'] = [{
                'id': 'F1', 'severity': '重大', 'summary': 'Split leakage',
                'locator': 'draft.md#block-2', 'claim_id': 'C1',
                'mechanism': 'Same group in train and test',
                'correction': 'Use GroupKFold',
                'acceptance_condition': 'split_audit reports zero overlap',
                'status': 'open',
            }]
            (p / 'lite.json').write_text(json.dumps(lite, ensure_ascii=False))
            rc, md_out, _ = run_reo('render', 'lite.json', cwd=d)
            self.assertEqual(rc, 0, md_out)
            self.assertIn('### 1. 【重大】Split leakage', md_out)
            self.assertIn('- 修正案: Use GroupKFold', md_out)
            self.assertIn('- 修正できたと判断する条件: split_audit reports zero overlap', md_out)


class AdaptersAndStructureTests(unittest.TestCase):
    def test_claude_receipt_adapter_offline(self):
        with tempfile.TemporaryDirectory() as d:
            stream = Path(d) / 'stream.jsonl'
            stream.write_text(json.dumps({
                'type': 'result', 'subtype': 'success', 'is_error': False,
                'num_turns': 5, 'total_cost_usd': 0.12,
                'usage': {'input_tokens': 1000, 'output_tokens': 200, 'cache_read_input_tokens': 300},
            }) + '\n')
            proc = subprocess.run(
                [sys.executable, '-B', str(ROOT / 'tools/adapters/claude_receipt.py'), '--from-stream', str(stream)],
                input='{}', capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            receipt = json.loads(proc.stdout)
            self.assertEqual(receipt['status'], 'passed')
            self.assertIsNone(receipt['usage']['llm_calls'])
            self.assertEqual(receipt['usage']['tokens'], 1500)
            self.assertAlmostEqual(receipt['usage']['cost_usd'], 0.12)

    def test_codex_receipt_adapter_offline(self):
        with tempfile.TemporaryDirectory() as d:
            events = Path(d) / 'codex.jsonl'
            events.write_text('\n'.join([
                json.dumps({'type': 'turn.completed', 'usage': {'input_tokens': 400, 'output_tokens': 100}}),
            ]) + '\n')
            proc = subprocess.run(
                [sys.executable, '-B', str(ROOT / 'tools/adapters/codex_receipt.py'), '--from-jsonl', str(events)],
                input='{}', capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            receipt = json.loads(proc.stdout)
            self.assertEqual(receipt['status'], 'passed')
            self.assertIsNone(receipt['usage']['llm_calls'])
            self.assertEqual(receipt['usage']['tokens'], 500)
            self.assertIsNone(receipt['usage']['cost_usd'])

    def test_versions_docs_and_assets_aligned(self):
        versions = [
            json.loads((ROOT / '.claude-plugin/plugin.json').read_text())['version'],
            json.loads((ROOT / '.claude-plugin/marketplace.json').read_text())['plugins'][0]['version'],
            json.loads((ROOT / '.codex-plugin/plugin.json').read_text())['version'],
        ]
        self.assertEqual(versions, ['0.20.1', '0.20.1', '0.20.1'])
        readme = (ROOT / 'README.md').read_text()
        self.assertLess(readme.index('## 実行範囲・予算を守り、証跡から再開する'), readme.index('## ライセンス'))
        self.assertLess(readme.index('## ライセンス'), readme.index('## 謝辞'))
        for rel in (
            'agents/independent-reviewer.md',
            'commands/reo-check.md',
            'commands/reo-review.md',
            'skills/research-review-workflow/references/probes/data-ml-general.md',
            'assets/review-lite.schema.json',
        ):
            self.assertTrue((ROOT / rel).is_file(), rel)


    def test_pdf_caption_splitting_and_v0201_plan_guidance(self):
        from thesis_skeleton import CAPTION, _split_pdf_page_blocks
        from reo import _check_figure_table_refs
        from review_plan import plan

        page_text = (
            'Body mentions Fig. 1 and Fig. 2.\n'
            'Fig. 1 first figure caption\n'
            'Fig. 2 second figure caption\n'
        )
        blocks = _split_pdf_page_blocks(page_text)
        self.assertEqual(len(blocks), 3)
        refs = _check_figure_table_refs(blocks, CAPTION)
        self.assertEqual(refs['defined']['fig'], [1, 2])
        self.assertEqual(refs['missing_captions'], [])

        p = plan(mode='standard', task='peer_review')
        self.assertEqual(len(p['required_headings']), 8)
        self.assertIn('finding_format', p)

        skill = (ROOT / 'skills/research-review-workflow/SKILL.md').read_text()
        self.assertIn('without `pages=`', skill)
        self.assertIn('plan.required_headings', skill)


if __name__ == '__main__':
    unittest.main()
