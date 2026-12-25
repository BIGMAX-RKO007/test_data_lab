"""月次フロー実績速報（单文件版）
接入真数据：修改下面“数据读取”部分的表名和 SQL 字段名，再把 USE_DUMMY 改成 False。"""
import random
from datetime import date, datetime

import pandas as pd
import streamlit as st


st.set_page_config(page_title="月次フロー実績速報", layout="wide")

# ==================== 数据读取 ====================
USE_DUMMY = True  # True：假数据　False：查询 Snowflake

# ===== 要改的地方：实际的表名（库.模式.表） =====
T_FLOW = "MY_DB.MY_SCHEMA.FLOW_MONTHLY"     # 月次实绩/计划（按个人、按月）
T_OPP = "MY_DB.MY_SCHEMA.OPPORTUNITY"       # 商談
T_ACCOUNT = "MY_DB.MY_SCHEMA.ACCOUNT"       # 取引先
T_EMPLOYEE = "MY_DB.MY_SCHEMA.EMPLOYEE"     # 従業員

OTHER = "再リース・売却・流動化収益等"
DOMAINS = ["モビリティ(ロジスティクス)", "エネルギー環境", "ICTサービス", "ヘルスケア",
           "不動産", "航空機", "ファイナンス", "国内リース割賦等"]
CUSTOMER = ["特定大企業", "エリア"]

# ---------- 主表 SQL ----------
# 假设 FLOW_MONTHLY 的结构：一行 = 一个人 × 一个月 × 速報/確報
#   TARGET_MONTH(DATE，每月1日), REPORT_KIND('速報'/'確報'),
#   DOMAIN, BRANCH, SECTION, PERSON,
#   CONTRACT_ACT, CONTRACT_PLAN      資金成約 实绩/计划（亿日元）
#   REVENUE_ACT, REVENUE_PLAN        現価法収益 实绩/计划
#   FEE_ACT, FEE_PLAN                口銭率的分子（请按正式定义修改）
#   CONTRACT_AB                      確度AB 金额
#   UPDATED_AT                       数据更新时间
FLOW_SQL = f"""
WITH p AS (  -- 日期参数只在这里传一次
    SELECT ?::DATE AS cur_m, ?::DATE AS prev_m, ?::DATE AS fy_start,
           ?::DATE AS half_end, ?::DATE AS ly_m, ?::STRING AS kind
)
SELECT
    DOMAIN AS "ドメイン", BRANCH AS "部店", SECTION AS "課", PERSON AS "個人",
    -- 上月单月
    SUM(IFF(TARGET_MONTH = prev_m, CONTRACT_ACT, 0))  AS "a",
    SUM(IFF(TARGET_MONTH = prev_m, CONTRACT_PLAN, 0)) AS "ap",
    -- 本年度 4 月到上月的累计
    SUM(IFF(TARGET_MONTH BETWEEN fy_start AND prev_m, CONTRACT_ACT, 0))  AS "c",
    SUM(IFF(TARGET_MONTH BETWEEN fy_start AND prev_m, CONTRACT_PLAN, 0)) AS "cp",
    SUM(IFF(TARGET_MONTH BETWEEN fy_start AND prev_m, REVENUE_ACT, 0))   AS "j",
    SUM(IFF(TARGET_MONTH BETWEEN fy_start AND prev_m, REVENUE_PLAN, 0))  AS "jp",
    SUM(IFF(TARGET_MONTH BETWEEN fy_start AND prev_m, FEE_ACT, 0))       AS "w",
    SUM(IFF(TARGET_MONTH BETWEEN fy_start AND prev_m, FEE_PLAN, 0))      AS "wp",
    -- 上期（4〜9月）计划，达成率的分母
    SUM(IFF(TARGET_MONTH BETWEEN fy_start AND half_end, CONTRACT_PLAN, 0)) AS "h",
    SUM(IFF(TARGET_MONTH BETWEEN fy_start AND half_end, REVENUE_PLAN, 0))  AS "jh",
    -- 当月计划与去年同月
    SUM(IFF(TARGET_MONTH = cur_m, CONTRACT_AB, 0))   AS "m",
    SUM(IFF(TARGET_MONTH = cur_m, CONTRACT_PLAN, 0)) AS "n",
    SUM(IFF(TARGET_MONTH = ly_m, CONTRACT_ACT, 0))   AS "o",
    MAX(UPDATED_AT) AS "updated_at"
FROM {T_FLOW} CROSS JOIN p
WHERE REPORT_KIND = kind
  AND TARGET_MONTH BETWEEN LEAST(ly_m, fy_start) AND GREATEST(cur_m, half_end)
GROUP BY 1, 2, 3, 4
"""

