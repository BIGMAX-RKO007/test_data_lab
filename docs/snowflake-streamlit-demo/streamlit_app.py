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
st.caption("表示している数値・案件・取引先はすべてダミーです。")