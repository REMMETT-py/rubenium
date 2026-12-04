"""Balance numbers from the duel table: how well each card defends for its cost, how many cheap answers each
attacker has, and the outliers to look at."""
import sys, json
sys.path.insert(0, '.')
from rroyale.cards import CARDS
d = json.load(open('/tmp/rr_matrix.json'))
M, base = d['M'], d['base']
att = sorted(base)
rows = []
for a in M:
    vals = [M[a][b] for b in att if b in M[a]]
    eff = (sum(vals) / len(vals))
    rows.append((round(eff, 2), a, CARDS[a]['cost'], CARDS[a]['rar'], CARDS[a]['kind']))
rows.sort()
print('DEFENCE (mean marginal value vs every attacker)')
for r in rows[:8]: print('  low ', r)
for r in rows[-8:]: print('  high', r)
print('ANSWERS (defenders that cost no more and gain > 2):')
ans = []
for b in att:
    n = sum(1 for a in M if b in M[a] and CARDS[a]['cost'] <= CARDS[b]['cost'] and M[a][b] > 2.0)
    ans.append((n, b, CARDS[b]['cost'], round(base[b][1])))
ans.sort()
for r in ans[:10]: print('  ', r)
print('UNDEFENDED tower damage per Rubium (top):')
for v, b in sorted(((base[b][1] / CARDS[b]['cost'], b) for b in att), reverse=True)[:10]: print('  ', round(v), b)