# ---------- 商談 SQL ----------
# 上月成約 + 当月見込。抽取条件和归属部店的口径需要和业务方确认。
DEAL_SQL = f"""
WITH p AS (SELECT ?::DATE AS cur_m, ?::DATE AS prev_m)
SELECT
    o.ID AS "id",
    o.NAME AS "件名",
    o.NAME AS "案件名",
    a.NAME AS "取引先名",
    e.DEPARTMENT AS "部",
    e.DOMAIN AS "ドメイン",                  -- 或改成按部店主数据转换
    ROUND(o.REVENUE / 100000000, 1) AS "契約額",  -- 日元 → 亿日元
    o.RANK AS "確度",
    IFF(o.IS_WON, '成約', '見込') AS "区分"
FROM {T_OPP} o
CROSS JOIN p
LEFT JOIN {T_ACCOUNT} a ON a.ID = o.ACCOUNT_ID
LEFT JOIN {T_EMPLOYEE} e ON e.ID = o.OWNER_ID
WHERE (o.IS_WON AND DATE_TRUNC('MONTH', o.CLOSE_DATE) = p.prev_m)
   OR (NOT o.IS_CLOSED AND o.RANK IN ('A', 'B')
       AND DATE_TRUNC('MONTH', o.CLOSE_DATE) = p.cur_m)
ORDER BY "契約額" DESC NULLS LAST
"""


def month_params(today):
    """计算 SQL 需要的各个月份（都用当月 1 日表示）。"""
    cur = today.replace(day=1)
    prev = date(cur.year - (cur.month == 1), (cur.month - 2) % 12 + 1, 1)
    fy = prev.year if prev.month >= 4 else prev.year - 1  # 4 月开始的财年
    return cur, prev, date(fy, 4, 1), date(fy, 9, 1), date(cur.year - 1, cur.month, 1)


def query(sql, params):
    """执行 SQL 并返回 DataFrame。在 Snowflake 上不需要写账号密码。"""
    session = st.connection("snowflake").session()
    return session.sql(sql, params=[str(p) for p in params]).to_pandas()


@st.cache_data(ttl=600)  # 结果缓存 10 分钟，避免每次点击都查库
def load_flow(kind, today):
    """返回 (明细 DataFrame, 更新时间)。"""
    if USE_DUMMY:
        return dummy_flow(kind), datetime.now()
    df = query(FLOW_SQL, [*month_params(today), kind])
    updated = df["updated_at"].max() if not df.empty else None
    df = df.drop(columns="updated_at")
    keys = ["ドメイン", "部店", "課", "個人"]
    df[keys] = df[keys].fillna("未設定")
    nums = df.columns.difference(keys)
    df[nums] = df[nums].astype(float).fillna(0)  # Decimal → float
    return df, updated


@st.cache_data(ttl=600)
def load_deals(today):
    if USE_DUMMY:
        return dummy_deals()
    cur, prev = month_params(today)[:2]
    df = query(DEAL_SQL, [cur, prev])
    text = ["件名", "案件名", "取引先名", "部", "ドメイン", "確度"]
    df[text] = df[text].fillna("-")
    df["契約額"] = df["契約額"].astype(float).fillna(0)
    return df


