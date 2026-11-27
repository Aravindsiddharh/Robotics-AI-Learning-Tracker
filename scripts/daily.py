import argparse
import datetime as dt
import json
import subprocess
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]

def build(config, day):
    if day < dt.date.fromisoformat(config['start_date']):
        return None
    tracks = config['tracks']
    status = {t['id']: t['status'] for t in tracks}
    tasks = []
    if day.weekday() == 6:
        tasks.append(('Rest / optional revision and catch-up', None))
    else:
        for t in tracks:
            if t['status'] != 'active':
                continue
            if t.get('prerequisite') and status.get(t['prerequisite']) != 'completed':
                continue
            if t.get('start') and day < dt.date.fromisoformat(t['start']):
                continue
            if t.get('end') and day > dt.date.fromisoformat(t['end']):
                continue
            if day.weekday() not in t.get('weekdays', list(range(7))):
                continue
            tasks.append((t['name'] + (f" ({t['time']})" if t.get('time') else ''), t['minutes']))
        if day.weekday() == 5:
            tasks.append(('Weekly review: progress, blockers and next targets', None))
    title = f'Daily Learning — {day.isoformat()}'
    body = '\n'.join(['## Targets', '', *[f'- [ ] {name}' + (f' — {mins} min' if mins is not None else '') for name, mins in tasks], '', f"Planned study: {sum(m or 0 for _,m in tasks)} minutes (flexible except fixed project block).", '', '## Daily report', '- Actual study minutes:', '- Concepts learned:', '- Practical results / commit links:', '- Blockers:', '- Next targets:', '', 'Check off completed tasks and fill in the report before closing.'])
    return title, body

def gh(*args):
    return subprocess.check_output(['gh', *args], text=True)

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--date', help='Preview ISO date')
    p.add_argument('--publish', action='store_true')
    p.add_argument('--repo', help='owner/repository')
    a = p.parse_args()
    if a.publish and (a.date or not a.repo):
        p.error('--publish requires --repo and cannot be used with --date')
    config = json.loads((ROOT/'config/learning.json').read_text())
    day = dt.date.fromisoformat(a.date) if a.date else dt.datetime.now(ZoneInfo(config['timezone'])).date()
    result = build(config, day)
    if not result:
        print('Learning plan has not started.'); return
    title, body = result
    if not a.publish:
        print(title, body, sep='\n\n'); return
    issues = json.loads(gh('api','--paginate','--slurp',f'repos/{a.repo}/issues?state=all&per_page=100'))
    if any(i['title'] == title and 'pull_request' not in i for page in issues for i in page):
        print('Daily issue already exists.'); return
    print(gh('issue','create','--repo',a.repo,'--title',title,'--body',body))

if __name__ == '__main__':
    main()
