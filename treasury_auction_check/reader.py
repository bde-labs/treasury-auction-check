import csv
import io
import json
from typing import Dict, List
from .fields import FIELDS


class StopError(Exception):
    pass


class JsonNumber:
    def __init__(self, text: str) -> None:
        self.text = text


def decode(data: bytes) -> str:
    if b'\x00' in data:
        raise StopError('the file contains a NUL byte')
    try:
        return data.decode('utf-8-sig')
    except UnicodeDecodeError:
        raise StopError('the file is not UTF-8 text')


def pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise StopError('the JSON repeats a field name in an object')
        result[key] = value
    return result


def read_json(data: bytes) -> List[Dict[str, str]]:
    text = decode(data)
    try:
        doc = json.loads(text, object_pairs_hook=pairs, parse_int=JsonNumber,
                         parse_float=JsonNumber, parse_constant=JsonNumber)
    except (ValueError, RecursionError):
        raise StopError('the file is not valid JSON')
    if isinstance(doc, dict) and isinstance(doc.get('data'), list):
        doc = doc['data']
    if not isinstance(doc, list):
        raise StopError('the JSON is neither {"data": [...]} nor a list of rows')
    rows = []
    for n, row in enumerate(doc, 1):
        if not isinstance(row, dict):
            raise StopError('data row %d is not a JSON object' % n)
        if set(row) != set(FIELDS):
            missing = ', '.join(name for name in FIELDS if name not in row) or 'none'
            unknown = len(set(row) - set(FIELDS))
            raise StopError('data row %d does not have exactly the 114 auctions_query fields (missing: %s; unknown: %d)' % (n, missing, unknown))
        for name in FIELDS:
            if not isinstance(row[name], str):
                raise StopError('data row %d field %s is not a JSON string' % (n, name))
        rows.append({name: row[name] for name in FIELDS})
    return rows


def read_csv(data: bytes) -> List[Dict[str, str]]:
    text = decode(data)
    try:
        records = list(csv.reader(io.StringIO(text, newline='')))
    except csv.Error:
        raise StopError('the CSV file cannot be parsed')
    if not records:
        raise StopError('the CSV file has no header row')
    header = records[0]
    if header != list(FIELDS):
        i = 0
        while i < min(len(header), len(FIELDS)) and header[i] == FIELDS[i]:
            i += 1
        expected = FIELDS[i] if i < len(FIELDS) else 'the end of the header'
        raise StopError('the CSV header is not the 114 auctions_query fields in order (first difference at column %d: expected %s)' % (i + 1, expected))
    rows = []
    for n, record in enumerate(records[1:], 1):
        if len(record) != len(FIELDS):
            raise StopError('CSV data row %d has %d cells, not 114' % (n, len(record)))
        rows.append(dict(zip(FIELDS, record)))
    return rows