# ===== 以下是假数据，接入真数据后可以整段删除 =====
def dummy_flow(kind):
    rnd = random.Random(1 if kind == "速報" else 2)
    rows = []
    for d in DOMAINS + CUSTOMER:
        for b in (1, 2):
            for k in (1, 2):
                for p in (1, 2, 3):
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
    other = dict.fromkeys(rows[0], 0)
    other.update(ドメイン=OTHER, 部店="-", 課="-", 個人="-", j=11.0, jp=11.0)
    return pd.DataFrame(rows + [other])


def dummy_deals():
    rnd = random.Random(7)
    deals = []
    for i in range(48):
        code = chr(65 + i % 26) * 2
        deals.append({
            "id": i + 1, "件名": "XXXXX XXXXX", "案件名": f"サンプル案件{i + 1:02d}",
            "取引先名": f"株式会社 {code}", "部": f"営業第{rnd.randint(1, 3)}部",
            "ドメイン": rnd.choice(DOMAINS + CUSTOMER), "契約額": rnd.randint(1, 15),
            "確度": rnd.choice("AB"), "区分": rnd.choice(["成約", "見込"])})
    return pd.DataFrame(deals)


# ==================== 画面 ====================
# ---------- 样式（CSS） ----------
NAVY, BLUE = "#0b2270", "#3c64aa"
st.markdown(f"""<style>
.bar{{background:{BLUE};color:#fff;font-weight:700;padding:6px 14px;margin-bottom:6px}}
.title{{background:{NAVY};color:#fff;font-size:1.4rem;font-weight:700;padding:8px 18px;display:inline-block}}
.wrap{{overflow-x:auto}}
table.flow{{border-collapse:collapse;width:100%;font-size:.68rem;background:#fff;color:#111}}
.flow th,.flow td{{border:1px solid #667;padding:2px 3px;text-align:right;white-space:nowrap}}
.flow th{{text-align:center;background:#eef1f8}}
.flow td:first-child{{text-align:left}}
.flow tr.total td{{background:#fff6c2;font-weight:700}}
.bar.center{{text-align:center}}
.st-key-hdr{{margin-top:12px;background:#f0f0f3;padding:4px 12px;max-width:640px}}
.st-key-hdr [data-testid="stColumn"]+[data-testid="stColumn"]{{border-left:1px solid #999;padding-left:14px}}
.st-key-hdr p{{margin:0;white-space:nowrap}}
table.big{{width:100%;border-collapse:collapse;font-size:.8rem;table-layout:fixed}}
.big th{{background:#d6def0;color:#444;border:2px solid #fff;padding:4px;text-align:center}}
.big td{{border:0;padding:5px 4px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.big tr{{border:0}}
[class*="st-key-more_"]{{width:100%!important}}
[class*="st-key-more_"] div{{width:100%;display:flex;justify-content:flex-end}}
[class*="st-key-more_"] button{{text-decoration:underline;color:{BLUE}}}
[class*="st-key-deal_"] button{{text-decoration:underline;color:{BLUE};padding:0;min-height:0}}
.cell{{font-size:.78rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.cell b{{color:{NAVY};margin-right:6px}}
.st-key-pager{{background:#e4e4e4;border-radius:20px;max-width:190px;margin:8px auto}}
.st-key-pager button{{min-height:0;padding:0 8px}}
.st-key-pager p{{text-align:center;margin:0}}
.st-key-hdr [data-testid="stMarkdownContainer"],.st-key-pager [data-testid="stMarkdownContainer"]{{margin:0}}
.st-key-hdr [data-testid="stColumn"]{{min-height:34px;display:flex;flex-direction:column;justify-content:center}}
.st-key-hdr [data-testid="stRadio"]{{display:flex;flex-direction:row;align-items:center;gap:10px}}
.st-key-hdr [data-testid="stWidgetLabel"]{{margin:0;padding:0;min-height:0;width:auto}}
.st-key-dept{{max-width:190px}}
.st-key-pager{{padding:2px 8px}}
.st-key-pager [data-testid="stColumn"]{{display:flex;flex-direction:column;justify-content:center;align-items:center}}
.st-key-pager p{{line-height:24px}}
.st-key-pager button{{height:24px}}
.st-key-drill [data-baseweb="select"]>div{{min-height:28px;height:28px;font-size:.75rem}}
.st-key-drill [data-testid="stMarkdownContainer"]{{margin:0}}
.st-key-drill .crumb{{font-size:.72rem;color:#777;text-align:right}}
[role="dialog"]:has(.st-key-detail){{border:3px solid #b8b8b8;border-radius:14px}}
.st-key-detail{{min-height:480px}}
table.info{{width:100%;border-collapse:collapse;border:0}}
.info tr,.info th,.info td{{border:0;border-bottom:1px solid #ddd}}
.info th{{width:28%;text-align:left;padding:14px 8px;color:{NAVY}}}
.info td{{padding:14px 8px}}
.badge{{background:{BLUE};color:#fff;font-weight:700;width:137px;text-align:center;padding:3px 0;margin-bottom:12px}}
</style>""", unsafe_allow_html=True)

