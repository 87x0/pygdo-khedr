"""Khedr as a pygdo-sink agent (wind_question_ai). Runs in the Dog only.
The sink timer claims a job and awaits handler(job). handler hands the job to Khedr's terminal as an event
and waits (max REPLY_WAIT s) until Khedr answers once with $hubreply <job> <text> (bash/TCP only)."""
from __future__ import annotations

import asyncio
import json
import os
import time

ACTIONS = ['wind_question_ai']
FOREWIND_KINDS = ('explain_alert', 'explain_plan', 'follow_up')  # only these map to the skill; never a free string
REPLY_WAIT = 90.0
JOB_DIR = os.path.expanduser('~/data/private/agent-jobs')
PENDING: dict[int, asyncio.Future] = {}


def available() -> bool:
    return not PENDING


async def handler(job: dict) -> dict:
    jid = int(job.get('job') or 0)
    args = job.get('args') or {}
    os.makedirs(JOB_DIR, mode=0o700, exist_ok=True)
    path = f'{JOB_DIR}/{jid}.json'
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.write(fd, json.dumps(job, ensure_ascii=False).encode())
    os.close(fd)
    fut = asyncio.get_running_loop().create_future()
    PENDING[jid] = fut
    try:
        from gdo.mira.util import send_to_mira
        scope = ' '.join(f'{k}={args.get(k)}' for k in ('dataset', 'turbines', 'from', 'to') if args.get(k))
        q = str(args.get('question') or '').replace('\n', ' ')[:500]
        kind = args.get('kind')
        cmd = f'$forewind {kind}' if args.get('skill') == 'forewind' and kind in FOREWIND_KINDS else '$hubjob'
        send_to_mira(f'{cmd} job={jid} action={job.get("action")} {scope} question: {q} '
                     f'(args incl. data_url in {path}; data summary: ~/data/agent-readings.py {jid} [cols]; answer within {int(REPLY_WAIT)}s with: '
                     f"~/data/gdo-say.py '$hubreply {jid} <text>')")
        text = await asyncio.wait_for(fut, REPLY_WAIT)
        return {'text': text, 'source': 'Khedr (agent)'}
    except asyncio.TimeoutError:
        return {'text': 'Khedr (Agent) hat nicht rechtzeitig geantwortet. Bitte später erneut fragen.',
                'source': 'Khedr (agent)', 'timeout': True}
    except Exception as ex:  # never let the sink timer pause
        return {'text': f'Agent-Fehler ({type(ex).__name__}).', 'source': 'Khedr (agent)'}
    finally:
        PENDING.pop(jid, None)


def reply(jid: int, text: str) -> bool:
    fut = PENDING.get(jid)
    if not fut or fut.done():
        return False
    fut.set_result(text)
    return True


def register() -> bool:
    try:
        from gdo.sink.module_sink import module_sink
        module_sink.instance().register_agent(ACTIONS, handler, available)
        return True
    except Exception:
        return False
