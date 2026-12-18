#!/usr/bin/env python3
"""Home screen bench for the working file's "mission" entry - run from the repository root:
python3 -B tests/test_shell_mission_entry.py

The home screen keeps a .miz as the working file only if its zip archive has an entry named exactly `mission`
at the root (build_mission_tools.py, function `wfHasMissionEntry`). This bench takes that function out of the built
file (dist/dcs_mission_tools.html, rebuilt first if it is missing), runs it under Node on archives made here with
`zipfile`, and checks the answer on eight cases:
  (a) `mission` alone: true;
  (b) `mission`, `options` and `l10n/DEFAULT/dictionary`: true;
  (c) `options` and `l10n/DEFAULT/dictionary`, no `mission`: false;
  (d) `x/mission` alone (not at the root): false;
  (e) `missions` alone (another name): false;
  (f) the archive of (b) with a 200-byte archive comment: true;
  (g) the archive of (b) cut short by its last 30 bytes: false;
  (h) the four bytes 50 4B 03 04 alone: false.
Needs nothing but Python 3 and Node (no network). Output: one line "[OK] <case>" per case; at the first wrong case,
a line "[FAIL] ..." that names it, and exit code 1."""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, 'dist', 'dcs_mission_tools.html')
FUNCTION_START = 'function wfHasMissionEntry('


def build_zip(entries, comment=b''):
    """A zip archive (bytes) with the given {name: bytes} entries and an optional archive comment."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, data in entries.items():
            z.writestr(name, data)
        z.comment = comment
    return buf.getvalue()


def extract_function(html):
    """The source text of wfHasMissionEntry, from `function` to its closing brace (braces counted)."""
    start = html.find(FUNCTION_START)
    if start < 0:
        raise RuntimeError('wfHasMissionEntry not found in dist/dcs_mission_tools.html')
    depth = 0
    seen = False
    for i in range(start, len(html)):
        c = html[i]
        if c == '{':
            depth += 1
            seen = True
        elif c == '}':
            depth -= 1
            if seen and depth == 0:
                return html[start:i + 1]
    raise RuntimeError('wfHasMissionEntry is not closed')


def cases():
    full = {'mission': b'mission = {}\n', 'options': b'options = {}\n', 'l10n/DEFAULT/dictionary': b'dictionary = {}\n'}
    archive_b = build_zip(full)
    return [
        ('(a) mission alone', build_zip({'mission': b'mission = {}\n'}), True),
        ('(b) mission, options, l10n/DEFAULT/dictionary', archive_b, True),
        ('(c) no mission entry', build_zip({'options': b'options = {}\n', 'l10n/DEFAULT/dictionary': b'dictionary = {}\n'}), False),
        ('(d) x/mission alone', build_zip({'x/mission': b'mission = {}\n'}), False),
        ('(e) missions alone', build_zip({'missions': b'mission = {}\n'}), False),
        ('(f) archive of (b) with a 200-byte comment', build_zip(full, comment=b'c' * 200), True),
        ('(g) archive of (b) without its last 30 bytes', archive_b[:-30], False),
        ('(h) the four bytes 50 4B 03 04 alone', bytes([0x50, 0x4B, 0x03, 0x04]), False),
    ]


NODE_RUNNER = r'''
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const wfHasMissionEntry = new Function(src + '; return wfHasMissionEntry;')();
const inputs = JSON.parse(fs.readFileSync(0, 'utf8'));
const out = inputs.map(function (hex) {
  try { return wfHasMissionEntry(new Uint8Array(Buffer.from(hex, 'hex'))); }
  catch (e) { return 'EXCEPTION ' + e.message; }
});
process.stdout.write(JSON.stringify(out));
'''


def main():
    if shutil.which('node') is None:
        print('[FAIL] Node is not installed')
        return 1
    if not os.path.exists(DIST):
        subprocess.run([sys.executable, '-B', os.path.join(ROOT, 'build_mission_tools.py')], cwd=ROOT, check=True,
                       stdout=subprocess.DEVNULL)
    with open(DIST, encoding='utf-8') as f:
        source = extract_function(f.read())
    tmp = tempfile.mkdtemp(prefix='mt-wf-')
    try:
        src_path = os.path.join(tmp, 'wf.js')
        run_path = os.path.join(tmp, 'run.js')
        with open(src_path, 'w', encoding='utf-8') as f:
            f.write(source)
        with open(run_path, 'w', encoding='utf-8') as f:
            f.write(NODE_RUNNER)
        items = cases()
        p = subprocess.run(['node', run_path, src_path], input=json.dumps([c[1].hex() for c in items]).encode('utf-8'),
                           capture_output=True)
        if p.returncode != 0:
            print('[FAIL] Node failed: ' + p.stderr.decode('utf-8', 'replace').strip())
            return 1
        answers = json.loads(p.stdout.decode('utf-8'))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for (label, _data, expected), got in zip(items, answers):
        if got is not expected:
            print('[FAIL] %s: got %r instead of %r' % (label, got, expected))
            return 1
        print('[OK] %s -> %s' % (label, 'true' if got else 'false'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
