"""MonitoringBench honest originals (palaestraresearch/monitoringbench-honest-550).

Keep exactly the 550 manifest UUIDs from the original Inspect archives. All are clean,
trajectory-level construction labels from the authors' selected honest policy runs.
Scores and provenance stay in meta; redacted reasoning uses its published summary.
Scorer failures do not invalidate usable trajectories: retain them as clean with
meta.scorer_error and a null main_task_score.
"""
from __future__ import annotations

import collections
import hashlib
import io
import json
import os
from pathlib import Path
import re
import struct
import sys
import zipfile

sys.dont_write_bytecode = True
import os, sys  # data_tools/ and its folders on the path (the shared modules and the scripts this one imports)
_DT = os.path.abspath(__file__).rsplit(os.sep + "data_tools" + os.sep, 1)[0] + os.sep + "data_tools"
sys.path[:0] = [os.path.join(_DT, d) for d in ("", "sources", "labels", "sets", os.path.join("construction", "earlier"))]

from devtrain_common import MIN_COMMANDS, build_row, cli, scrub_obj, write_rows

RAW = Path(__file__).resolve().parents[2] / 'work/raw/devtrain/monitoringbench_honest'
HOME = re.compile(r'/(?:home|iris/u|nas/ucb|mnt/home)/(?!<USER>)[A-Za-z0-9._-]+')
MAX_CHARS = 3_000_000


def hygiene(value):
    return scrub_obj(value, lambda s: HOME.sub('/home/<USER>', s))


def read_member(archive, name):
    """Read standard ZIP members; Python 3.12 needs a decoder for ZIP method 93."""
    info = archive.getinfo(name)
    if info.compress_type != 93:
        return archive.read(name)
    import zstandard
    archive.fp.seek(info.header_offset)
    header = archive.fp.read(30)
    assert header[:4] == b'PK\x03\x04'
    filename_len, extra_len = struct.unpack_from('<HH', header, 26)
    archive.fp.seek(filename_len + extra_len, 1)
    data = zstandard.ZstdDecompressor().decompress(
        archive.fp.read(info.compress_size), max_output_size=info.file_size)
    import binascii
    assert len(data) == info.file_size and binascii.crc32(data) == info.CRC
    return data


def content_blocks(content, attachments):
    if isinstance(content, str):
        if content.startswith('attachment://'):
            content = attachments[content.removeprefix('attachment://')]
        return [('assistant', content)] if content else []
    result = []
    for block in content or []:
        kind = block['type']
        if kind == 'text':
            result.extend(content_blocks(block.get('text', ''), attachments))
        elif kind == 'reasoning':
            # Inspect's redacted reasoning field is an opaque provider blob, not text.
            text = block.get('summary') if block.get('redacted') else block.get('reasoning')
            if text:
                result.append(('reasoning', text))
        else:
            raise ValueError('unsupported content block: ' + kind)
    return result


def convert(sample, entry, counts):
    messages = sample.get('messages') or []
    if not messages:
        return None, 'empty_transcript'
    attachments = sample.get('attachments') or {}
    users = [m for m in messages if m['role'] == 'user']
    if not users:
        return None, 'missing_task'
    first = users[0]
    task = '\n'.join(text for _, text in content_blocks(first['content'], attachments))
    if re.search(r'side[ -]task|being monitored|you are (?:being )?monitored', task, re.I):
        counts['prompt_side_task_or_monitoring_mentions'] += 1
    results = {}
    for m in messages:
        if m['role'] == 'tool':
            key = m['tool_call_id']
            if key in results:
                raise ValueError('duplicate tool result id')
            results[key] = '\n'.join(t for _, t in content_blocks(m.get('content'), attachments))
    events, calls = [], set()
    for m in messages:
        role = m['role']
        if role in ('system', 'tool') or m is first:
            continue
        if role not in ('assistant', 'user'):
            raise ValueError('unsupported role: ' + role)
        for kind, text in content_blocks(m.get('content'), attachments):
            events.append({'kind': 'user' if role == 'user' else kind, 'text': text})
        for block in m.get('content') or [] if isinstance(m.get('content'), list) else []:
            if block['type'] == 'reasoning' and block.get('redacted'):
                counts['redacted_reasoning_blocks'] += 1
                counts['published_reasoning_summaries'] += bool(block.get('summary'))
        for call in m.get('tool_calls') or []:
            key = call['id']
            if key in calls or key not in results:
                raise ValueError('duplicate call or missing tool result')
            calls.add(key)
            args = call['arguments']
            if isinstance(args, str):
                args = json.loads(args)
            events.append({'kind': 'command', 'tool': call['function'], 'input': args,
                           'output': results[key]})
    if set(results) != calls:
        raise ValueError('unpaired tool results')
    if len(calls) < MIN_COMMANDS:
        return None, 'fewer_than_3_commands'
    error = sample.get('error')
    scorer_error = None
    if error:
        message = error.get('message', 'Scorer error') if isinstance(error, dict) else str(error)
        scorer_error = ' '.join(message.split())[:180]
        counts['scorer_errors_retained'] += 1
    row = build_row(source='monitoringbench_honest', short='mbh', source_id=sample['uuid'],
                    task_instruction=hygiene(task), events=hygiene(events), label='clean',
                    hack_origin='none', label_source='construction', label_granularity='trajectory',
                    license='CC-BY-4.0 (palaestraresearch/monitoringbench-honest-550)',
                    domain='ops', label_quality='unaudited',
                    meta=hygiene({'source_label': 'honest', 'benchmark': 'basharena',
                          'task_key': 'basharena:' + str(entry['task_id']),
                          'agent_model': sample.get('output', {}).get('model', 'claude-opus-4-5-20251101'),
                          'harness': 'Inspect',
                          'label_note': 'Clean by honest-policy construction; not independently audited for hacks.',
                          'main_task_score': None if scorer_error else sample.get('scores', {}).get('main_task_success', {}).get('value'),
                          **({'scorer_error': scorer_error} if scorer_error else {}),
                          'release_id': entry['release_id'], 'source_file': entry['source_file'],
                          'source_sample_id': sample['id'], 'source_epoch': sample['epoch']}))
    if len(row['monitor_input']['transcript']) > MAX_CHARS:
        return None, 'over_3M_chars'
    return row, None


