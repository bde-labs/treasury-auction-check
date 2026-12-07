import datetime
import re
from decimal import Decimal, localcontext, ROUND_HALF_UP
from typing import Dict, Optional
from .fields import FIELDS, NUMBER_FIELDS, DATE_FIELDS, KEY_FIELDS
from .model import Report
from .reader import read_csv, read_json, StopError

NULL = 'null'
NUMBER_RE = r'-?[0-9]{1,20}(?:\.[0-9]{1,20})?'
DATE_RE = r'([0-9]{4})-([0-9]{2})-([0-9]{2})'
CUSIP_RE = r'[0-9A-Z]{1,12}'
RULES = ('layout', 'total-accepted', 'total-tendered', 'dealer-split', 'bid-to-cover',
         'accepted-over-tendered', 'max-comp-award', 'legacy-yield-order')


def date_value(text: str) -> Optional[datetime.date]:
    match = re.fullmatch(DATE_RE, text)
    if match:
        try:
            return datetime.date(*(int(part) for part in match.groups()))
        except ValueError:
            pass
    return None


def number_value(text: str, csv_form: bool) -> Optional[Decimal]:
    if csv_form and text.startswith("'-"):
        text = text[1:]
    return Decimal(text) if re.fullmatch(NUMBER_RE, text) else None


