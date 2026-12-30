import json
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def git(folder, *args):
    result = subprocess.run(
        ['git', '-C', str(folder), 'rev-parse', '--path-format=absolute', *args],
        capture_output=True, text=True, encoding='utf-8', check=True,
    )
    return Path(result.stdout.strip()).resolve()


def run(command, folder):
    result = subprocess.run(
        command, cwd=folder, capture_output=True, text=True, encoding='utf-8', errors='replace',
    )
    if result.returncode:
        raise RuntimeError((result.stderr or result.stdout).strip()[-1500:])


def install_frontend(root):
    frontend = root / 'frontend'
    if (frontend / 'node_modules' / '.package-lock.json').exists():
        return None
    run([shutil.which('npm') or 'npm', 'ci', '--no-audit', '--no-fund', '--prefer-offline'], frontend)
    return 'frontend packages'


def install_backend(root):
    ready = root / 'venv' / '.setup-complete'
    if ready.exists():
        return None
    run([sys.executable, '-m', 'venv', 'venv'], root)
    python = root / 'venv' / ('Scripts/python.exe' if sys.platform == 'win32' else 'bin/python')
    run([str(python), '-m', 'pip', 'install', '--disable-pip-version-check', '-r', 'requirements.txt'], root)
    ready.touch()
    return 'Python packages'


def main():
    folder = json.load(sys.stdin)['cwd'] if '--hook' in sys.argv else Path.cwd()
    root = git(folder, '--show-toplevel')
    if git(root, '--git-dir') == git(root, '--git-common-dir'):
        return
    if not (root / 'frontend' / 'package-lock.json').exists():
        return

    with ThreadPoolExecutor() as pool:
        jobs = [pool.submit(install, root) for install in (install_frontend, install_backend)]
    for job in jobs:
        if job.exception():
            print(f'Worktree setup failed: {job.exception()}')
        elif job.result():
            print(f'Worktree setup installed {job.result()}.')


if __name__ == '__main__':
    main()
