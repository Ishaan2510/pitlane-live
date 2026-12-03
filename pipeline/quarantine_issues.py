"""
Keep GitHub issues in step with pipeline/quarantine.json (run by the ingest workflow,
after the data commit is pushed; needs `gh` with GH_TOKEN, GH_REPO and RUN_URL set).

- every quarantined session has one open issue "Data quarantined: <session>";
- a comment when this run changed its reason;
- closed with a comment when this run published it.
"""
import json
import os
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
TITLE = 'Data quarantined: {}'


def gh(*args):
    return subprocess.run(['gh', *args], check=True, capture_output=True, text=True).stdout


def open_issue(session):
    """Number of the open issue for this session, or None."""
    title = TITLE.format(session)
    found = json.loads(gh('issue', 'list', '--state', 'open', '--search', f'"{title}" in:title',
                          '--json', 'number,title'))
    return next((i['number'] for i in found if i['title'] == title), None)


def body(session, entry, run_url):
    return (f'{session} was built but failed validation, so it was not published.\n\n'
            f'**Reason:** {entry["reason"]}\n'
            f'**First seen:** {entry["first_seen"]} (attempt {entry["attempts"]})\n'
            f'**Run:** {run_url}\n\n'
            'Every scheduled run tries it again, up to 10 attempts. After that it is held until '
            'its entry is removed from `pipeline/quarantine.json` or the workflow is run with '
            '`force` (and its year and round). This issue closes when the session publishes.')


def main():
    run_url = os.environ.get('RUN_URL', '')
    quarantine = json.loads((HERE / 'quarantine.json').read_text(encoding='utf-8'))
    events_path = HERE / 'quarantine-events.json'
    events = json.loads(events_path.read_text(encoding='utf-8')) if events_path.exists() else []
    for e in events:
        if e['event'] == 'changed' and (n := open_issue(e['session'])):
            gh('issue', 'comment', str(n), '--body',
               f'The reason changed in {run_url}\n\nNow: {e["reason"]}\nWas: {e["previous"]}')
    for session, entry in quarantine.items():
        if not open_issue(session):
            gh('issue', 'create', '--title', TITLE.format(session), '--body', body(session, entry, run_url))
            print(f'opened issue for {session}')
    for e in events:
        if e['event'] == 'released' and (n := open_issue(e['session'])):
            gh('issue', 'close', str(n), '--comment', f'Published in {run_url}.')
            print(f'closed issue for {e["session"]}')


if __name__ == '__main__':
    main()
