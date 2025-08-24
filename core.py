
# -*- coding: utf-8 -*-
from __future__ import annotations
from dataclasses import dataclass
from typing import List, Tuple
import pandas as pd, math, random

STEP_UNITS = 10
BOUNDS_MIN_FACTOR = 0.5
BOUNDS_MAX_FACTOR = 1.7

@dataclass
class Inputs:
    start_date: pd.Timestamp
    end_date: pd.Timestamp
    B2_STOT: float
    C2_SPREV: float
    D2_SCUR: float
    E2_START_BAL: float
    B3_ETOT: float
    C3_EPREV: float
    D3_ECUR: float
    E3_END_BAL: float
    topup1_net: float
    topup2_net: float
    p1: float
    stamp: float
    monthly_fee: float
    zero_tail: int

def tiers_from_p1(p1: float) -> Tuple[float, float]:
    p1r = round(p1,2)
    mapping = {2.35:(3.1,3.6), 2.5:(3.25,3.75), 2.6:(3.35,4.0), 3.0:(4.0,5.0), 4.0:(5.0,7.0)}
    return mapping.get(p1r, (p1+0.75, p1+1.25))

def price_no_fee(q: float, p1: float, p2: float, p3: float, stamp: float) -> float:
    t1, t2, t3 = p1+stamp, p2+stamp, p3+stamp
    if q <= 30: v = q*t1
    elif q <= 60: v = 30*t1 + (q-30)*t2
    else: v = 30*t1 + 30*t2 + (q-60)*t3
    return v

def months_between(start_date: pd.Timestamp, end_date: pd.Timestamp) -> List[pd.Timestamp]:
    sMon = pd.Timestamp(start_date.year, start_date.month, 1)
    eMon = pd.Timestamp(end_date.year, end_date.month, 1)
    ePrev = eMon - pd.offsets.MonthBegin(1)
    total = (ePrev.year - sMon.year)*12 + (ePrev.month - sMon.month) + 1
    total = max(1, total)
    months = []
    cur = sMon
    for _ in range(total):
        months.append(cur)
        cur = cur + pd.offsets.MonthBegin(1)
    return months

def to_units(q: float) -> int: return int(round(q*STEP_UNITS))
def from_units(u: int) -> float: return u/STEP_UNITS

@dataclass
class DistributionResult:
    table: pd.DataFrame
    q_target: float
    v_target: float

def distribute(inp: Inputs, seed: int | None = None) -> DistributionResult:
    if seed is None:
        seed = int(pd.Timestamp.now().value % 2147483647)
    random.seed(seed)

    def f(x, d=0.0):
        try:
            return float(x)
        except:
            return d

    p2, p3 = tiers_from_p1(inp.p1)
    F6  = round(f(inp.E2_START_BAL)+f(inp.topup1_net)+f(inp.topup2_net), 3)
    F10 = price_no_fee(f(inp.D2_SCUR), inp.p1, p2, p3, inp.stamp)
    F11 = price_no_fee(f(inp.D3_ECUR), inp.p1, p2, p3, inp.stamp)

    q_target = max(0.0, round(f(inp.B3_ETOT) - f(inp.D3_ECUR) - f(inp.B2_STOT) + f(inp.D2_SCUR), 1))
    v_target = max(0.0, round((F6 + F10) - (f(inp.E3_END_BAL) + F11), 3))

    months = months_between(inp.start_date, inp.end_date)
    m = len(months)

    d2, c3 = f(inp.D2_SCUR), f(inp.C3_EPREV)
    minU=[]; maxU=[]; fixed=[]; qU=[]

    for i in range(m):
        if i==0:
            mn = max(d2, c3*BOUNDS_MIN_FACTOR); mx = max(mn, c3*BOUNDS_MAX_FACTOR)
        elif i==m-1:
            mn = mx = c3
        else:
            mn = c3*BOUNDS_MIN_FACTOR; mx = max(mn, c3*BOUNDS_MAX_FACTOR)
        mn = max(0.0, mn)
        minU.append(to_units(mn)); maxU.append(to_units(mx)); fixed.append(i==m-1); qU.append(0)
        if fixed[i]: qU[i]=to_units(c3)

    zt = max(0, min(int(f(inp.zero_tail,0)), m-1))
    if zt>0:
        for i in range(m-zt-1, m-1):
            minU[i]=maxU[i]=qU[i]=0; fixed[i]=True

    totalU = to_units(q_target)
    sumMin = sum(minU)
    if sumMin>totalU and sumMin>0:
        scale = totalU/sumMin
        for i in range(m):
            if not fixed[i]:
                minU[i] = int(math.floor(minU[i]*scale))
                if minU[i]>maxU[i]: minU[i]=maxU[i]

    qU = minU[:]
    cap = [max(0, maxU[i]-qU[i]) for i in range(m)]
    left = totalU - sum(qU)
    if left>0:
        totcap = sum(cap)
        for i in range(m):
            add = int(math.floor(left * ((cap[i]/totcap) if totcap>0 else 0)))
            qU[i] = min(maxU[i], qU[i]+add)
        remain = totalU - sum(qU); j=0
        while remain>0 and j<100000:
            idx = j % m
            if qU[idx]<maxU[idx] and not fixed[idx]:
                qU[idx]+=1; remain-=1
            j+=1

    def price_tbl_value(u: int) -> int:
        val = price_no_fee(from_units(u), inp.p1, p2, p3, inp.stamp)
        return int(round(val*1000))

    v_no_fee = [price_tbl_value(u) for u in qU]
    feeM = int(round(inp.monthly_fee*1000))
    targetTotalM = int(round(v_target*1000))
    targetNoFeeM = max(0, targetTotalM - feeM*m)

    for _ in range(4000):
        cur = sum(v_no_fee); need = targetNoFeeM - cur
        if need==0: break
        i = random.randrange(m); j = random.randrange(m)
        if i==j: continue
        if qU[i]+1>maxU[i] or qU[j]-1<minU[j]: continue
        before = v_no_fee[i]+v_no_fee[j]
        after  = price_tbl_value(qU[i]+1)+price_tbl_value(qU[j]-1)
        if abs(need-(after-before))<abs(need):
            qU[i]+=1; qU[j]-=1
            v_no_fee[i]=price_tbl_value(qU[i]); v_no_fee[j]=price_tbl_value(qU[j])

    v_dispM = [v_no_fee[i]+feeM for i in range(m)]
    sM = sum(v_dispM); diffM = targetTotalM - sM
    k=m-1
    while diffM!=0 and m>0:
        v_dispM[k] += 1 if diffM>0 else -1
        diffM += -1 if diffM>0 else 1
        k=(k-1)%m

    quantities = [round(from_units(u), 1) for u in qU]
    values     = [round(v/1000.0, 3) for v in v_dispM]

    df = pd.DataFrame({
        "مسلسل": list(range(1, m+1)),
        "الشهر": [pd.Timestamp(x).strftime("%m/%Y") for x in months],
        "الكمية (م³)": quantities,
        "القيمة (ج)": values,
    })
    total_row = pd.DataFrame([{
        "مسلسل": "المجموع",
        "الشهر": "",
        "الكمية (م³)": round(sum(quantities), 1),
        "القيمة (ج)": round(sum(values), 3),
    }])
    df = pd.concat([df, total_row], ignore_index=True)
    return DistributionResult(table=df, q_target=q_target, v_target=v_target)
