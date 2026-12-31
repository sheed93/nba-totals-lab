import sys,json,re,collections; sys.path.insert(0,'engine')
import quant_pipeline as q
M=q.fetch_polymarket_markets()
def say(t): print('::notice::'+json.dumps(t,ensure_ascii=False)[:3500])
X=[m for m in M if '-sas-cha-2026-12-31' in str(m.get('slug'))]
say(X[0].get('description'))
rx=r"\b(1st|2nd|3rd|4th|quarter|half|player|points by|team total)\b"
c=collections.Counter()
for m in M:
    for k in('question','slug','description'):
        for w in re.findall(rx,str(m.get(k) or '').lower()): c[k+':'+w]+=1
say(dict(c))
say({k:X[0].get(k) for k in('id','active','closed','sportsMarketType','gameStartTime','createdAt','updatedAt')})
say(sorted({re.sub(r'-total-.*','',str(m.get('slug'))) for m in M}))
say(sorted({str(m.get('sportsMarketType')) for m in M}))
