#!/usr/bin/env python3
"""Stage the static dashboard, retaining repository-relative data paths."""
import argparse
import shutil
import subprocess
from pathlib import Path

DATA_NAMES = {'repositories.json', 'analytics.json', 'commits.json', 'progress.json', 'tracks.json', 'learning_tracks.json', 'learning-tracks.json', 'config.json', 'learning.json'}

REQUIRED_DATA = {
    Path('data/analytics.json'),
    Path('data/progress.json'),
    Path('data/commits.json'),
    Path('config/learning.json'),
    Path('config/repositories.json'),
}

STATIC_DIRS = {'assets', 'css', 'js'}
REDIRECT = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta http-equiv="refresh" content="0; url=web/"><title>Learning Tracker</title></head><body><a href="web/">Open learning dashboard</a></body></html>\n'''


def build(root: Path, output: Path):
    root, output = root.resolve(), output.resolve()
    if output.exists():
        raise ValueError('Output must not exist; choose a fresh staging directory')
    if not (root / 'web/index.html').is_file():
        raise ValueError('Missing web/index.html')
    paths = subprocess.check_output(['git', '-C', str(root), 'ls-files', '-z']).decode().split('\0')
    selected = []
    for name in filter(None, paths):
        p = Path(name)
        static = p == Path('web/index.html') or (len(p.parts) >= 3 and p.parts[0] == 'web' and p.parts[1] in STATIC_DIRS)
        data = p.name in DATA_NAMES and not any(x.startswith('.') or x in {'tests', 'node_modules', 'fixtures'} for x in p.parts)
        if static or data:
            src = root / p
            if not src.is_file() or any((root.joinpath(*p.parts[:i])).is_symlink() for i in range(1,len(p.parts)+1)):
                raise ValueError(f'Missing or unsafe file: {p}')
            selected.append(p)
    if Path('web/index.html') not in selected:
        raise ValueError('Dashboard entry must be tracked by Git')
    missing = REQUIRED_DATA.difference(selected)
    if missing:
        raise ValueError(
            'Missing required dashboard data: '
            + ', '.join(sorted(map(str, missing)))
        )

    output.mkdir(parents=True)
    for p in selected:
        dest = output / p
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / p, dest)
    (output / 'index.html').write_text(REDIRECT, encoding='utf-8')
    (output / '.nojekyll').touch()
    return selected


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    for path in build(Path(__file__).resolve().parents[1], args.output):
        print(path)
