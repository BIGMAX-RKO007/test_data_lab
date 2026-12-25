"""月次フロー実績速報 画面（数据读取见 data_access.py）
月次フロー実績速報画面（Spare/日常版 Streamlit 原型）。
与 docs/snowflake-streamlit-demo/streamlit_app.py 的“完全 Dummy 原型”不同，
本版本通过外部 data_access 模块读取数据（load_flow / load_deals），
支持“真实数据 + dummy 兜底”的混合模式。
"""
from datetime import date

import streamlit as st

from data_access import CUSTOMER, DOMAINS, OTHER, USE_DUMMY, load_deals, load_flow

# 页面级配置：标题与宽屏布局（便于表格展示）
st.set_page_config(page_title="月次フロー実績速報", layout="wide")

# ---------- 样式（CSS） ----------
# NAVY / BLUE：主题色，用于标题、按钮、徽标等 UI 元素
NAVY, BLUE = "#0b2270", "#3c64aa"
st.markdown(f"""<style>
/* 蓝色标题/标签条 */
.bar{{background:{BLUE};color:#fff;font-weight:700;padding:6px 14px;margin-bottom:6px}}
/* 深蓝标题块 */
.title{{background:{NAVY};color:#fff;font-size:1.4rem;font-weight:700;padding:8px 18px;display:inline-block}}
/* 横向滚动容器，防止宽表格被截断 */
.wrap{{overflow-x:auto}}
/* 主表格（table.flow）：边框、字体、右对齐、白底黑字 */
table.flow{{border-collapse:collapse;width:100%;font-size:.68rem;background:#fff;color:#111}}
.flow th,.flow td{{border:1px solid #667;padding:2px 3px;text-align:right;white-space:nowrap}}
.flow th{{text-align:center;background:#eef1f8}}
.flow td:first-child{{text-align:left}}
.flow tr.total td{{background:#fff6c2;font-weight:700}}
/* 居中标签条（商談 等） */
.bar.center{{text-align:center}}
/* 头部容器（st-key-hdr）：浅灰背景，分栏显示对象月/区分/更新日时 */
.st-key-hdr{{margin-top:12px;background:#f0f0f3;padding:4px 12px;max-width:640px}}
.st-key-hdr [data-testid="stColumn"]+[data-testid="stColumn"]{{border-left:1px solid #999;padding-left:14px}}
.st-key-hdr p{{margin:0;white-space:nowrap}}
/* 大表格（table.big）：固定布局，用于大口案件一览 */
table.big{{width:100%;border-collapse:collapse;font-size:.8rem;table-layout:fixed}}
.big th{{background:#d6def0;color:#444;border:2px solid #fff;padding:4px;text-align:center}}
.big td{{border:0;padding:5px 4px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.big tr{{border:0}}
/* “もっと見る”按钮容器：链接式蓝色文字 */
[class*="st-key-more_"]{{width:100%!important}}
[class*="st-key-more_"] div{{width:100%;display:flex;justify-content:flex-end}}
[class*="st-key-more_"] button{{text-decoration:underline;color:{BLUE}}}
/* 商談列表“詳細”按钮：链接式蓝色文字 */
[class*="st-key-deal_"] button{{text-decoration:underline;color:{BLUE};padding:0;min-height:0}}
/* 单元格文本：小字、不换行、溢出省略 */
.cell{{font-size:.78rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.cell b{{color:{NAVY};margin-right:6px}}
/* 分页控件容器（st-key-pager）：浅灰圆角背景，居中 */
.st-key-pager{{background:#e4e4e4;border-radius:20px;max-width:190px;margin:8px auto}}
.st-key-pager button{{min-height:0;padding:0 8px}}
.st-key-pager p{{text-align:center;margin:0}}
/* 头部与分页容器内部串行，去外边距 */
.st-key-hdr [data-testid="stMarkdownContainer"],.st-key-pager [data-testid="stMarkdownContainer"]{{margin:0}}
/* 头部列：最小高度，垂直居中 */
.st-key-hdr [data-testid="stColumn"]{{min-height:34px;display:flex;flex-direction:column;justify-content:center}}
/* 头部 radio：行排列，间距 10px */
.st-key-hdr [data-testid="stRadio"]{{display:flex;flex-direction:row;align-items:center;gap:10px}}
/* 头部标签：去外边距，宽度自适应 */
.st-key-hdr [data-testid="stWidgetLabel"]{{margin:0;padding:0;min-height:0;width:auto}}
/* 部门选择容器宽度上限 */
.st-key-dept{{max-width:190px}}
/* 分页容器内边距 */
.st-key-pager{{padding:2px 8px}}
/* 分页列：垂直居中 */
.st-key-pager [data-testid="stColumn"]{{display:flex;flex-direction:column;justify-content:center;align-items:center}}
.st-key-pager p{{line-height:24px}}
.st-key-pager button{{height:24px}}
/* 下钻选择框：最小高度、小字体 */
.st-key-drill [data-baseweb="select"]>div{{min-height:28px;height:28px;font-size:.75rem}}
.st-key-drill [data-testid="stMarkdownContainer"]{{margin:0}}
.st-key-drill .crumb{{font-size:.72rem;color:#777;text-align:right}}
/* 商談详情弹窗：灰色圆角边框 */
[role="dialog"]:has(.st-key-detail){{border:3px solid #b8b8b8;border-radius:14px}}
.st-key-detail{{min-height:480px}}
/* 商談详情表格（table.info）：边框仅保留底部横线 */
table.info{{width:100%;border-collapse:collapse;border:0}}
.info tr,.info th,.info td{{border:0;border-bottom:1px solid #ddd}}
.info th{{width:28%;text-align:left;padding:14px 8px;color:{NAVY}}}
.info td{{padding:14px 8px}}
/* 徽标标签（badge）：蓝底白字，固定宽度 */
.badge{{background:{BLUE};color:#fff;font-weight:700;width:137px;text-align:center;padding:3px 0;margin-bottom:12px}}
</style>""", unsafe_allow_html=True)

