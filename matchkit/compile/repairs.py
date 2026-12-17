"""Which kind of source change repairs which difference in the code? Learned from accepted functions, see tools/probes/repairs.py.

A table is {'line': weight of a blamed line, 'kinds': {kind: log odds}, 'signs': {word of x86.score.signature: {kind: log odds}}}. The kinds
are those of search/auto.py. It orders the edits of a search and nothing else: every edit is still tried, and no score contains it.
"""
from collections import Counter


def expect(table, signs):
    """{kind: log odds} for one difference, and the weight of a blamed line as 'line'."""
    out = Counter({k: w for k, w in table['kinds'].items()})
    for sign in signs:
        out.update(table['signs'].get(sign, {}))
    return {**out, 'line': table['line']}
