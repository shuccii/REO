#!/usr/bin/env python3
"""Deterministic reading/output plan; this is not a scientific assessment."""
import argparse
import json


MODE_SUMMARIES = {
    'quick': 'Targeted excerpt/claim + dependencies; concise findings with evidence/fix/acceptance; expand for central-claim risk or contradictions.',
    'standard': 'Whole requested scope, rubric, phase, 1-2 probes, fixed output-template; add computation or independent review where warranted.',
    'deep': 'Standard plus cross-artifact tracing, alternative explanations, and required independent review; retain detailed evidence separately.',
}
MODEL_ROUTING = {
    'tier0_mechanical': 'local_cli_or_lightweight',
    'tier1_triage': 'fast_model',
    'tier2_substantive_and_review': 'strong_reasoning_model',
}


REQUIRED_HEADINGS = [
    '# <対象>のレビュー',
    '## 前提',
    '## 良い点',
    '## 主張と根拠の対応',
    '## 指摘(重大な順)',
    '## 前回からの変化',
    '## 10観点の確認状況',
    '## 次にやること(優先順)',
]
FINDING_FORMAT = '### N. 【致命的|重大|中|軽】<要約>(場所 → 主張ID) + 問題点 / 修正案 / 修正できたと判断する条件'


def plan(mode='standard', task='peer_review', field='', methods='', long=False, previous=False, slim=False):
    if mode not in ('quick', 'standard', 'deep') or task not in ('audit','peer_review','defense','supervision'):
        raise ValueError('invalid mode or task')
    refs=[] if slim else ['references/modes.md']
    invariants=['compute_before_numeric_claim','exact_evidence_locators','missing_evidence_is_not_error',
                'no_fabricated_execution','report_unread_scope','escalate_central_claim_risks']
    output=['coverage','prioritized_findings','correction_and_acceptance','limitations','next_actions']
    if task=='defense':
        refs+=['references/defense-and-feedback.md'];invariants+=['wait_for_answer']
    else:
        refs+=['references/assessment-rubric.md']
        if mode!='quick':refs+=['references/phase-expectations.md','references/output-template.md']
    # Field/method probes are selected, not universally loaded.
    from reo_profile import probes_for
    chosen=probes_for({'field':field,'methods':methods})
    refs+=['references/probes/'+f for f in chosen[:2]]
    if long:refs+=['references/long-manuscripts.md']
    if previous:refs+=['references/local-context-and-continuity.md']
    if task!='defense' and mode!='quick':refs+=['references/substantive-review.md']
    result=dict(mode=mode,task=task,mode_summary=MODE_SUMMARIES[mode],model_routing=MODEL_ROUTING,
                references=refs,required_output=output,invariants=invariants,
                cross_claim_check=True,scope='targeted' if mode=='quick' else 'whole_requested_scope',
                escalation='Expand scope for central-claim risk, dependency change or cross-chapter contradiction; report budget limits.')
    if task!='defense' and mode!='quick':
        result['required_headings']=list(REQUIRED_HEADINGS)
        result['finding_format']=FINDING_FORMAT
    return result


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode',choices=['quick','standard','deep'],default='standard')
    p.add_argument('--task',choices=['audit','peer_review','defense','supervision'],default='peer_review')
    p.add_argument('--field',default='');p.add_argument('--methods',default='')
    p.add_argument('--long',action='store_true');p.add_argument('--previous',action='store_true')
    p.add_argument('--slim',action='store_true',help='omit references/modes.md since mode_summary is inline')
    p.add_argument('--compact',action='store_true',help='emit compact single-line JSON')
    a=p.parse_args(argv)
    compact=a.compact
    kwargs={k:getattr(a,k) for k in ('mode','task','field','methods','long','previous','slim')}
    fmt={'separators':(',',':')} if compact else {'indent':2}
    print(json.dumps(plan(**kwargs),ensure_ascii=False,**fmt));return 0

if __name__=='__main__':raise SystemExit(main())