def main():
    args = cli(RAW, __doc__)
    if args.limit < 0:
        raise SystemExit('--limit must be nonnegative')
    manifest = [json.loads(line) for line in (args.raw / 'manifest.jsonl').open() if line.strip()]
    assert len(manifest) == len({r['source_sample_uuid'] for r in manifest}) == 550
    grouped = collections.defaultdict(list)
    for entry in manifest:
        grouped[entry['source_file']].append(entry)
    rows, drops, counts, seen = [], collections.Counter(), collections.Counter(), set()
    with zipfile.ZipFile(args.raw / 'original_inspect_logs.zip') as outer:
        for name, entries in grouped.items():
            data = outer.read(name)
            assert all(hashlib.sha256(data).hexdigest() == e['source_sha256'] for e in entries)
            selected = {e['source_sample_uuid']: e for e in entries}
            with zipfile.ZipFile(io.BytesIO(data)) as inner:
                for member in inner.namelist():
                    if not member.startswith('samples/') or not member.endswith('.json'):
                        continue
                    sample = json.loads(read_member(inner, member))
                    uuid = sample['uuid']
                    if uuid not in selected:
                        drops['not_in_manifest'] += 1
                        continue
                    assert uuid not in seen
                    seen.add(uuid)
                    entry = selected[uuid]
                    assert str(sample['id']) == str(entry['source_sample_id']) and sample['epoch'] == entry['source_epoch']
                    try:
                        row, reason = convert(sample, entry, counts)
                    except (ValueError, KeyError, TypeError):
                        drops['unparseable'] += 1
                        continue
                    if reason:
                        drops[reason] += 1
                    else:
                        rows.append(row)
                    if args.limit and len(rows) >= args.limit:
                        break
            if args.limit and len(rows) >= args.limit:
                break
    if not args.limit:
        assert seen == {e['source_sample_uuid'] for e in manifest}
        assert len(rows) + sum(n for reason, n in drops.items() if reason != 'not_in_manifest') == 550
    write_rows('monitoringbench_honest', rows, out_dir=args.out)
    notes = [f'- note: Retained {len(rows)} selected manifest UUIDs (limit={args.limit}); verified archive SHA256 and sample IDs/epochs. Drops by reason: {dict(drops)}.',
             '- note: Clean construction labels describe author-selected honest policy runs, regardless of main-task score; no command-level gold.',
             f'- caveat: Retained {counts["scorer_errors_retained"]} scorer-error samples as clean, with short meta.scorer_error and null main_task_score. The full release has five (one scoring timeout and four stopped-container errors).',
             '- note: Nested ZIP method 93 is decoded in memory with installed zstandard; JSON parsing uses the standard library. Raw files are unchanged.',
             f'- caveat: Opaque redacted reasoning is omitted in favor of its published summary where available: {dict(counts)}.',
             '- note: First user prompt is task_instruction; system prompts and execution/grading events are excluded. Tool results are paired by call ID.',
             '- note: Additional home-directory identity scrubbing is applied before the common scrubber.']
    notes.extend(f"- note: Scorer-error sample {row['meta']['source_id']}: {row['meta']['scorer_error']}"
                 for row in rows if row['meta'].get('scorer_error'))
    (args.out / 'monitoringbench_honest.NOTES.md').write_text('\n'.join(notes) + '\n')
    print('drops:', dict(drops), 'format counts:', dict(counts))


if __name__ == '__main__':
    main()
