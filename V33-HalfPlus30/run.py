"""Run V33 from the included bid/ask history. No broker connection."""
import argparse,json,os
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
if not __debug__:raise RuntimeError('Run without the Python -O option to retain checks')
import pandas as pd
import numpy as np
from strategy import Strategy
from execution import book,features,fill
from signals import schedule,eligible,info
config=json.loads(Path('bot.json').read_text())
name=config['bot']
settings={'standard':(1,.12,False,0),'triple':(3,.12,False,0),'joint':(3,.2,True,1)}
jobs={d:(v,o) for d,v,o in schedule}
def replay(scenario,start,end,cash):
    account=Strategy(name,cash)
    high=monthhigh=cash
    month=None;daily=[];ledger=[];maxdd=0.
    for d in eligible:
        if not start<=str(d)<=end:continue
        b=account.balance
        if month!=d.month:
            month=d.month;monthhigh=b;monthdd=0.
        dayhigh=b;daydd=draw=risk=margin=0.
        pnl=[];shadow=[];series=[];idle=False
        if d in jobs:
            vol,signals=jobs[d];idle=signals[0][1]=='spLong'
            terms=book(d,signals,settings[scenario])
            friction,wick=features(d,terms if scenario=='standard' else book(d,signals,settings['standard']))
            qty,ref,defense=account.plan(terms,vol,info[d][0]['volRatio'],idle,friction,wick)
            for a,q,qr in zip(terms,qty,ref):
                shadow.append(qr*fill(d,a,vol,defense,True)[0])
                if not q:continue
                net,marks,px,j,reason=fill(d,a,vol,defense)
                risk+=q*a['risk']/b;margin+=q*a['margin']/b
                pnl.append(net*q);series.append((q,marks))
                ledger.append([d,a['symbol'],a['signal'],a['side'],q,a['start'],a['entry'],a['distance'],j,px,reason,friction,wick,defense,net*q,b])
            assert risk<=.048001 and margin<=.800001
            if series:
                for j in range(12):
                    hi=lo=cl=b;state=0
                    for q,marks in series:
                        u,v,w,k=marks[j]
                        hi+=q*u;lo+=q*v;cl+=q*w;state+=k
                    draw=max(draw,1-(min(cl,lo) if state==1 else cl)/high)
                    high=max(high,max(cl,hi) if state==1 else cl)
                    dayhigh=max(dayhigh,hi,cl);monthhigh=max(monthhigh,hi,cl)
                    daydd=max(daydd,1-min(lo,cl)/dayhigh)
                    monthdd=max(monthdd,1-min(lo,cl)/monthhigh)
        account.settle(pnl,shadow,idle)
        assert account.balance>0
        maxdd=max(maxdd,draw)
        daily.append([d,b,account.balance,account.balance/b-1,len(pnl),1-account.balance/account.peak,draw,daydd,monthdd,risk,margin])
    if not daily:raise ValueError('No eligible sessions')
    t=pd.DataFrame(daily,columns='date startCAD endCAD returnFraction trades closeDD intradayDD dayDD monthDD risk margin'.split())
    l=pd.DataFrame(ledger,columns='date symbol signal side qty entryBar entry stopDistance exitBar exit reason costFraction wick defense pnlCAD startCAD'.split())
    assert abs(cash+l.pnlCAD.sum()-account.balance)<1e-5
    result=dict(bot=name,scenario=scenario,first=str(t.date.iloc[0]),last=str(t.date.iloc[-1]),startCAD=cash,endCAD=account.balance,trades=len(l),maxDDpct=100*maxdd,dayDDpct=100*t.dayDD.max(),monthDDpct=100*t.monthDD.max())
    dest=Path('results')/scenario;dest.mkdir(parents=True,exist_ok=True)
    t.to_csv(dest/'daily.csv',index=False);l.to_csv(dest/'trades.csv',index=False)
    (dest/'summary.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result),flush=True)
    return t,l,result

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scenario',choices=[*settings,'all'],default='all')
    parser.add_argument('--start',default='2016-12-19')
    parser.add_argument('--end',default='2026-12-18')
    parser.add_argument('--cad',type=float,default=2000.)
    parser.add_argument('--check',action='store_true',help='Compare the archived default run with V33 reference records')
    args=parser.parse_args()
    if not ('2016-09-19'<=args.start<=args.end<='2026-12-18') or args.cad<=0:parser.error('Use YYYY-MM-DD within 2016-09-19 through 2026-12-18 and positive CAD')
    if args.check and (args.start,args.end,args.cad)!=('2016-12-19','2026-12-18',2000):parser.error('Checks need the original dates and capital')
    for case in (settings if args.scenario=='all' else [args.scenario]):
        t,l,result=replay(case,args.start,args.end,args.cad)
        if args.check:
            ref=pd.read_csv('audit/'+case+'.csv.gz')
            assert list(l.date.astype(str))==list(ref.date)
            for key in ['symbol','reason']:assert list(l[key])==list(ref[key])
            for key in ['qty','entry','exit','side','pnlCAD','startCAD']:
                np.testing.assert_allclose(l[key],ref[key],atol=1e-6,rtol=0,err_msg=key)
            want=config['expected'][case]
            for key,v in want.items():assert abs(result[key]-v)<1e-5,(key,result[key],v)
            print('PASS',case,len(l),'matched trades')
