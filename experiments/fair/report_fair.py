"""Self-contained bilingual summary for either public scoring task."""

from html import escape


def render(dest, rows, pairs, daily=False):
    def t(zh, en):
        return f'<span lang="zh">{escape(zh)}</span><span lang="en">{escape(en)}</span>'

    name = "D5" if daily else "Kp"
    h = t("同一缺报清单下的预警", "Warnings on the same missing files")
    header = t(
        "每次比较对所有模型同时删除同一组文件，允许排名和误报改变。各行的极值可以来自不同清单。",
        "One outage applies to every service. Ranks and false alerts may change. Row extrema can occur on different lists.",
    )
    html = [
        """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SpaceWx-Bench · Public scores</title>
<style>
body{font:16px/1.6 system-ui,sans-serif;margin:0 auto;color:#12334a;background:#f8fafb;max-width:980px;padding:4vh 4vw}
html[lang=en] span[lang=zh],html[lang=zh] span[lang=en]{display:none}
button{cursor:pointer;border:1px solid #cedade;color:#045950;background:white;padding:.6em 1em;border-radius:6px;float:right}
a{color:#006960}header{border-top:5px solid #00736e;padding-top:18px;color:#006960;font-weight:700}h1{font-size:clamp(24px,4vw,36px);line-height:1.3}h2{margin:1.7em 0 .3em;font-size:21px}
.panel{overflow:auto}p{max-width:860px}table{background:white;border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
td,th{text-align:right;white-space:nowrap;border-bottom:1px solid #dde6eb;padding:9px 12px}th{color:white;background:#12354a;font-size:14px}td:first-child,th:first-child{text-align:left}
.bar{display:inline-block;height:7px;width:62px;margin:0 8px;background:#dfe8ee;vertical-align:middle}i{display:block;background:#00736e;height:100%}
strong{color:#006960}.callout{padding:14px 18px;border-left:4px solid #00736e;background:#e8f4f1}
footer{margin-top:24px;font-size:14px}
</style>
<button onclick="document.documentElement.lang=document.documentElement.lang=='en'?'zh':'en'">中文 / English</button>""",
        f"<header>SPACEWX-BENCH &nbsp; / &nbsp; {name}</header><h1>{h}</h1><p>{header}</p>",
    ]
    unit = t("误报日", "false days") if daily else t("合并误报小时", "merged false hours")
    text = t("最少检出", "Fewest hits")
    note = (
        t(
            "每个已知 UTC 日只记一次。门槛按验证期负例日确定，未知日不参与计分。提前量至少 12 小时。",
            "Each known UTC day counts once. Validation budgets use negative days. Unknown labels are excluded. Minimum notice is 12 hours.",
        )
        if daily
        else t(
            "连续事件至少提前 12 小时命中任一正例格。误报小时按负例目标格去重，验证期误报率按时效分开控制。",
            "A hit targets any positive interval with 12 hours of notice. False hours count distinct negative targets. Validation controls the rate at each lead.",
        )
    )
    html.append("<p>" + note + "</p>")
    for panel in dict.fromkeys(r["panel"] for r in rows):
        items = [r for r in rows if r["panel"] == panel]
        v = items[0]
        events = v["positives"] if daily else v["events"]
        more = t(
            f"缺报上限 {v['cap']} 份，至多两段，共 {v['lists']:,} 张清单",
            f"Up to {v['cap']} files in at most two runs · {v['lists']:,} lists",
        )
        html.append(f'<h2>{escape(panel)}</h2><p>{more} · <a href="{panel}.json">JSON</a></p>')
        cols = [
            t("模型", "Model"),
            t("完整检出", "Intact"),
            text,
            unit,
            t("最多误报", "Max. false"),
            t("负例数", "Negatives"),
        ]
        html.append(
            '<div class="panel"><table><tr>'
            + "".join("<th>" + c + "</th>" for c in cols)
            + "</tr>"
        )
        for r in items:
            bar = f'<b class="bar"><i style="width:{100*r["minimum"]/max(events,1):.1f}%"></i></b>'
            values = [
                escape(r["model"]),
                f"{r['intact']} / {events}",
                f"{bar}<strong>{r['minimum']} / {events}</strong>",
            ]
            values.extend(
                [r["false_days"], r["max_false_days"], r["negatives"]]
                if daily
                else [r["merged_h"], r["max_h"], r["negative"]]
            )
            html.append("<tr>" + "".join(f"<td>{x}</td>" for x in values) + "</tr>")
        html.append("</table></div>")
        for gap in pairs:
            if gap["panel"] != panel:
                continue
            title = t("逐清单计算差值", "Differences under one list")
            html.append(
                f'<p class="callout">{title} · <b>{escape(gap["first"])} − {escape(gap["second"])}</b><br>'
                + t("检出数", "Hits")
                + f' [{gap["hits_min"]}, {gap["hits_max"]}] &nbsp; · &nbsp; {unit} [{gap["false_min"]}, {gap["false_max"]}]</p>'
            )
    html.append(
        '<footer><a href="scores.csv">CSV</a> · '
        + t(
            "区间表示历史可达范围。不能据此估计实际中断概率。",
            "Ranges are attainable extrema on historical records. They do not estimate operational probabilities.",
        )
        + "</footer></html>"
    )
    (dest / "index.html").write_bytes("\n".join(html).encode("utf8"))
