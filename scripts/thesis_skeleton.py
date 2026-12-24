#!/usr/bin/env python3
"""Extract a thesis skeleton for fast, low-cost review (standard library only).

Usage:
    python3 scripts/thesis_skeleton.py THESIS.(md|txt|docx|pptx|tex|ipynb|pdf) [--out skeleton.md] [--json]

Outputs, in one pass:
- headings (outline)
- the first sentence of every paragraph ("topic-sentence reading")
- figure and table captions
- sentences with strong claim verbs, to check claim strength (flagged on topic sentences)
- overlong sentences, to check one idea per sentence (flagged on topic sentences)
Long texts are clipped to 160 characters; open the block in the full text for the rest.

The output is evidence for a reviewer, not a judgement. Every finding still has to be
checked against the full text before it is reported.
"""
import argparse
import json
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
CLAIM = re.compile(
    r'\b(prove[sd]?|establish(?:ed|es)?|develop(?:ed|s)?|demonstrat(?:ed|es)|clarif(?:ied|ies)|reveal(?:ed|s)?|confirm(?:ed|s)?|novel|first)\b'
    r'|証明|確立|開発し|明らかに|解明|実証|示した|初めて|新規',
    re.IGNORECASE)
CAPTION = re.compile(r'^\s*(fig(?:ure)?\.?|table|図|表)\s*[0-9０-９]', re.IGNORECASE)
SENT_SPLIT = re.compile(r'(?<=[。．！？!?])|(?<=\.)\s+(?=[A-Z(])')


def read_docx(path):
    with zipfile.ZipFile(path) as z:
        root = ElementTree.fromstring(z.read('word/document.xml'))
    blocks = []
    for p in root.iter(W + 'p'):
        style = p.find(f'{W}pPr/{W}pStyle')
        sval = style.get(W + 'val', '') if style is not None else ''
        text = ''.join(t.text or '' for t in p.iter(W + 't')).strip()
        if not text:
            continue
        level = 0
        m = re.search(r'(?:Heading|見出し)\s*([0-9])', sval)
        if m:
            level = int(m.group(1))
        elif sval.lower() == 'title':
            level = 1
        blocks.append((level, text))
    return blocks


def read_text_lines(lines):
    blocks, buf = [], []
    def flush():
        if buf:
            blocks.append((0, ' '.join(s.strip() for s in buf).strip()))
            buf.clear()
    for line in lines:
        m = re.match(r'^(#{1,6})\s+(.*)', line)
        if m:
            flush()
            blocks.append((len(m.group(1)), m.group(2).strip()))
        elif not line.strip():
            flush()
        else:
            buf.append(line)
    flush()
    return blocks


def read_text(path):
    return read_text_lines(Path(path).read_text(encoding='utf-8', errors='replace').splitlines())


A_NS = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
P_NS = '{http://schemas.openxmlformats.org/presentationml/2006/main}'


def _slide_index(name):
    m = re.search(r'(\d+)\.xml$', name)
    return int(m.group(1)) if m else 0


def read_pptx(path):
    blocks = []
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        slides = sorted(
            (n for n in names if re.fullmatch(r'ppt/slides/slide\d+\.xml', n)),
            key=_slide_index,
        )
        for slide in slides:
            idx = _slide_index(slide)
            root = ElementTree.fromstring(z.read(slide))
            title_found = False
            slide_blocks = []
            for sp in root.iter(f'{P_NS}sp'):
                ph = sp.find(f'.//{P_NS}ph')
                ph_type = ph.get('type', '') if ph is not None else ''
                is_title = ph_type in ('title', 'ctrTitle')
                for p in sp.iter(f'{A_NS}p'):
                    text = ''.join(t.text or '' for t in p.iter(f'{A_NS}t')).strip()
                    if not text:
                        continue
                    if is_title and not title_found:
                        slide_blocks.append((1, text))
                        title_found = True
                    else:
                        slide_blocks.append((0, text))
            if not title_found:
                if slide_blocks:
                    slide_blocks[0] = (1, slide_blocks[0][1])
                else:
                    slide_blocks.append((1, f'Slide {idx}'))
            blocks.extend(slide_blocks)
            notes_path = f'ppt/notesSlides/notesSlide{idx}.xml'
            if notes_path in names:
                nroot = ElementTree.fromstring(z.read(notes_path))
                for p in nroot.iter(f'{A_NS}p'):
                    text = ''.join(t.text or '' for t in p.iter(f'{A_NS}t')).strip()
                    if text:
                        blocks.append((0, f'[Note] {text}'))
    return blocks