LEVELS = ["ドメイン", "部店", "課", "個人"]  # 下钻层级
MEASURES = ["a", "ap", "c", "cp", "h", "j", "jp", "jh", "w", "wp", "m", "n", "o"]


# ---------- 数值格式与表格 ----------
def big_table(df):
    head = ("<colgroup><col style='width:11%'><col style='width:52%'><col style='width:15%'>"
            "<col style='width:22%'></colgroup><tr><th>順位</th><th>案件名</th><th>契約額</th><th>ドメイン</th></tr>")
    body = "".join(
        f"<tr><td style='text-align:center'>{r.順位}</td><td title='{r.案件名}'>{r.案件名}</td>"
        f"<td style='text-align:right'>{r.契約額}億</td><td title='{r.ドメイン}'>[{r.ドメイン}]</td></tr>"
        for r in df.itertuples())
    return f"<table class='big'>{head}{body}</table>"


def num(v):
    return f"△{abs(v):,.0f}" if round(v) < 0 else f"{abs(v):,.0f}"


def dec(v):
    return f"△{abs(v):,.1f}" if round(v, 1) < 0 else f"{abs(v):,.1f}"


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


# ---------- 弹窗 ----------
@st.dialog("\u200b", width="large")  # 見出しは下の青いラベルで表示
def show_detail(deal):
    with st.container(key="detail"):
        st.markdown("<div class='badge'>商談詳細</div>", unsafe_allow_html=True)
        st.caption("表示項目は未定のため、仮の項目です。")
        items = [(k, deal[k]) for k in ["件名", "取引先名", "部", "ドメイン", "確度", "区分"]]
        items.append(("契約額", f"{deal['契約額']}億円"))
        rows = "".join(f"<tr><th>{k}</th><td>{v}</td></tr>" for k, v in items)
        st.markdown(f"<table class='info'>{rows}</table>", unsafe_allow_html=True)


@st.dialog("大口案件一覧", width="large")
def show_all(df):
    st.dataframe(df, hide_index=True)


# ---------- 页面主体 ----------
today = date.today()
prev_month = 12 if today.month == 1 else today.month - 1

st.markdown("<div class='title'>月次フロー実績速報（営業関係部長会資料）</div>", unsafe_allow_html=True)
with st.container(key="hdr"):
    h1, h2, h3 = st.columns([2, 3, 3], vertical_alignment="center")
    h1.write(f"対象月：{today.month}月")
    kind = h2.radio("区分：", ["速報", "確報"], horizontal=True)
    # 先选区分，再按区分读数据
    data, updated = load_flow(kind, today)
    h3.write(f"更新日時：**{updated:%m/%d %H:%M}**" if updated else "更新日時：-")

if data.empty:
    st.warning("対象データがありません。")
    st.stop()

main, side = st.columns([7, 3], gap="medium")

