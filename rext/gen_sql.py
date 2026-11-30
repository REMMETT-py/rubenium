import sys; sys.path.insert(0,'/tmp')
from rxload import load
D='/home/claude/rubenium/rext/'
g = load([D+'a_data.py'])
rows=["    ('%s', '%s', '%s', %d, %d, %d, %d)" % (k, it['kind'], it['tier'], it['price'], it['sell'], it['lvl'], it['stack']) for k,it in g['RX_ITEMS'].items()]
s=open(D+'sql_template.sql').read().replace("__ITEMS__", ",\n".join(rows))
open('/home/claude/rubenium/sql_11_13/11_13_extraction.sql','w').write(s)
open('/home/claude/rubenium/supabase/migrations/130_v1113_extraction.sql','w').write(s)
t=open('/tmp/ext_test.sql').read()
body=t[t.index('\nselect set_config'):]
open('/tmp/ext_test.sql','w').write("begin;\n"+s+body)
print("ok", len(s))
