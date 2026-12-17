"""Self-contained en/zh reader for verified joint comparisons. No external scripts or assets."""

from html import escape
from pathlib import Path


def tr(en, zh):
    return f'<span lang="en">{en}</span><span lang="zh">{zh}</span>'


def table(head, rows):
    return (
        '<div class="scroll"><table><thead><tr>'
        + "".join(f"<th>{h}</th>" for h in head)
        + "</tr></thead><tbody>"
        + "".join("<tr>" + "".join(f"<td>{v}</td>" for v in row) + "</tr>" for row in rows)
        + "</tbody></table></div>"
    )


def render(seal, reports):
    name = escape(seal["service"])
    rules = [
        tr("Any disturbed bin", "任一扰动格"),
        tr("First bin", "仅首格"),
        tr("24 h groups · any", "24 小时合并 · 任一格"),
        tr("24 h groups · first", "24 小时合并 · 首格"),
        tr("All four on one list", "一张清单满足四条规则"),
        tr("All 24 settings", "一张清单满足 24 种设置"),
    ]
    title = tr("Which warnings can disappear?", "哪些预警会消失？")
    html = [
        (Path(__file__).with_name("joint_page.html")).read_text("utf8"),
        "<main><header><small>SPACEWX-BENCH / Kp</small>",
        f"<h1>{title}</h1><p><b>{name}</b> · {seal['validation']} · ",
        tr(
            "Lowest validation Brier among core and submitted services",
            "原六模型及本次提交中的验证最优",
        ),
        f" <b>{seal['selection']}</b></p>",
        tr(
            "Retrospective replay. No evidence of actual delivery or outage frequency.",
            "档案回放仅用于科研检验，无法推断实际送达或中断概率。",
        ),
        "</header>",
    ]
    for r in reports:
        b = r["cases"]
        fixed = "bounds" in r
        panel = r["panel"]
        n = r["hits"][0]
        floor = b["fixed_0" if fixed else "replay"]["timely"][0]
        stats = [
            (tr("Intact detections", "原及时检出"), n),
            (
                tr("Fewest left · same false alerts", "最少剩余 · 误报不变")
                if fixed
                else tr("After replay", "回放后"),
                floor,
            ),
        ]
        if fixed:
            stats.append(
                (
                    tr("Fewest left · none added", "最少剩余 · 不新增误报"),
                    b["no_new_0"]["timely"][0],
                )
            )
        html += [
            f"<section><small>{panel}</small><h2>",
            tr("Timely detections", "及时检出"),
            '</h2><div class="stats">',
            *(f"<div><strong>{v}</strong>{k}</div>" for k, v in stats),
            "</div>",
            "<p>",
            tr(
                "Forecast any positive bin at least 12 h before onset. Each event counts once. The two minima can use different lists.",
                "起始前至少 12 小时预报到任一超阈值格。每场只算一次。两种条件的最坏清单可以不同。",
            ),
            "</p><p>",
            tr("Cutoffs", "阈值"),
            f" 24 h {r['cutoffs'][0]:.6f} · 48 h {r['cutoffs'][1]:.6f} · ",
            tr("File cap", "最多缺报"),
            f" {r['cap']} · ",
            tr("Run cap", "最多段数"),
            f" {r['runs']}</p>",
        ]
        if fixed:
            html += [
                "<h3>",
                tr("Maximum net losses with ranks unchanged", "排名不变时的最大净少报"),
                "</h3>",
                table(
                    [
                        tr("Event rule", "命中规则"),
                        tr("Intact", "原检出"),
                        tr("Same false alerts", "误报不变"),
                        tr("None added", "不新增误报"),
                        tr("Min. changes for two", "少报两场最少改动"),
                    ],
                    [
                        [
                            rules[i],
                            r["hits"][i] if i < 4 else "—",
                            v["max_fixed"],
                            v["max_no_new"],
                            v["min_changes_for_two"]
                            if v["min_changes_for_two"] is not None
                            else tr("Impossible", "不可达"),
                        ]
                        for i, v in enumerate(r["bounds"].values())
                    ],
                ),
                "<p>",
                tr(
                    "Changes compare negative targets at each lead for this service. For all 24 settings we minimize the largest change across cutoffs. The last two rows use the smallest loss over the rules on one list.",
                    "改动按该模型各时效负例格计。24 种设置取三档阈值中最大的改动数。末两行先取同一清单在各规则下的最小净损失。",
                ),
                "</p><p>",
                tr("Lists checked", "已核对清单"),
                f" {r['scanned']:,} · ",
                tr("Ranks and false alerts fixed", "排名及误报不变"),
                f" {r['fixed']:,} · ",
                tr(
                    "Two shared group losses across 24 settings, none added",
                    "24 种设置均无新增误报且共同损失至少两组",
                ),
                f" {r['two_shared']:,}</p>",
            ]
        if "comparison" in r:
            cmp = r["comparison"]
            title = tr("One list for both services", "同一张清单对两种服务的影响")
            html += [
                "<h3>",
                title,
                "</h3><p>",
                escape(" / ".join(cmp["services"])),
                " · ",
                tr("Intact", "原检出"),
                " ",
                " / ".join(map(str, cmp["intact"])),
                "</p>",
                table(
                    [
                        tr("Both services", "约束对象为双方"),
                        tr("Feasible", "可行清单"),
                        tr("Largest shared lower bound", "双方都能达到的最大净损失"),
                        tr("Detection gap, first minus second", "检出差，前者减后者"),
                    ],
                    [
                        [
                            x,
                            f"{v['feasible']:,}",
                            v["max_common"],
                            " … ".join(map(str, v["first_minus_last"])),
                        ]
                        for x, v in zip(
                            [
                                tr("Ranks only", "只保排名"),
                                tr("False alerts fixed", "误报不变"),
                                tr("No new false alerts", "无新增误报"),
                            ],
                            cmp["conditions"].values(),
                        )
                    ],
                ),
                '<p><a href="',
                panel,
                '/comparison.json">',
                tr("Paired examples and lost IDs", "双方的清单与损失事件"),
                "</a></p>",
            ]
        html += ["<h3>", tr("Inspect a list", "检查一张清单"), "</h3>"]
        keys = [
            ("shortest", tr("Shortest loss of two", "净少报两场的最短清单")),
            ("same_size_score", tr("Worst Brier at that length", "相同份数下最坏 Brier")),
            ("score", tr("Worst Brier at full budget", "完整预算最坏 Brier")),
            ("fixed_0", tr("Most missed · same false alerts", "最多净少报 · 误报不变")),
            ("no_new_0", tr("Most missed · no additions", "最多净少报 · 无新增误报")),
            ("shared", tr("Shared groups", "共同损失组")),
            ("replay", tr("Selected files", "指定清单")),
        ]
        for key, label in keys:
            if key not in b:
                continue
            z = b[key]
            html += [
                "<details><summary>",
                label,
                " · ",
                str(n),
                " → ",
                str(z["timely"][0]),
                "</summary>",
            ]
            for caption, value in [
                (tr("File IDs", "缺报编号"), " ".join(map(str, z["files"]))),
                (tr("Lost events (UTC)", "失去及时检出"), " / ".join(z["lost"][0])),
                (tr("Gained events (UTC)", "新增及时检出"), " / ".join(z["gained"][0])),
                (
                    tr("Same lost groups at all settings", "跨设置共同损失组"),
                    " / ".join(z["common"]),
                ),
                (
                    tr("False targets changed / added", "误报位置变化 / 新增"),
                    f"{z['changed'][0]} / {z['added'][0]}",
                ),
                (
                    tr("Ranks preserved", "排名保持"),
                    tr("Yes", "是") if z["ranks_preserved"] else tr("No", "否"),
                ),
                ("Δ Brier × 1,000", f"{z['delta_brier_x1000']:+.6f}"),
            ]:
                html += ["<p>", caption, " <code>", escape(value or "—"), "</code></p>"]
            html += ["</details>"]
        html += [
            "<details><summary>",
            tr("Protected rosters and intact Brier × 1,000", "候选组与完整档案 Brier × 1,000"),
            "</summary>",
        ]
        for row in r["rosters"]:
            html += [
                "<p>",
                " · ".join(f"{m} {b['intact']['brier_x1000'][m]:.5f}" for m in row),
                "</p>",
            ]
        html += ["</details><nav>"]
        links = [
            ("cases.csv", "Cases", "清单"),
            ("events.csv", "Events", "逐场变化"),
            ("false.csv", "False alerts", "误报"),
            ("fallback.csv", "Backups", "回退链"),
            ("report.json", "JSON", "JSON"),
        ]
        if fixed:
            links.append(("by_size.csv", "By length", "分份数"))
        for path, en, zh in links:
            html += [f'<a href="{panel}/{path}">', tr(en, zh), "</a>"]
        html += ["</nav></section>"]
    return "".join(
        html
        + [
            '<footer><a href="validation.json">',
            tr("Validation record and settings", "验证记录与设置"),
            "</a></footer></main></body></html>",
        ]
    )