def _strip_tex_comment(line):
    out = []
    i = 0
    while i < len(line):
        if line[i] == '%' and (i == 0 or line[i - 1] != '\\'):
            break
        out.append(line[i])
        i += 1
    return ''.join(out)


def read_tex(path):
    raw = Path(path).read_text(encoding='utf-8', errors='replace')
    levels = {'chapter': 1, 'section': 2, 'subsection': 3, 'subsubsection': 4}
    sec_re = re.compile(r'^\s*\\(chapter|section|subsection|subsubsection)\*?\{([^}]*)\}')
    cap_re = re.compile(r'\\caption(?:\[[^\]]*\])?\{([^}]*)\}')
    blocks, buf = [], []

    def flush():
        if buf:
            blocks.append((0, ' '.join(s.strip() for s in buf).strip()))
            buf.clear()

    for line in raw.splitlines():
        clean = _strip_tex_comment(line)
        sm = sec_re.match(clean)
        if sm:
            flush()
            blocks.append((levels[sm.group(1)], sm.group(2).strip()))
            continue
        cm = cap_re.search(clean)
        if cm:
            flush()
            blocks.append((0, cm.group(1).strip()))
            continue
        if not clean.strip():
            flush()
        else:
            buf.append(clean)
    flush()
    return blocks


def audit_notebook(path):
    nb = json.loads(Path(path).read_text(encoding='utf-8'))
    cells = nb.get('cells', [])
    if not isinstance(cells, list):
        raise ValueError('notebook cells must be a list')
    code_cells = 0
    unexecuted = []
    out_of_order = []
    error_outputs = []
    nonfinite_outputs = []
    last_exec = None
    nonfinite_re = re.compile(r'(?<![A-Za-z_])(?:NaN|nan|Inf|-Inf|inf|-inf)(?![A-Za-z_])')
    for idx, cell in enumerate(cells, 1):
        if cell.get('cell_type') != 'code':
            continue
        code_cells += 1
        ec = cell.get('execution_count')
        if ec is None:
            unexecuted.append(idx)
        else:
            if last_exec is not None and ec <= last_exec:
                out_of_order.append(idx)
            last_exec = ec
        for out in cell.get('outputs', []) or []:
            otype = out.get('output_type')
            if otype == 'error':
                error_outputs.append(idx)
                continue
            chunks = []
            if isinstance(out.get('text'), list):
                chunks.extend(out['text'])
            elif isinstance(out.get('text'), str):
                chunks.append(out['text'])
            data = out.get('data')
            if isinstance(data, dict):
                plain = data.get('text/plain')
                if isinstance(plain, list):
                    chunks.extend(plain)
                elif isinstance(plain, str):
                    chunks.append(plain)
            combined = ''.join(chunks)
            if nonfinite_re.search(combined):
                nonfinite_outputs.append(idx)
    return {
        'code_cells': code_cells,
        'unexecuted_code_cells': unexecuted,
        'out_of_order_cells': out_of_order,
        'error_outputs': sorted(set(error_outputs)),
        'nonfinite_outputs': sorted(set(nonfinite_outputs)),
    }


def read_ipynb(path):
    nb = json.loads(Path(path).read_text(encoding='utf-8'))
    cells = nb.get('cells', [])
    if not isinstance(cells, list):
        raise ValueError('notebook cells must be a list')
    blocks = []
    for cell in cells:
        if cell.get('cell_type') != 'markdown':
            continue
        src = cell.get('source', [])
        text = ''.join(src) if isinstance(src, list) else str(src)
        blocks.extend(read_text_lines(text.splitlines()))
    return blocks


def _split_pdf_page_blocks(text):
    """Split extracted PDF page text into blocks while isolating caption lines."""
    blocks, buf = [], []

    def flush():
        if buf:
            cleaned = ' '.join(' '.join(s.split()) for s in buf).strip()
            if cleaned:
                blocks.append((0, cleaned))
            buf.clear()

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            flush()
        elif CAPTION.match(stripped):
            flush()
            blocks.append((0, ' '.join(stripped.split())))
        else:
            buf.append(stripped)
    flush()
    return blocks