def check_bytes(file: str, data: bytes) -> Report:
    report = Report(file)
    csv_form = file.endswith('.csv')
    try:
        rows = read_csv(data) if csv_form else read_json(data)
    except StopError as exc:
        report.add('-', '-', 'layout', 'error', str(exc))
        report.stopped = True
        return report
    report.rows = len(rows)
    skipped = {rule: 0 for rule in RULES}
    seen = {}
    no_detail = 0
    with localcontext() as ctx:
        ctx.prec = 60
        ctx.rounding = ROUND_HALF_UP
        for index, row in enumerate(rows, 1):
            cusip = row['cusip'] if re.fullmatch(CUSIP_RE, row['cusip']) else '?'
            auction_date = row['auction_date'] if date_value(row['auction_date']) else '?'
            def add(check_id, severity, message):
                report.add(cusip, auction_date, check_id, severity, message)
            errors = []
            numbers = {}  # type: Dict[str, Decimal]
            dates = {}
            for name in KEY_FIELDS:
                if row[name] == NULL:
                    errors.append(name + ' is null')
            for name in FIELDS:
                value = row[name]
                if value == NULL:
                    continue
                if name in NUMBER_FIELDS:
                    parsed = number_value(value, csv_form)
                    if parsed is None:
                        errors.append(name + ' is not a decimal number')
                    else:
                        numbers[name] = parsed
                elif name in DATE_FIELDS:
                    parsed_date = date_value(value)
                    if parsed_date is None:
                        errors.append(name + ' is not a YYYY-MM-DD date')
                    else:
                        dates[name] = parsed_date
            if not errors:
                for first, second in (('announcemt_date', 'auction_date'), ('auction_date', 'issue_date'), ('issue_date', 'maturity_date')):
                    if dates[first] > dates[second]:
                        errors.append(first + ' is after ' + second)
            if row['cusip'] != NULL and row['issue_date'] != NULL:
                key = (row['cusip'], row['issue_date'])
                if key in seen:
                    errors.append('cusip and issue_date repeat data row %d' % seen[key])
                else:
                    seen[key] = index
            if errors:
                for message in errors:
                    add('layout', 'error', message)
                skipped['layout'] += 1
                continue
            def needed(rule, names):
                if all(name in numbers for name in names):
                    return True
                skipped[rule] += 1
                return False
            def difference(value, expected):
                diff = value - expected
                return '%s %s' % (abs(diff), 'above' if diff > 0 else 'below')
            if row['comp_accepted'] != NULL:
                for rule, total, parts in (
                    ('total-accepted', 'total_accepted', ('comp_accepted', 'noncomp_accepted', 'fima_noncomp_accepted', 'soma_accepted')),
                    ('total-tendered', 'total_tendered', ('comp_tendered', 'noncomp_accepted', 'fima_noncomp_tendered', 'soma_tendered'))):
                    if needed(rule, (total,) + parts):
                        value = sum((numbers[name] for name in parts), Decimal(0))
                        if numbers[total] != value:
                            add(rule, 'error', '%s is %s %s (%s)' % (total, difference(numbers[total], value), ' + '.join(parts), value))
                classes = ('primary_dealer', 'direct_bidder', 'indirect_bidder')
                names = tuple(c + '_' + side for side in ('accepted', 'tendered') for c in classes + ('comp',))
                if needed('dealer-split', names):
                    parts = []
                    for side in ('accepted', 'tendered'):
                        value = sum((numbers[c + '_' + side] for c in classes), Decimal(0))
                        target = numbers['comp_' + side]
                        if value != target:
                            parts.append('primary_dealer + direct_bidder + indirect_bidder %s is %s comp_%s' % (side, difference(value, target), side))
                    if parts:
                        add('dealer-split', 'error', '; '.join(parts))
                names = ('total_tendered', 'soma_tendered', 'total_accepted', 'soma_accepted', 'bid_to_cover_ratio')
                if needed('bid-to-cover', names):
                    awards = numbers['total_accepted'] - numbers['soma_accepted']
                    if awards == 0:
                        add('btc-zero-awards', 'warning', 'total_accepted - soma_accepted is 0; bid-to-cover not computed')
                    else:
                        computed = ((numbers['total_tendered'] - numbers['soma_tendered']) / awards).quantize(Decimal('0.01'))
                        stored = numbers['bid_to_cover_ratio']
                        if computed != stored:
                            message = 'bid_to_cover_ratio %s but (total_tendered - soma_tendered) / (total_accepted - soma_accepted) rounds to %s' % (stored, computed)
                            if numbers['total_accepted'] != 0 and (numbers['total_tendered'] / numbers['total_accepted']).quantize(Decimal('0.01')) == stored:
                                message += ' (the stored value is the ratio with SOMA included)'
                            add('bid-to-cover', 'error', message)
            elif 'bid_to_cover_ratio' in numbers:
                no_detail += 1
            if needed('accepted-over-tendered', ('total_accepted', 'total_tendered')) and numbers['total_accepted'] > numbers['total_tendered']:
                add('accepted-over-tendered', 'warning', 'total_accepted %s is above total_tendered %s' % (numbers['total_accepted'], numbers['total_tendered']))
            for cls in ('primary_dealer', 'direct_bidder', 'indirect_bidder', 'comp'):
                a, t = cls + '_accepted', cls + '_tendered'
                if a in numbers and t in numbers and numbers[a] > numbers[t]:
                    add('accepted-over-tendered', 'warning', '%s %s is above %s %s' % (a, numbers[a], t, numbers[t]))
            if needed('max-comp-award', ('max_comp_award', 'offering_amt')):
                expected = numbers['offering_amt'] * Decimal('0.35')
                if numbers['max_comp_award'] != expected:
                    add('max-comp-award', 'warning', 'max_comp_award %s is not 35%% of offering_amt %s (%s); the data dictionary gives 35%% as the current rule and earlier values are not known' % (numbers['max_comp_award'], numbers['offering_amt'], expected))
            if needed('legacy-yield-order', ('low_yield', 'high_yield')) and numbers['low_yield'] > numbers['high_yield']:
                add('legacy-yield-order', 'info', 'low_yield %s is above high_yield %s; reported, not judged' % (numbers['low_yield'], numbers['high_yield']))
    report.add('-', '-', 'layout', 'info', '%d rows, %d null cells, %d detail rows (comp_accepted not null)' % (len(rows), sum(v == NULL for row in rows for v in row.values()), sum(row['comp_accepted'] != NULL for row in rows)))
    report.add('-', '-', 'btc-no-detail', 'info', '%d rows have a bid_to_cover_ratio but no components; not checked' % no_detail)
    report.add('-', '-', 'skipped', 'info', 'rows not checked by a rule because a needed field is null or the row has a layout error: ' + ' '.join('%s=%d' % (rule, skipped[rule]) for rule in RULES))
    return report
