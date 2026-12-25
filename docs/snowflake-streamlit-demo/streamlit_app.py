"""月次フロー実績速報 画面プロトタイプ（すべてダミーデータ）"""
import random
from datetime import date, datetime

import pandas as pd
import streamlit as st

st.set_page_config(page_title="月次フロー実績速報", layout="wide")

NAVY, BLUE = "#0b2270", "#3c64aa"
st.markdown(f"""<style>
.bar{{background:{BLUE};color:#fff;font-weight:700;padding:6px 14px;margin-bottom:6px}} 
.title{{background:{NAVY};color:#fff;font-size:1.4rem;font-weight:700;padding:8px 18px;display:inline-block}} 
.wrap{{overflow-x:auto}} 
table.flow{{border-collapse:collapse;width:100%;font-size:.78rem;background:#fff;color:#111}} 
.flow th,.flow td{{border:1px solid #667;padding:3px 6px;text-align:right;white-space:nowrap}} 
.flow th{{text-align:center;background:#eef1f8}} 
.flow td:first-child{{text-align:left}} 
.flow tr.total td{{background:#fff6c2;font-weight:700}} 
</style>""", unsafe_allow_html=True) 

DOMAINS = ["モビリティ(ロジスティクス)", "エネルギー環境", "ICTサービス", "ヘルスケア", 
            "不動産", "航空機", "ファイナンス", "国内リース割賦等"]
CUSTOMER = ["特定大企業", "エリア"]
OTHER = "再リース・売却・流動化収益等"
LEVELS = ["ドメイン", "部店", "課", "個人"]
MEASURES = ["a", "ap", "c", "cp", "h", "j", "jp", "jh", "w", "wp", "m", "n", "o"] 

@st.cache_data
def make_data(kind):
    """個人単位のダミー実績。上の階層は合算して作る。"""
    rnd = random.Random(1 if kind == "速報" else 2)
    rows = []
    for d in DOMAINS + CUSTOMER:
        for b in range(1, 3):
            for k in range(1, 3):
                for p in range(1, 4):
                    c = rnd.uniform(0, 6)
                    cp = c * rnd.uniform(.8, 2.0)
                    j = c * rnd.uniform(.02, .1)
                    a = c * rnd.uniform(.1, .5)
                    rows.append(dict(
                        ドメイン=d, 部店=f"第{b}部", 課=f"{k}課", 個人=f"担当{b}{k}{p}",
                        a=a, ap=a * rnd.uniform(.7, 2), c=c, cp=cp, h=cp * 1.4,
                        j=j, jp=j * rnd.uniform(.8, 1.6), jh=j * rnd.uniform(3, 9),
                        w=c * .012, wp=c * .013, m=rnd.uniform(0, 3),
                        n=rnd.uniform(0, 5), o=rnd.uniform(0, 5)))
    return pd.DataFrame(rows)

@st.cache_data
def make_deals():
    rnd = random.Random(7)
    deals = []
    for i in range(1, 49):
        deals.append(dict(
            id=i, 件名=f"サンプル案件{i:02d}", 取引先名=f"株式会社サンプル{rnd.randint(1, 30):02d}",
            部=f"営業第{rnd.randint(1, 3)}部", ドメイン=rnd.choice(DOMAINS + CUSTOMER),
            契約額=rnd.randint(1, 80), 確度=rnd.choice("ABC"),
            区分=rnd.choice(["成約", "見込"])))
    return pd.DataFrame(deals)

def num(v):
    return f"△{abs(v):,.0f}" if round(v) < 0 else f"{v:,.0f}"

def dec(v):
    return f"△{abs(v):,.1f}" if round(v, 1) < 0 else f"{v:,.1f}"

def pct(x, y):
    return f"{x / y:.1%}" if y else "-"

def cells(s):
    rate, plan_rate = (s.w / s.c, s.wp / s.c) if s.c else (0, 0)
    return [num(s.a), num(s.a - s.ap), num(s.c), num(s.c - s.cp), pct(s.c, s.h),
            f"{rate:.2%}", f"{(rate - plan_rate) * 100:+.2f}%",
            dec(s.j), dec(s.j - s.jp), pct(s.j, s.jh), num(s.m), num(s.n), num(s.o)]

