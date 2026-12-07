import json
import sys
from typing import Tuple, Union
from .checks import check_bytes
from .model import Report

USAGE = 'usage: python3 -B -m treasury_auction_check [--json] FILE.json|FILE.csv'
FOOTER = 'not checked: price, yield and discount-rate math, CUSIP check digits, coupon rules, TIPS and floating-rate fields, components of rows without comp_accepted, what any auction means for markets'


def show(text: str) -> str:
    return text.encode('utf-8', 'backslashreplace').decode('utf-8')


def parse_args(argv) -> Union[str, Tuple[bool, str]]:
    as_json = False
    files = []
    for arg in argv:
        if arg == '--json':
            if as_json:
                return '--json given twice'
            as_json = True
        elif arg.startswith('-'):
            return 'unexpected option "%s"' % show(arg)
        else:
            files.append(arg)
    if len(files) != 1:
        return 'exactly one FILE is required'
    return as_json, files[0]


class InputError(Exception):
    pass


def read_file(path) -> bytes:
    try:
        with open(path, 'rb') as source:
            return source.read()
    except OSError:
        raise InputError('cannot read the file')


def main(argv, stdout, stderr, reader=read_file) -> int:
    args = parse_args(argv)
    if isinstance(args, str):
        stderr.write('error: %s\n%s\n' % (args, USAGE))
        return 2
    as_json, path = args
    input_error = None
    try:
        if not path.endswith(('.json', '.csv')):
            raise InputError('the file name does not end in .json or .csv')
        report = check_bytes(path, reader(path))
    except InputError as exc:
        input_error = str(exc)
        report = Report(path)
        stderr.write('%s: input error: %s\n' % (show(path), input_error))
    if as_json:
        doc = {'file': path, 'input_error': input_error, 'stopped': report.stopped, 'rows': report.rows,
               'findings': [{'cusip': f.cusip, 'auction_date': f.auction_date, 'check': f.check_id,
                             'severity': f.severity, 'message': f.message} for f in report.findings],
               'errors': report.count('error'), 'warnings': report.count('warning'), 'infos': report.count('info'),
               'counts': report.counts(), 'not_checked': FOOTER}
        json.dump(doc, stdout, indent=2, sort_keys=True)
        stdout.write('\n')
    elif input_error is None:
        for f in report.findings:
            stdout.write('%s %s %s %s %s: %s\n' % (show(path), f.cusip, f.auction_date, f.check_id, f.severity, f.message))
        stdout.write('result rows=%d errors=%d warnings=%d infos=%d\n' % (report.rows, report.count('error'), report.count('warning'), report.count('info')))
        stdout.write('counts ' + ' '.join('%s=%d' % item for item in report.counts().items()) + '\n')
        stdout.write(FOOTER + '\n')
    return 2 if input_error is not None or report.stopped else 1 if report.count('error') else 0


def main_cli() -> int:
    """Console-script entry point: run main() on the process arguments and streams."""
    return main(sys.argv[1:], sys.stdout, sys.stderr)
