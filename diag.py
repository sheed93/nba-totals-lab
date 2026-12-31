import sys,json; sys.path.insert(0,'engine')
import quant_pipeline as q
M=q.fetch_polymarket_markets()
def say(t): print('::notice::'+str(t)[:3500])
X=[m for m in M if '-sas-cha-2026-12-31' in str(m.get('slug'))]
say((len(M),len(X)))
say(json.dumps([{k:m.get(k) for k in('slug','question','volume24hr','volume','outcomes','outcomePrices','bestBid','bestAsk','active','closed','sportsMarketType')} for m in X[:4]]))
say([(m.get('line'),m.get('volume24hr'),m.get('volume'),m.get('outcomePrices'),m.get('bestBid'),m.get('bestAsk'),m.get('spread')) for m in X])
say((q._market_team_match(X[0]['question'],'CHA',X[0]['slug']),q._market_team_match(X[0]['question'],'SAS',X[0]['slug'])) if X else '')
say(X[0].get('description') if X else '')
say(q.market_for(M,'CHA','SAS','2026-12-31T18:00Z'))