def table_html(total_label, total, groups, other):
    head = (
        "<tr><th rowspan=4>区分</th><th colspan=10>営業実績(前月迄の暫定値)</th><th colspan=3>当月計画</th></tr>"
        "<tr><th colspan=5>資金成約</th><th colspan=2>口銭率</th><th colspan=3>現価法収益・手数料等</th><th colspan=3>資金成約</th></tr>"
        "<tr><th colspan=2>前月(単月)</th><th colspan=2>前月迄累計</th><th rowspan=2>上期<br>達成率</th>"
        "<th colspan=2>前月迄累計</th><th colspan=2>前月迄累計</th><th rowspan=2>上期<br>達成率</th><th colspan=3>当月(単月)</th></tr>"
        "<tr><th>実績</th><th>計画差異</th><th>実績</th><th>計画差異</th><th>実績</th><th>予実差異</th>"
        "<th>実績</th><th>計画差異</th><th>確度AB</th><th>計画</th><th>前年同月</th></tr>")
    
    def tr(name, values, cls=""):
        return f"<tr class='{cls}'><td>{name}</td>" + "".join(f"<td>{v}</td>" for v in values) + "</tr>"
    
    body = tr(total_label, cells(total), "total")
    body += "".join(tr(n, cells(s)) for n, s in groups.iterrows())
    if other is not None:
        body += tr(OTHER, ["-"] * 7 + [dec(other)] + ["-"] * 5)
    return f"<div class='wrap'><table class='flow'>{head}{body}</table></div>"

@st.dialog("商談詳細")
def show_detail(deal):
    st.caption("表示項目は未定のため、仮の項目です。")
    for key in ["件名", "取引先名", "部", "ドメイン", "確度", "区分"]:
        st.write(f"**{key}**　{deal[key]}")
    st.write(f"**契約額**　{deal['契約額']}億円")

@st.dialog("大口案件一覧", width="large")
def show_all(df):
    st.dataframe(df, hide_index=True)

today = date.today()
prev_month = 12 if today.month == 1 else today.month - 1

st.markdown("<div class='title'>月次フロー実績速報（営業関係部長会資料）</div>", unsafe_allow_html=True)
h1, h2, h3 = st.columns(3)
h1.write(f"対象月：**{today.month}月**")
kind = h2.radio("区分", ["速報", "確報"], horizontal=True)
h3.write(f"更新日時：**{datetime.now():%m/%d %H:%M}**")

main, side = st.columns([7, 3], gap="large")

with main:
    data = make_data(kind)
    # ドリルダウン：上の階層を選ぶと次の階層の選択肢が出る
    path = []
    view = data
    for i, col in enumerate(st.columns(3)):
        if len(path) != i:
            break
        options = DOMAINS if i == 0 else sorted(view[LEVELS[i]].unique())
        choice = col.selectbox(f"{LEVELS[i]}を選んで下の階層へ", ["すべて"] + list(options),
                               key="drill" + "/".join(path) + str(i))
        if choice != "すべて":
            path.append(choice)
            view = view[view[LEVELS[i]] == choice]
    
    level = LEVELS[len(path)]
    groups = view.groupby(level, sort=False)[MEASURES].sum()
    other = None
    if not path:
        groups = groups.reindex(DOMAINS + CUSTOMER)
        other = 11.0
    total = view[MEASURES].sum()
    if other:
        total["j"] += other
        total["jp"] += other
    st.caption(" ＞ ".join(["総合計"] + path) + "　｜　単位：億円")
    st.markdown(table_html(" ＞ ".join(path) or "総合計", total, groups, other),
                unsafe_allow_html=True)
    
    deals = make_deals()
    for col, month, status, label in zip(st.columns(2), [prev_month, today.month],
                                          ["成約", "見込"], ["大口案件成約", "大口案件見込"]):
        with col:
            st.markdown(f"<div class='bar'>{month}月　{label}</div>", unsafe_allow_html=True)
            ranked = deals[deals["区分"] == status].sort_values("契約額", ascending=False)
            ranked = ranked[["件名", "契約額", "ドメイン"]].rename(columns={"件名": "案件名", "契約額": "契約額(億)"})
            ranked.insert(0, "順位", range(1, len(ranked) + 1))
            st.dataframe(ranked.head(3), hide_index=True)
            if st.button("もっと見る", key=status):
                show_all(ranked)

with side:
    st.markdown("<div class='bar'>商談</div>", unsafe_allow_html=True)
    dept = st.selectbox("部選択", ["すべて", "営業第1部", "営業第2部", "営業第3部"])
    listed = deals if dept == "すべて" else deals[deals["部"] == dept]
    size = 8
    pages = max(1, -(-len(listed) // size))
    page = st.number_input(f"ページ（全{pages}ページ）", 1, pages, 1, key=f"page_{dept}")
    for _, deal in listed.iloc[(page - 1) * size: page * size].iterrows():
        left, right = st.columns([4, 1])
        left.markdown(f"**{deal['件名']}**  \n{deal['取引先名']}")
        if right.button("詳細", key=f"deal_{deal['id']}"):
            show_detail(deal)

st.caption("表示している数値・案件・取引先はすべてダミーです。")