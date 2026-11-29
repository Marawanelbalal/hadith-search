"""Turn an uploaded JSON or JSONL file into numbered raw records, per kind.

Each record is ``(location, dict)``; the location ("line 12", "Q03/bm25") is used in error reports.
Besides flat rows, a few whole-file shapes the offline scripts produce are recognised:

- pooling files ``{"queries": {qid: {"query", "hadith_ids", "runs": {system: [{"id", "score"}]}}}}``
- rankings ``{qid: {system: {hadith_id: rank}}}``
- query maps ``{qid: "text"}`` or ``{qid: {...}}`` and rubric maps ``{qid: {"0", "1", "2"}}``
- batched judgments, one ``{"query_id", "judgments": [...]}`` record per line
"""
import json
from typing import Any

Record = tuple[str, Any]


class ParseError(ValueError):
    pass


def load(data: bytes) -> Any:
    """Parse a whole JSON document, or JSONL (one object per line) into a list of (line, object)."""
    try:
        text = data.decode('utf-8-sig')
    except UnicodeDecodeError as error:
        raise ParseError('file is not UTF-8 text') from error
    stripped = text.strip()
    if not stripped:
        raise ParseError('file is empty')
    if stripped[0] in '[{':
        try:
            document = json.loads(stripped)
        except json.JSONDecodeError:
            pass  # not one document; try JSON Lines
        else:
            # A one-line JSON Lines file parses as a single object; a row always names its query.
            if isinstance(document, dict) and 'query_id' in document:
                return _Lines([('line 1', document)])
            return document
    rows = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append((f'line {number}', json.loads(line)))
        except json.JSONDecodeError as error:
            raise ParseError(f'line {number}: invalid JSON ({error.msg})') from error
    return _Lines(rows)


class _Lines(list):
    """Marker type: records already carry their line numbers."""


def _rows(document: Any) -> list[Record]:
    if isinstance(document, _Lines):
        return list(document)
    if isinstance(document, list):
        return [(f'item {i + 1}', row) for i, row in enumerate(document)]
    raise ParseError('expected a list of rows or JSON Lines for this kind')


def _pooling_queries(document: Any) -> dict | None:
    if isinstance(document, dict) and isinstance(document.get('queries'), dict):
        return document['queries']
    return None


def queries(document: Any) -> list[Record]:
    pooled = _pooling_queries(document)
    if pooled is not None:
        return [(qid, {'query_id': qid, 'query': entry.get('query')}) for qid, entry in pooled.items()]
    if isinstance(document, dict) and not isinstance(document, _Lines):
        return [(qid, {'query_id': qid, **(value if isinstance(value, dict) else {'query': value})})
                for qid, value in document.items()]
    return _rows(document)


def rubrics(document: Any) -> list[Record]:
    if isinstance(document, dict) and not isinstance(document, _Lines):
        return [(qid, {'query_id': qid, 'rubric': value.get('rubric', value) if isinstance(value, dict) else value})
                for qid, value in document.items()]
    return _rows(document)


def pool(document: Any) -> list[Record]:
    pooled = _pooling_queries(document)
    if pooled is None:
        return _rows(document)
    records = []
    for qid, entry in pooled.items():
        sources: dict[int, list[str]] = {}
        for system, run in (entry.get('runs') or {}).items():
            for item in run:
                sources.setdefault(int(item['id']), []).append(system)
        for hadith_id in entry.get('hadith_ids', []):
            records.append((f'{qid}/{hadith_id}', {'query_id': qid, 'hadith_id': hadith_id,
                                                    'query': entry.get('query'),
                                                    'sources': sources.get(int(hadith_id))}))
    return records


def judgments(document: Any) -> tuple[list[Record], list[str]]:
    """Expand batched records; batches not marked valid are skipped with a warning."""
    records, warnings = [], []
    for location, row in _rows(document):
        if isinstance(row, dict) and isinstance(row.get('judgments'), list):
            if row.get('status', 'valid') != 'valid':
                warnings.append(f'{location}: batch for {row.get("query_id")} has status '
                                f'{row.get("status")!r}; skipped')
                continue
            for index, judgment in enumerate(row['judgments']):
                records.append((f'{location} #{index + 1}',
                                {'query_id': row.get('query_id'), 'model': row.get('model'), **judgment}))
        else:
            records.append((location, row))
    return records, warnings


def runs(document: Any) -> list[Record]:
    pooled = _pooling_queries(document)
    if pooled is not None:
        return [(f'{qid}/{system}', {'system': system, 'query_id': qid, 'hadith_id': item['id'],
                                     'rank': rank, 'score': item.get('score')})
                for qid, entry in pooled.items()
                for system, run in (entry.get('runs') or {}).items()
                for rank, item in enumerate(run, 1)]
    if isinstance(document, dict) and not isinstance(document, _Lines):
        records = []
        for qid, systems in document.items():
            if not isinstance(systems, dict):
                raise ParseError(f'{qid}: expected {{system: {{hadith_id: rank}}}}')
            for system, ranking in systems.items():
                if not isinstance(ranking, dict):
                    raise ParseError(f'{qid}/{system}: expected {{hadith_id: rank}}')
                records += [(f'{qid}/{system}', {'system': system, 'query_id': qid,
                                                  'hadith_id': hadith_id, 'rank': rank})
                            for hadith_id, rank in ranking.items()]
        return records
    return _rows(document)
