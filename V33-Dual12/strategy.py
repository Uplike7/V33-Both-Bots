"""Frozen V33 portfolio rules. Input rows contain only entry-time information."""
from math import floor
from dataclasses import dataclass

@dataclass
class Strategy:
    name: str
    balance: float = 2000.
    def __post_init__(self):
        if self.name not in ('HalfPlus30','Dual12') or self.balance<=0:
            raise ValueError('Invalid account settings')
        self.peak = self.reference = self.balance
        self.history = [self.balance]
        self.last = self.core = self.ref_last = self.ref_core = 0.

    def plan(self, orders, vol, speed, idle, friction, wick):
        # Unit risk and margin are in account currency.
        dd = 1-self.balance/self.peak
        half = self.name == 'HalfPlus30'
        defense = dd>=.10 if half else dd>=.08 and vol>=.25
        raw = sum(a['base']*a['risk'] for a in orders)
        limit = min(.048/raw, .80/sum(a['base']*a['margin'] for a in orders))
        size = ref_scale = 1.
        if idle:
            size = 1.5 if defense else 3.
        else:
            if vol<.12 or self.core>=.04 or self.last>=.03 or raw<.01:
                size *= .5
            if vol<.12 or self.ref_core>=.04 or self.ref_last>=.03 or raw<.01:
                ref_scale *= .5
            if defense and 1-self.reference/max(self.history[-20:])>=.10:
                size *= .5
        if half:
            size *= 1-.4*min(1,max(0,(dd-.04)/.12))
        size = min(size,limit)
        weights = [a['base']*(1. if defense else a['adjust']) for a in orders]
        risk = sum(w*a['risk'] for w,a in zip(weights,orders))
        if risk*size<.012:
            size *= .5
        elif vol<=.35 and speed<=1.5 and dd<.04:
            size *= 1.3
        if half:
            limit = min(limit,max(.006,.6*(.20-dd)/(1-dd))/risk)
        size = min(size,limit)
        change = (1.25 if wick>=1/3 else 1.)*(.5 if size*risk<.01 else 1.)
        change *= max(.5,min(1,1-(friction-.04)/.08))
        size = min(limit,size*change)
        qty = [floor(w*size*self.balance*100)/100 for w in weights]
        ref_qty = [floor(a['base']*min(ref_scale,.048/raw,.80/sum(o['base']*o['margin'] for o in orders))*self.reference*100)/100 for a in orders]
        return qty,ref_qty,defense

    def settle(self,pnl,reference_pnl,idle):
        before,ref = self.balance,self.reference
        for value in pnl:
            self.balance += value
        for value in reference_pnl:
            self.reference += value
        self.history.append(self.reference)
        if reference_pnl:
            self.ref_last=self.reference/ref-1
            if not idle:self.ref_core=self.ref_last
        if pnl:
            self.last=self.balance/before-1
            if not idle:self.core=self.last
        self.peak=max(self.peak,self.balance)
