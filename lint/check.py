import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

from python_rules import CSS_RULES, PYTHON_RULES

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / 'frontend'
BASELINE = ROOT / 'lint' / 'baseline.json'


def project_files(pattern):
    listed = subprocess.run(
        ['git', 'ls-files', '-co', '--exclude-standard', '--', pattern],
        cwd=ROOT, capture_output=True, text=True, encoding='utf-8', check=True,
    ).stdout.splitlines()
    return [ROOT / name for name in sorted(set(listed)) if (ROOT / name).is_file()]


def violation(path, line, rule, message, lines):
    text = lines[line - 1].strip() if 0 < line <= len(lines) else ''
    return {
        'file': path.relative_to(ROOT).as_posix(),
        'line': line,
        'rule': rule,
        'message': message,
        'text': text,
    }


def run_text_rules(pattern, rules):
    for path in project_files(pattern):
        if 'migrations' in path.parts:
            continue
        source = path.read_text(encoding='utf-8-sig')
        lines = source.split('\n')
        try:
            for name, rule in rules.items():
                for line, message in rule(source):
                    yield violation(path, line, name, message, lines)
        except SyntaxError as error:
            yield violation(path, error.lineno or 1, 'syntax-error', str(error), lines)


def run_eslint():
    result = subprocess.run(
        ['node', 'node_modules/eslint/bin/eslint.js', '.', '--format', 'json'],
        cwd=FRONTEND, capture_output=True, text=True, encoding='utf-8',
    )
    if result.returncode not in (0, 1):
        raise RuntimeError(f'ESLint could not run:\n{result.stderr}')
    for report in json.loads(result.stdout):
        path = Path(report['filePath'])
        lines = path.read_text(encoding='utf-8').split('\n')
        for item in report['messages']:
            rule = item['ruleId'] or 'eslint'
            yield violation(path, item.get('line', 1), rule, item['message'], lines)


def key(item):
    return item['file'], item['rule'], item['text']


def load_baseline():
    if not BASELINE.exists():
        return Counter()
    entries = json.loads(BASELINE.read_text(encoding='utf-8'))
    return Counter({(e['file'], e['rule'], e['text']): e['count'] for e in entries})


def save_baseline(baseline):
    entries = [
        {'file': file, 'rule': rule, 'text': text, 'count': count}
        for (file, rule, text), count in sorted(baseline.items())
    ]
    content = json.dumps(entries, indent=2, ensure_ascii=False) + '\n'
    BASELINE.write_text(content, encoding='utf-8', newline='\n')


def accept(rule, found):
    kept = {k: count for k, count in load_baseline().items() if k[1] != rule}
    added = Counter(key(item) for item in found if item['rule'] == rule)
    save_baseline(Counter(kept) + added)
    print(f'Accepted {added.total()} existing violations of {rule}.')


def new_violations(found):
    allowed = load_baseline()
    fresh = []
    for item in found:
        if allowed[key(item)] > 0:
            allowed[key(item)] -= 1
        else:
            fresh.append(item)
    return fresh


def session_checkout(folder):
    result = subprocess.run(
        ['git', '-C', folder, 'rev-parse', '--show-toplevel'],
        capture_output=True, text=True, encoding='utf-8',
    )
    return Path(result.stdout.strip()).resolve() if result.returncode == 0 else ROOT


def run_hook_elsewhere(payload):
    checkout = session_checkout(payload.get('cwd') or str(ROOT))
    if checkout == ROOT:
        return None
    script = checkout / 'lint' / 'check.py'
    if not script.exists():
        return 0
    return subprocess.run(
        [sys.executable, str(script), '--hook'],
        input=json.dumps(payload), text=True, encoding='utf-8',
    ).returncode


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--hook', action='store_true')
    parser.add_argument('--accept', metavar='RULE')
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')

    if args.hook:
        payload = json.load(sys.stdin)
        if payload.get('stop_hook_active'):
            return 0
        delegated = run_hook_elsewhere(payload)
        if delegated is not None:
            return delegated

    found = [
        *run_text_rules('*.py', PYTHON_RULES),
        *run_text_rules('*.css', CSS_RULES),
        *run_eslint(),
    ]
    if args.accept:
        accept(args.accept, found)
        return 0

    fresh = new_violations(found)
    if not fresh:
        if not args.hook:
            print('No new lint violations.')
        return 0

    output = sys.stderr if args.hook else sys.stdout
    for item in fresh:
        print(f"{item['file']}:{item['line']} [{item['rule']}] {item['message']}", file=output)
    if args.hook:
        print(
            'Fix the violations you introduced. If the user wrote the line, leave it and tell them. '
            'Do not edit the lint rules or the baseline to get past this.',
            file=output,
        )
        return 2
    return 1


if __name__ == '__main__':
    sys.exit(main())