def read_pdf(path):
    # Prefer PyMuPDF (fitz) for cleaner math/font extraction and quieter stderr.
    try:
        import fitz
        doc = fitz.open(str(path))
        blocks = []
        for idx, page in enumerate(doc, 1):
            blocks.append((1, f'Page {idx}'))
            blocks.extend(_split_pdf_page_blocks(page.get_text('text') or ''))
        return blocks
    except ImportError:
        pass
    try:
        import logging
        from pypdf import PdfReader
        for logger_name in ('pypdf', 'pypdf._reader'):
            logging.getLogger(logger_name).setLevel(logging.ERROR)
        reader = PdfReader(str(path))
        blocks = []
        for idx, page in enumerate(reader.pages, 1):
            blocks.append((1, f'Page {idx}'))
            blocks.extend(_split_pdf_page_blocks(page.extract_text() or ''))
        return blocks
    except ImportError as exc:
        raise ValueError('PDF support requires optional package pypdf or pymupdf') from exc


SUPPORTED_SUFFIXES = ('.md', '.txt', '.docx', '.pptx', '.tex', '.ipynb', '.pdf')


def read_blocks(path):
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == '.docx':
        return read_docx(path)
    if suffix == '.pptx':
        return read_pptx(path)
    if suffix == '.tex':
        return read_tex(path)
    if suffix == '.ipynb':
        return read_ipynb(path)
    if suffix == '.pdf':
        return read_pdf(path)
    if suffix in ('.md', '.txt'):
        return read_text(path)
    raise ValueError('supported documents: ' + ', '.join(SUPPORTED_SUFFIXES))


def sentences(text):
    return [s.strip() for s in SENT_SPLIT.split(text) if s and s.strip()]


def too_long(s):
    ascii_words = len(re.findall(r'[A-Za-z]+', s))
    cjk = len(re.findall(r'[぀-ヿ一-鿿]', s))
    return ascii_words > 40 or cjk > 80


def clip(s, n=160):
    return s if len(s) <= n else s[:n] + '…'


def build(blocks):
    out = {'outline': [], 'topic_sentences': [], 'captions': [], 'claims': [], 'long_sentences': []}
    section = ''
    for i, (level, text) in enumerate(blocks, 1):
        if level:
            section = text
            out['outline'].append({'level': level, 'heading': text, 'block': i})
            continue
        if CAPTION.match(text):
            out['captions'].append({'section': section, 'block': i, 'text': clip(text)})
            continue
        sents = sentences(text)
        if not sents:
            continue
        out['topic_sentences'].append({'section': section, 'block': i, 'text': clip(sents[0]),
                                       'flags': [f for f, hit in (('claim', CLAIM.search(sents[0])), ('long', too_long(sents[0]))) if hit]})
        for s in sents[1:]:
            if CLAIM.search(s):
                out['claims'].append({'section': section, 'block': i, 'text': clip(s)})
            if too_long(s):
                out['long_sentences'].append({'section': section, 'block': i, 'text': clip(s)})
    out['counts'] = {k: len(v) for k, v in out.items() if isinstance(v, list)}
    return out


def to_markdown(data, source):
    lines = [f'# Thesis skeleton: {source}', '',
             'Counts: ' + ', '.join(f'{k} {v}' for k, v in data['counts'].items()), '', '## Outline']
    lines += [f"{'  ' * (o['level'] - 1)}- {o['heading']} (block {o['block']})" for o in data['outline']]
    lines += ['', '## Topic sentences (read these alone: does the argument flow?)']
    last = None
    for d in data['topic_sentences']:
        if d['section'] != last:
            lines.append(f"### {d['section'] or '-'}")
            last = d['section']
        flag = f" [{','.join(d['flags'])}]" if d['flags'] else ''
        lines.append(f"- {d['block']}{flag}: {d['text']}")
    for key, title in (
                       ('captions', 'Figure and table captions'),
                       ('claims', 'Strong claim wording in later sentences (check against evidence)'),
                       ('long_sentences', 'Overlong later sentences (one idea per sentence?)')):
        lines += ['', f'## {title}']
        lines += [f"- {d['block']}: {d['text']}" for d in data[key]] or ['- none']
    return '\n'.join(lines) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('path')
    ap.add_argument('--out')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args(argv)
    path = Path(a.path)
    if not path.exists():
        print(f'not found: {path}', file=sys.stderr)
        return 2
    blocks = read_blocks(path)
    data = build(blocks)
    text = json.dumps(data, ensure_ascii=False, indent=1) if a.json else to_markdown(data, path.name)
    if a.out:
        Path(a.out).write_text(text, encoding='utf-8')
        print(json.dumps({'written': a.out, 'counts': data['counts']}, ensure_ascii=False))
    else:
        print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
