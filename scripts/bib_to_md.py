"""Строит `docs/paper/references.md` из `docs/paper/references.bib` (читаемый список со статусом сверки)."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BIB = ROOT / 'docs' / 'paper' / 'references.bib'
OUT = ROOT / 'docs' / 'paper' / 'references.md'

TEX = [(r'\{\\"a\}', 'ä'), (r'\{\\"u\}', 'ü'), (r'\{\\"o\}', 'ö'), (r'\{\\o\}', 'ø'), (r'\{\\~n\}', 'ñ'),
       (r'\{\\c\{c\}\}', 'ç'), (r'\{\\r\{u\}\}', 'ů'), (r'\{\\v\{s\}\}', 'š'), (r'\{\\v\{c\}\}', 'č'),
       (r'\\&', '&'), (r'--', '–'), (r'[{}]', '')]


def clean(s: str) -> str:
    for a, b in TEX:
        s = re.sub(a, b, s)
    return re.sub(r'\s+', ' ', s).strip()


def parse(text: str):
    for m in re.finditer(r'@(\w+)\{(\w+),(.*?)\n\}', text, re.S):
        kind, key, body = m.groups()
        fields = {k.lower(): clean(v1 or v2) for k, v1, v2 in
                  re.findall(r'(\w+)\s*=\s*(?:\{((?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*)\}|(\d+))', body)}
        yield kind, key, fields


def authors(s: str) -> str:
    out = []
    for a in s.split(' and '):
        if ',' in a:
            last, first = [x.strip() for x in a.split(',', 1)]
            out.append(f'{last} {"".join(w[0] + "." for w in first.replace("-", " ").split())}')
        else:
            out.append(a)
    return ', '.join(out)


def main() -> None:
    entries = list(parse(BIB.read_text(encoding='utf-8')))
    lines = ['# Библиография', '',
             'Список порождён из [references.bib](references.bib) скриптом `scripts/bib_to_md.py`. '
             'Статус: **сверено** — метаданные проверены по первоисточнику/DOI при подготовке; '
             '**сверить** — приведено по памяти, перед подачей проверить том, страницы, DOI.', '']
    for kind, key, f in sorted(entries, key=lambda e: e[1].lower()):
        who = authors(f.get('author') or f.get('editor', ''))
        where = f.get('journal') or f.get('booktitle') or f.get('institution') or f.get('school') or f.get('publisher', '')
        vol = f.get('volume', '')
        if f.get('number'):
            vol += f'({f["number"]})'
        pages = f.get('pages', '')
        tail = ', '.join(x for x in [where, vol, pages and 'pp. ' + pages, f.get('year')] if x)
        doi = f.get('doi')
        status = 'сверено' if f.get('note', '').startswith('verified') else 'сверить'
        link = f' [DOI](https://doi.org/{doi})' if doi else ''
        lines.append(f'- **[{key}]** {who.rstrip(".")}. {f["title"]}. {tail}.{link} _({status})_')
    OUT.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(f'{len(entries)} записей -> {OUT}')


if __name__ == '__main__':
    main()
