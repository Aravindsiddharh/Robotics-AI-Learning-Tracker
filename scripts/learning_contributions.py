"""Record owner-attested learning completions from GitHub issue edit events."""
import datetime as dt
import json
import os
from pathlib import Path
import re
import subprocess

TASK = re.compile(r'^[ \t]*-\s+\[([ xX])\][ \t]+(.+?)[ \t]*<!-- track:([a-z][a-z0-9_-]*) -->[ \t]*$', re.M)
TITLE = re.compile(r'Daily Learning — (\d{4}-\d{2}-\d{2})')


def tasks(body):
    result = {}
    for checked, description, track in TASK.findall((body or '').split('## Daily report', 1)[0]):
        if track in result:
            raise ValueError('Duplicate track identifier')
        result[track] = (checked.lower() == 'x', description.strip())
    return result


def completions(event, owner):
    issue = event.get('issue', {})
    labels = {label['name'] for label in issue.get('labels', [])}
    title = TITLE.fullmatch(issue.get('title', ''))
    if (event.get('action') != 'edited' or event.get('sender', {}).get('login', '').casefold() != owner.casefold()
        or not title or 'daily-learning' not in labels or 'automation-test' in labels
        or 'pull_request' in issue or 'body' not in event.get('changes', {})):
        return []
    date = dt.date.fromisoformat(title[1]).isoformat()
    before = tasks(event['changes']['body'].get('from'))
    after = tasks(issue.get('body'))
    return [{'date': date, 'issue': int(issue['number']), 'track': track, 'description': description}
            for track, (checked, description) in sorted(after.items())
            if checked and track in before and not before[track][0]]


def git(*args, **kwargs):
    return subprocess.run(['git', *args], check=True, **kwargs)


def record(event, owner, name, email, root=Path('.')):
    records = completions(event, owner)
    count = 0
    for entry in records:
        path = root / 'learning-journal' / entry['date'] / (str(entry['issue']) + '-' + entry['track'] + '.json')
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(entry, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        git('add', '--', str(path))
        env = dict(os.environ, GIT_AUTHOR_NAME=name, GIT_AUTHOR_EMAIL=email,
                   GIT_COMMITTER_NAME='github-actions[bot]', GIT_COMMITTER_EMAIL='41898282+github-actions[bot]@users.noreply.github.com')
        git('commit', '-m', f"learning: complete {entry['track']} (issue #{entry['issue']})", env=env)
        count += 1
    return count


def main():
    event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
    owner = os.environ['REPO_OWNER']
    name = os.environ['LEARNING_AUTHOR_NAME']
    email = os.environ['LEARNING_AUTHOR_EMAIL']
    if not name.strip() or not email.endswith('@users.noreply.github.com'):
        raise ValueError('Configure your GitHub-provided noreply author identity')
    if not completions(event, owner):
        return
    # Retry against latest main rather than rebasing competing journal additions.
    for attempt in range(5):
        git('fetch', 'origin', 'main')
        git('reset', '--hard', 'origin/main')
        if not record(event, owner, name, email):
            return
        if subprocess.run(['git', 'push', 'origin', 'HEAD:main']).returncode == 0:
            return
    raise RuntimeError('Could not push learning records after five attempts')


if __name__ == '__main__':
    main()
