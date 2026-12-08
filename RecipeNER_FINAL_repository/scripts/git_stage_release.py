"""Validate GIT-001 snapshot; explicitly stage it only in a new Git repository."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = 'GIT_001_MANIFEST.json'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(*args, data=None):
    proc = subprocess.run(['git', '-C', str(ROOT), *args], input=data,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    if proc.returncode:
        raise RuntimeError(f'git {args[0]} failed ({proc.returncode}); inspect local Git state')
    return proc.stdout


def load_expected():
    raw = (ROOT / MANIFEST).read_bytes()
    manifest = json.loads(raw)
    expected = manifest['files']
    if MANIFEST in expected or manifest['schema'] != 1:
        raise ValueError('Unexpected manifest format')
    for rel, digest in expected.items():
        p = PurePosixPath(rel)
        if p.is_absolute() or '..' in p.parts or '\\' in rel or ':' in rel or p.as_posix() != rel or p.parts[0] == '.git':
            raise ValueError(f'Invalid manifest path: {rel}')
        file = ROOT / rel
        if not file.is_file() or file.is_symlink() or file.resolve() != file or sha(file.read_bytes()) != digest:
            raise ValueError(f'Missing, redirected or changed file: {rel}')
    frozen = json.loads((ROOT/'results/final_test_v098/freeze_public.json').read_text(encoding='utf-8'))['source_sha256']
    if len(frozen) != 37 or any(expected.get(p) != h for p, h in frozen.items()):
        raise ValueError('Frozen source mismatch')
    return {**expected, MANIFEST: sha(raw)}


def names(raw):
    return {p.decode('utf-8') for p in raw.split(b'\0') if p}


def check_repo():
    if Path(git('rev-parse', '--show-toplevel').decode('utf-8').strip()).resolve() != ROOT:
        raise ValueError('Use a separate Git repository at the candidate root')


def verify_index(expected):
    if names(git('ls-files', '-z')) != set(expected):
        raise ValueError('Index paths do not equal manifest paths; do not commit')
    for path, digest in expected.items():
        if sha(git('cat-file', 'blob', ':' + path)) != digest:
            raise ValueError(f'Index hash mismatch: {path}; do not commit')
    print(f'INDEX OK: {len(expected)} files, exact SHA-256 match')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--stage', action='store_true')
    mode.add_argument('--verify-index', action='store_true')
    args = parser.parse_args()
    expected = load_expected()
    print(f'CHECK OK: {len(expected)} files; frozen source 37/37')
    if not (args.stage or args.verify_index):
        return
    check_repo()
    if args.stage:
        # Never add to a repository with an existing commit or an existing index.
        head = subprocess.run(['git', '-C', str(ROOT), 'rev-parse', '--verify', 'HEAD'],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if head.returncode == 0 or git('ls-files', '-z'):
            raise ValueError('Repository already has history or index entries; staging refused')
        visible = names(git('ls-files', '--others', '--exclude-standard', '-z'))
        if visible != set(expected):
            raise ValueError(f'Visible path set differs: {len(visible-set(expected))} extra, {len(set(expected)-visible)} missing/ignored; review before staging')
        paths = b'\0'.join(p.encode('utf-8') for p in sorted(expected)) + b'\0'
        git('--literal-pathspecs', 'add', '--pathspec-from-file=-', '--pathspec-file-nul', data=paths)
    verify_index(expected)
    print('No commit or push performed.')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, RuntimeError) as e:
        raise SystemExit(f'GIT-001 ERROR: {e}')
