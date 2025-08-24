
# -*- coding: utf-8 -*-
import streamlit as st, pandas as pd
from datetime import date
from core import Inputs, distribute

st.set_page_config(page_title="حساب استهلاكات السواقط", layout="wide")

st.markdown("<h2 style='text-align:center;'>حساب استهلاكات السواقط</h2>", unsafe_allow_html=True)

# cards side-by-side (unchanged)
c1, c2 = st.columns(2)
with c1:
    card_q = st.empty()
    card_q.markdown("<div style='background:#14532d;color:#fff;padding:12px;border-radius:12px;text-align:center;'>الكمية المستهدفة (م³): —</div>", unsafe_allow_html=True)
with c2:
    card_v = st.empty()
    card_v.markdown("<div style='background:#0f766e;color:#fff;padding:12px;border-radius:12px;text-align:center;'>القيمة المستهدفة (ج): —</div>", unsafe_allow_html=True)

col_out, col_in = st.columns([1.1,1.1])

with col_in:
    st.markdown("### المعطيات")
    r, l = st.columns(2)
    with r:
        st.markdown("#### بداية الفترة")
        sdate = st.date_input("تاريخ قراءة بداية الفترة (YYYY/MM/DD)", value=date.today().replace(day=1))
        b2 = st.text_input("الاستهلاك الكلي (بداية)", value="")
        c2 = st.text_input("استهلاك الشهر السابق (بداية)", value="")
        d2 = st.text_input("الاستهلاك الحالي (بداية)", value="")
        e2 = st.text_input("الرصيد الحالي (بداية)", value="")
        c7 = st.text_input("قيمة الشحنة (الأولى)", value="")
    with l:
        st.markdown("#### نهاية الفترة")
        edate = st.date_input("تاريخ قراءة نهاية الفترة (YYYY/MM/DD)", value=date.today())
        b3 = st.text_input("الاستهلاك الكلي (نهاية)", value="")
        c3 = st.text_input("استهلاك الشهر السابق (نهاية)", value="")
        d3 = st.text_input("الاستهلاك الحالي (نهاية)", value="")
        e3 = st.text_input("الرصيد الحالي (نهاية)", value="")
        c8 = st.text_input("قيمة الشحنة (الثانية)", value="")

    p1 = st.selectbox("سعر الشريحة (الأولى)", [2.35,2.50,2.60,3.00,4.00], index=1)
    s1,s2,s3 = st.columns(3)
    with s1:
        monthly_fee = st.selectbox("الرسوم الشهرية", [6.20,7.10,12.0,13.68,17.5,19.5,0.0,"حر"], index=4)
    with s2:
        stamp = st.text_input("دمغة الاستهلاك", value="0.036", disabled=True)
    with s3:
        zero_tail = st.text_input("عدد الشهور بدون استهلاك", value="0")

    def num(x, d=0.0):
        try:
            s = str(x).strip().replace(",", ".")
            return float(s) if s!="" else d
        except: return d

    if monthly_fee == "حر":
        monthly_fee = num(st.text_input("رسوم شهرية مخصصة", value="0"))
    else:
        monthly_fee = float(monthly_fee)

    go = st.button("احسب", use_container_width=True, type="primary")

with col_out:
    st.markdown("### المخرجات")
    grid_ph = st.empty()

def bytes_xlsx(df):
    from io import BytesIO
    bio = BytesIO()
    with pd.ExcelWriter(bio, engine="openpyxl") as w:
        df.to_excel(w, index=False, sheet_name="النتيجة")
    return bio.getvalue()

def bytes_csv(df):
    return df.to_csv(index=False).encode("utf-8-sig")

if go:
    inp = Inputs(
        start_date=pd.Timestamp(sdate),
        end_date=pd.Timestamp(edate),
        B2_STOT=num(b2), C2_SPREV=num(c2), D2_SCUR=num(d2), E2_START_BAL=num(e2),
        B3_ETOT=num(b3), C3_EPREV=num(c3), D3_ECUR=num(d3), E3_END_BAL=num(e3),
        topup1_net=num(c7), topup2_net=num(c8),
        p1=float(p1), stamp=num(stamp,0.036), monthly_fee=float(monthly_fee), zero_tail=int(num(zero_tail,0))
    )
    res = distribute(inp)
    card_q.markdown(f"<div style='background:#14532d;color:#fff;padding:12px;border-radius:12px;text-align:center;'>الكمية المستهدفة (م³): {res.q_target:.1f}</div>", unsafe_allow_html=True)
    card_v.markdown(f"<div style='background:#0f766e;color:#fff;padding:12px;border-radius:12px;text-align:center;'>القيمة المستهدفة (ج): {res.v_target:.3f}</div>", unsafe_allow_html=True)

    df = res.table.copy()
    # Show table without index (removes the extra column before 'مسلسل')
    grid_ph.dataframe(df, use_container_width=True, hide_index=True)

    b1,b2 = st.columns(2)
    b1.download_button("تحميل Excel", data=bytes_xlsx(df), file_name="sawaqat.xlsx")
    b2.download_button("تحميل CSV", data=bytes_csv(df), file_name="sawaqat.csv")
