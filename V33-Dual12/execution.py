"""Backtest fills and pre-trade terms. Positions are flat by 15:30 Eastern."""
from signals import bars,rate,names,overnight
import numpy as np
def book(day,signals,settings):
    cost,margin,wide,delay=settings
    idle=signals[0][1]=='spLong'
    i=(3 if idle else 1)+delay
    fx=rate[day][i]
    norm=max(1.,sum(a[-1] for a in signals))
    terms=[]
    for s,k,side,r,w in signals:
        x=bars[s,day]
        slip=(.5 if s=='NAS100' else .1)*cost
        pad=(x[i,4]-x[i,0])*.5 if wide else 0
        entry=x[i,4 if side>0 else 0]+side*pad+side*slip
        q=(min(.01/((r+slip)*1.01),.35/(margin*entry)) if idle else w*min(.1/(r+slip),.8/(margin*entry))/norm)/fx
        terms.append(dict(symbol=s,signal=k,side=side,start=i,entry=entry,slip=slip,r=r,q=q,wide=wide))
    total=sum(a['q']*(a['r']+a['slip'])*fx*1.01 for a in terms)
    tight=max(1,total/.048)
    mul=1. if idle else min(1.5,.048/(total/tight),.80/sum(a['q']*a['entry']*margin*fx for a in terms))
    for a in terms:
        s=a['symbol'];t=a['side'];slip=a['slip'];r=a['r']
        dist=(r+slip)/tight-slip if tight>1 else r
        adjust=1.
        if all((sym,day) in overnight for sym in names):
            y=night[day,s]
            rng=max(.00001,y[:,1].max()-y[:,2].min())
            if t*(y[-1,3]-y[0,0])>0 and t*(y[-1,3]-y[-3,0])/rng<-.2:adjust=.5
        a.update(distance=dist,risk=(dist+slip)*fx*1.01,margin=a['entry']*margin*fx,base=a['q']*mul,adjust=adjust)
    return terms

from signals import load
night={}
for sym in names:
    candles=load(sym).between_time('00:00','09:00')
    mid=(candles.values[:,:4]+candles.values[:,4:])/2
    for d,idx in candles.groupby(candles.index.date).indices.items():
        if len(idx)==19:night[d,sym]=mid[idx]

def features(day,standard):
    def share(o):
        b=bars[o['symbol'],day][o['start']]
        return (b[4]-b[0]+2*o['slip'])/o['distance']
    a=standard[0]
    v=bars[a['symbol'],day][:a['start']]
    mid=(v[:,:4]+v[:,4:])/2
    h,l,c=mid[:,1].max(),mid[:,2].min(),mid[-1,3]
    return max(map(share,standard)),(h-c if a['side']>0 else c-l)/max(h-l,.00001)

def fill(day,o,vol,defense,reference=False):
    s=o['symbol'];x=bars[s,day];idle=o['signal']=='spLong'
    if o['wide']:
        x=x.copy();pad=(x[:,4]-x[:,0])[:,None]*.5
        x[:,:4]-=pad;x[:,4:]+=pad
    t=o['side'];e=o['entry'];R=o['distance'];z=0 if t==1 else 4
    stop=e-t*R;early=False;marks=[]
    for j in range(o['start'],13):
        b=x[j];v=b[z];f=rate[day][j]*t
        if j==12 or t*(v-stop)<=0 or early:
            reason='time' if j==12 else 'gap' if t*(v-stop)<=0 else 'early'
            break
        hi=f*(b[1 if t>0 else 6]-e);lo=b[2 if t>0 else 5]
        if t*(lo-stop)<=0:
            v=stop;reason='stop';break
        c=b[z+3];delta=t*(c-e);beyond=delta/R
        marks.append([hi,f*(lo-e),f*delta*t,1])
        if not idle:
            early=not reference and defense and j<11 and vol>.25 and beyond<-.5
            if not reference and not defense and beyond>=1:stop=t*max(t*stop,t*e+.25*R)
            if beyond>=.25:
                trail=(.5 if t>0 else .75)*o['r']
                if s=='NAS100' and j>=4:trail*=2/3
                if not reference and t>0 and beyond>=.5:trail*=1.3
                stop=t*max(t*stop,t*c-trail)
    px=v-t*o['slip'];g=(px-e)*f;net=g-.01*abs(g)
    marks.append([hi,net,net,2] if reason=='stop' else [net,net,net,0])
    return net,marks+[[net,net,net,0]]*(12-len(marks)),px,j,reason
