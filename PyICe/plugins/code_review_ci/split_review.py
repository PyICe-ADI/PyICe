"""Split a Claude review (review.txt) into one report per commit author.

Usage: python split_review.py REVIEW_TXT AUTHOR_FILES_TSV OUT_DIR [--junit OUT_XML [--files FILES_TXT]]

AUTHOR_FILES_TSV has one ``email<TAB>path`` line per file an author added. For every author who has
at least one finding in a file they added, writes ``OUT_DIR/<n>.txt`` containing only those sections,
plus ``OUT_DIR/index.tsv`` with ``email<TAB>filename`` lines. Authors with no findings get no entry.

Sections in the review start with ``### <path>``. The ``### Clean`` section and the final
``VERDICT:`` line are not included in per-author reports.

With ``--junit OUT_XML`` a JUnit XML report is also written: one test case per reviewed file (a failure
carrying that file's findings, or a pass). The reviewed files are those listed in FILES_TXT (one per
line), plus any file that has a section or is named under ``### Clean``.
"""
import os
import re
import sys
import xml.etree.ElementTree as ET


def _norm(path):
    path = path.strip().replace('\\', '/').strip('`')
    while path.startswith('./'):   # a real prefix strip: lstrip('./') would also eat the dots of '.hidden/' or '../'
        path = path[2:]
    return path


def paths_match(a, b):
    """True if two paths refer to the same file, allowing one to be a suffix (relative vs absolute)."""
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return False
    return a == b or a.endswith('/' + b) or b.endswith('/' + a)


def parse_sections(text):
    """Return a list of (header_path, body_text) for each ``### path`` section, minus VERDICT lines."""
    sections = []
    header, body = None, []
    for line in text.splitlines():
        if line.startswith('### '):
            if header is not None:
                sections.append((header, '\n'.join(body).rstrip()))
            header, body = line[4:].strip(), []
        elif line.startswith('VERDICT:'):
            continue
        elif header is not None:
            body.append(line)
    if header is not None:
        sections.append((header, '\n'.join(body).rstrip()))
    return [(h, b) for h, b in sections if h.lower() != 'clean']


def read_author_files(path):
    """Return {email: [paths]} from a tab-separated file."""
    authors = {}
    if not os.path.exists(path):
        return authors
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.rstrip('\n')
            if not line.strip() or '\t' not in line:
                continue
            email, file_path = line.split('\t', 1)
            authors.setdefault(email.strip(), []).append(file_path.strip())
    return authors


def split(review_text, authors):
    """Return {email: report_text} for authors with at least one finding in their own files."""
    sections = parse_sections(review_text)
    reports = {}
    for email, files in authors.items():
        mine = [(h, b) for h, b in sections if any(paths_match(h, f) for f in files)]
        if mine:
            reports[email] = '\n\n'.join(f'### {h}\n{b}' for h, b in mine)
    return reports


def parse_clean(text):
    """Return the file paths named in the ``### Clean`` section (comma-separated, possibly several lines)."""
    paths, in_clean = [], False
    for line in text.splitlines():
        if line.startswith('### '):
            in_clean = line[4:].strip().lower() == 'clean'
        elif in_clean and not line.startswith('VERDICT:'):
            paths.extend(p.strip().strip('`') for p in line.split(',') if p.strip())
    return paths


# Control characters that are not allowed in XML 1.0 documents.
_XML_ILLEGAL = re.compile('[\x00-\x08\x0b\x0c\x0e-\x1f]')


def build_junit(review_text, reviewed_files):
    """Return JUnit XML (str) with one test case per reviewed file.

    Files with a finding section fail; every other file in ``reviewed_files`` or the Clean list passes.
    """
    sections = parse_sections(review_text)
    names = []
    for p in list(reviewed_files) + parse_clean(review_text) + [h for h, _ in sections]:
        p = p.strip()
        if p and not any(paths_match(p, n) for n in names):
            names.append(p)
    suite = ET.Element('testsuite', name='claude-functional-review')
    failures = 0
    for path in names:
        classname, _, name = _norm(path).rpartition('/')
        case = ET.SubElement(suite, 'testcase', classname=classname or '.', name=name)
        matching = [b for h, b in sections if paths_match(h, path)]
        if matching:
            failures += 1
            body = '\n\n'.join(matching)
            count = len(re.findall(r'^- line ', body, flags=re.M)) or 1
            failure = ET.SubElement(case, 'failure', message=f'{count} possible functional error(s)')
            failure.text = _XML_ILLEGAL.sub('', body)
    suite.set('tests', str(len(names)))
    suite.set('failures', str(failures))
    return ET.tostring(suite, encoding='unicode')


def main(argv):
    args = list(argv[1:])
    junit_path, files_path = None, None
    for flag in ('--junit', '--files'):
        if flag in args:
            i = args.index(flag)
            if i + 1 >= len(args):
                print(__doc__)
                return 2
            value = args[i + 1]
            del args[i:i + 2]
            if flag == '--junit':
                junit_path = value
            else:
                files_path = value
    if len(args) != 3:
        print(__doc__)
        return 2
    review_path, tsv_path, out_dir = args
    with open(review_path, encoding='utf-8') as f:
        review = f.read()
    if junit_path:
        reviewed = []
        if files_path and os.path.exists(files_path):
            with open(files_path, encoding='utf-8') as f:
                reviewed = [line.strip() for line in f if line.strip()]
        with open(junit_path, 'w', encoding='utf-8') as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n' + build_junit(review, reviewed) + '\n')
        print(f'Wrote JUnit report to {junit_path}')
    reports = split(review, read_author_files(tsv_path))
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, 'index.tsv'), 'w', encoding='utf-8') as index:
        for n, (email, report) in enumerate(sorted(reports.items())):
            name = f'{n}.txt'
            with open(os.path.join(out_dir, name), 'w', encoding='utf-8') as f:
                f.write(report + '\n')
            index.write(f'{email}\t{name}\n')
    print(f'Wrote {len(reports)} per-author report(s) to {out_dir}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