# 左侧：下钻选择 + 主表
with main:
    # ドリルダウン：上の階層を選ぶと次の階層の選択肢が出る
    path = []
    view = data
    bar = st.container(key="drill")
    cols = bar.columns([3, 2, 2, 3], vertical_alignment="center", gap="small")
    for i, col in enumerate(cols[:3]):
        if len(path) != i:
            break
        options = DOMAINS if i == 0 else sorted(view[LEVELS[i]].unique())
        choice = col.selectbox(LEVELS[i], ["すべて"] + list(options), label_visibility="collapsed",
                               format_func=lambda x, n=LEVELS[i]: f"{n}：すべて" if x == "すべて" else x,
                               key="drill" + "/".join(path) + str(i))
        if choice != "すべて":
            path.append(choice)
            view = view[view[LEVELS[i]] == choice]

    level = LEVELS[len(path)]
    groups = view.groupby(level, sort=False)[MEASURES].sum()
    other = None
    if not path:
        groups = groups.reindex(DOMAINS + CUSTOMER, fill_value=0)
        other = data.loc[data["ドメイン"] == OTHER, "j"].sum()
    total = view[MEASURES].sum()
    cols[3].markdown("<div class='crumb'>単位：億円</div>", unsafe_allow_html=True)
    st.markdown(table_html(" ＞ ".join(path) or "総合計", total, groups, other),
                unsafe_allow_html=True)

# 商談数据（下方大口案件和右侧列表共用）
deals = load_deals(today)

# 右侧：商談列表与翻页
with side:
    st.markdown("<div class='bar center'>商談</div>", unsafe_allow_html=True)
    dept = st.selectbox("部選択", ["すべて"] + sorted(deals["部"].unique()),
                        label_visibility="collapsed",
                        index=None, placeholder="部選択", key="dept")
    listed = deals if dept in (None, "すべて") else deals[deals["部"] == dept]
    size = 8
    pages = max(1, -(-len(listed) // size))
    key = f"page_{dept}"
    page = st.session_state.setdefault(key, 1)

    def move(step):
        st.session_state[key] += step

    def row():
        return st.columns([5, 4, 2], vertical_alignment="center", gap="small")

    a, b, _ = row()
    a.markdown("**件名**")
    b.markdown("**取引先名**")
    for _, deal in listed.iloc[(page - 1) * size: page * size].iterrows():
        a, b, c = row()
        a.markdown(f"<div class='cell'><b>■</b>{deal['件名']}</div>", unsafe_allow_html=True)
        b.markdown(f"<div class='cell'>{deal['取引先名']}</div>", unsafe_allow_html=True)
        if c.button("詳細", key=f"deal_{deal['id']}", type="tertiary"):
            show_detail(deal)

    with st.container(key="pager"):
        a, b, c = st.columns([1, 2, 1], vertical_alignment="center")
        a.button("＜", key="prev", type="tertiary", disabled=page <= 1, on_click=move, args=(-1,))
        b.write(f"{page}/{pages}")
        c.button("＞", key="next", type="tertiary", disabled=page >= pages, on_click=move, args=(1,))

# 下方：大口案件（按契約額从大到小，显示前 3 件）
for col, month, status, label in zip(st.columns(2), [prev_month, today.month],
                                     ["成約", "見込"], ["大口案件成約", "大口案件見込"]):
    with col:
        st.markdown(f"<div class='bar'>{month}月　{label}</div>", unsafe_allow_html=True)
        ranked = deals[deals["区分"] == status].sort_values("契約額", ascending=False)
        ranked = ranked[["案件名", "契約額", "ドメイン"]]
        ranked.insert(0, "順位", range(1, len(ranked) + 1))
        st.markdown(big_table(ranked.head(3)), unsafe_allow_html=True)
        if st.button("▷もっと見る", key=f"more_{status}", type="tertiary"):
            show_all(ranked)

if USE_DUMMY:
    st.caption("表示している数値・案件・取引先はすべてダミーです。")