# 下钻层级顺序：ドメイン > 部店 > 課 > 個人
LEVELS = ["ドメイン", "部店", "課", "個人"]  # 下钻层级
# 指标列（13 列，对应表格 cells）
MEASURES = ["a", "ap", "c", "cp", "h", "j", "jp", "jh", "w", "wp", "m", "n", "o"]


# ---------- 数值格式与表格 ----------
# 将数值格式化为带千分位的整数字符串；负值仍显示绝对值（注意：此处原代码未加 △ 前缀）
def num(v):
    return f"△{abs(v):,.0f}" if round(v) < 0 else f"{abs(v):,.0f}"


# 将数值格式化为带千分位的一位小数字符串
def dec(v):
    return f"△{abs(v):,.1f}" if round(v, 1) < 0 else f"{abs(v):,.1f}"


# 百分比计算；分母为 0 时返回 "-"
def pct(x, y):
    return f"{x / y:.1%}" if y else "-"


# 根据单行 DataFrame 生成 13 个展示单元格（对应 MEASURES 列）
# 列顺序：a, a-ap, c, c-cp, 上期達成率(c/h), 占比(rate), 计划差异(rate-plan_rate),
# j, j-jp, 上期達成率(j/jh), m, n, o
def cells(s):
    rate, plan_rate = (s.w / s.c, s.wp / s.c) if s.c else (0, 0)
    return [num(s.a), num(s.a - s.ap), num(s.c), num(s.c - s.cp), pct(s.c, s.h),
            f"{rate:.2%}", f"{(rate - plan_rate) * 100:+.2f}%",
            dec(s.j), dec(s.j - s.jp), pct(s.j, s.jh), num(s.m), num(s.n), num(s.o)]


# 构建主表格 HTML（<div class='wrap'><table class='flow'>...</table></div>）
# 参数：
#   total_label - 总计行标签（如 "総合計" 或下钻路径）
#   total - 总计行的 DataFrame 行（Series）
#   groups - 分组汇总后的 DataFrame（按 LEVELS[len(path)] 分组）
#   other - 其他行的 j 值（若不为 None，在表格末尾追加 "その他" 行）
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
# 商談详情弹窗（无标题，下方用蓝色 badge 显示“商談詳細”）
@st.dialog("\u200b", width="large")  # 見出しは下の青いラベルで表示
def show_detail(deal):
    with st.container(key="detail"):
        st.markdown("<div class='badge'>商談詳細</div>", unsafe_allow_html=True)
        st.caption("表示項目は未定のため、仮の項目です。")
        items = [(k, deal[k]) for k in ["件名", "取引先名", "部", "ドメイン", "確度", "区分"]]
        items.append(("契約額", f"{deal['契約額']}億円"))
        rows = "".join(f"<tr><th>{k}</th><td>{v}</td></tr>" for k, v in items)
        st.markdown(f"<table class='info'>{rows}</table>", unsafe_allow_html=True)


# 大口案件一览弹窗（全量 DataFrame，不分页）
@st.dialog("大口案件一覧", width="large")
def show_all(df):
    st.dataframe(df, hide_index=True)


# ---------- 页面主体 ----------
today = date.today()
prev_month = 12 if today.month == 1 else today.month - 1

# 页面标题
st.markdown("<div class='title'>月次フロー実績速報（営業関係部長会資料）</div>", unsafe_allow_html=True)
# 头部三栏：对象月 / 区分 / 更新日时
with st.container(key="hdr"):
    h1, h2, h3 = st.columns([2, 3, 3], vertical_alignment="center")
    h1.write(f"対象月：{today.month}月")
    kind = h2.radio("区分：", ["速報", "確報"], horizontal=True)
    # 先选区分，再按区分读数据（速報/確報 决定数据来源）
    data, updated = load_flow(kind, today)
    h3.write(f"更新日時：**{updated:%m/%d %H:%M}**" if updated else "更新日時：-")

# 若无数据则提示并停止
if data.empty:
    st.warning("対象データがありません。")
    st.stop()

# 主侧分栏：左 7 宽（下钻 + 主表），右 3 宽（商談列表）
main, side = st.columns([7, 3], gap="medium")

# 左侧：下钻选择 + 主表
with main:
    # ドリルダウン：上の階層を選ぶと次の階層の选择肢が出る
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
        # 未下钻时：按 DOMAINS + CUSTOMER 顺序重排，并计算“其他”值（域名等于 OTHER 的 j 汇总）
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
# 分左右两列：前月“成約” / 当月“見込”
for col, month, status, label in zip(st.columns(2), [prev_month, today.month],
                                     ["成約", "見込"], ["大口案件成約", "大口案件見込"]):
    with col:
        st.markdown(f"<div class='bar'>{month}月　{label}</div>", unsafe_allow_html=True)
        ranked = deals[deals["区分"] == status].sort_values("契約額", ascending=False)
        ranked = ranked[["案件名", "契約額", "ドメイン"]]
        ranked.insert(0, "順位", range(1, len(ranked) + 1))
        # 注意：big_table 函数定义于 data_access 模块，用于渲染带表头的大表格
        st.markdown(big_table(ranked.head(3)), unsafe_allow_html=True)
        if st.button("▷もっと見る", key=f"more_{status}", type="tertiary"):
            show_all(ranked)

# dummy 数据提示
if USE_DUMMY:
    st.caption("表示している数値・案件・取引先はすべてダミーです。")