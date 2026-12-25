"""Load Toronto sessions and build V33 index signals from bid/ask candles."""
import pandas as pd,numpy as np,glob,datetime as dt,math
def load(symbol):
 x=pd.concat([pd.read_csv(p,header=None,index_col=0) for p in sorted(glob.glob('data/'+symbol+'*.gz'))])
 x.index=pd.to_datetime(x.index,utc=True).tz_convert('America/Toronto')
 assert x.index.is_monotonic_increasing and x.index.is_unique
 assert np.isfinite(x.values).all() and (x.values[:,:4]<=x.values[:,4:]).all()
 return x
fx=load('USD_CAD')
exchange=((fx[1]+fx[5])/2).to_dict()
names=['NAS100','SPX500']
bars={};overnight={};rate={}
for name in names:
 df=load(name)
 for date,x in df.groupby(df.index.date):
  y=x.between_time('09:30','16:00')
  if not len(y):continue
  bars[name,date]=y.to_numpy()
  rate[date]=[exchange[t.replace(minute=0)] for t in y.index]
  n=x.between_time('00:00','09:00')
  if len(n)==19:overnight[name,date]=(((n[3]+n[7])/2).min(),((n[2]+n[6])/2).max())
cal=pd.read_csv('data/calendar.csv')
blocked=set(cal.query('skip').day);events=set(pd.read_csv('data/events.csv').query("event=='Minutes'").date)
prior={s:[] for s in names};width={s:[] for s in names};gaps={s:[] for s in names}
prev={s:None for s in names};schedule=[]; info={}; eligible=[]
for day in sorted(d for sym,d in bars if sym==names[0]):
 if day.weekday()>=5 or str(day) in blocked:continue
 opening={s:(bars[s,day][0,:4]+bars[s,day][0,4:])/2 for s in names}
 orders=[];sdev=0; stats={}
 for s in names:
  o,h,l,c=opening[s];side=int(np.sign(c-o));history=prior[s];gap=False
  if prev[s]==day-dt.timedelta(days=3 if day.weekday()==0 else 1):
   move=o/history[-1]-1
   gap=len(gaps[s])>=20 and side*move>0 and abs(move)>np.median(gaps[s][-20:])
   gaps[s].append(abs(move))
  if len(history)>=21:
   change=np.diff(np.log(history[-21:]))
   fast=np.std(change[-5:]);slow=np.std(change)
   strength=(c-o)/max(h-l,1e-10)
   stats[s]=dict(volRatio=fast/max(slow,1e-8),width=(h-l)/o/np.median(width[s][-20:]),body=strength,
                 dir20=int(np.sign(history[-1]-np.mean(history[-20:]))),dir5=int(np.sign(history[-1]-history[-6])),
                 last=change[-1],gap=o/history[-1]-1,eff=abs(change.sum())/max(1e-10,abs(change).sum()),
                 pos=(c-l)/max(h-l,1e-8),momentum=change[-5:].sum())
   if s==names[0]:
    sdev=np.std(np.diff(np.log(history[-21:])))*np.sqrt(252)
    trend=side*(history[-1]-np.mean(history[-20:]))>0
    down=history[-1]<=np.mean(history[-21:]) and opening[names[1]][3]<opening[names[1]][0]
    ok=trend and (side>0 or down)
    label='dual' if gap else 'trend'
   else:
    ok=gap and side>0
    label='SP'
   if ok and side and h>l:
    weight={'dual':1.,'trend':.5,'SP':.25}[label]
    if abs(c-o)<(h-l)/3:weight*=.25
    lo,hi=overnight.get((s,day),(-np.inf,np.inf))
    if lo<=c<=hi:weight*=.25 if (h-l)/o/np.median(width[s][-20:])>1.5 else .5
    orders.append((s,label,side,1.5*(h-l),weight))
  width[s].append((h-l)/o)
  if len(bars[s,day])==14:
   history.append(.5*(bars[s,day][12,3]+bars[s,day][12,7]));prev[s]=day
 if str(day) in events or str(day)<'2016-09-19' or str(day)>'2026-12-18':continue
 info[day]=[stats[s] for s in names];eligible.append(day)
 if not orders:
  x=bars['SPX500',day];o,h,l,c=opening['SPX500']
  if c>o and (x[2,3]+x[2,7])/2>h:orders=[('SPX500','spLong',1,1.5*(h-l),1.)]
 if orders:schedule.append((day,sdev,orders))
