"""Plot the five registered paired contrasts from intervention-results.json.

Requires Matplotlib and a Chinese sans-serif font such as Noto Sans CJK SC.
Usage: python plot_effects.py intervention-results.json -o figures/paired_root_effects.png
"""

import argparse
import json
from math import isclose
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.ticker import FuncFormatter


COMPARISONS = [
    ("G0-G4", "普通审计至完整证据"),
    ("G0-G1", "增加证据位置"),
    ("G1-G2", "增加片段或属性"),
    ("G2-G3", "增加核对目标"),
    ("G3-G4", "增加验证观测"),
]


def signed(value):
    return f"{value:+.1f}".replace("-", "−")


def plot(input_path, output_path):
    data = json.loads(input_path.read_text(encoding="utf-8"))
    if data["primary_metric"] != "strict_root" or data["interim"]:
        raise ValueError("Use the complete primary strict_root results.")
    fonts = ["Noto Sans CJK SC", "Microsoft YaHei", "PingFang SC", "Source Han Sans SC", "WenQuanYi Zen Hei"]
    font = font_manager.findfont(font_manager.FontProperties(family=fonts), fallback_to_default=False)
    plt.rcParams.update({"font.family": font_manager.FontProperties(fname=font).get_name(), "font.size": 11})
    fig = plt.figure(figsize=(12, 5.6), facecolor="white")
    label_ax, effect_ax, table_ax = [
        fig.add_axes([left, .23, width, .57]) for left, width in [(0.045, .205), (.25, .37), (.653, .302)]
    ]
    for ax in (label_ax, effect_ax, table_ax):
        ax.set_ylim(-.53, 4.54)
        ax.set_yticks([])
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0)
    for ax in (label_ax, table_ax):
        ax.set_xlim(0, 1)
        ax.set_xticks([])
    ink, secondary, accent = "#20313F", "#495B68", "#006E69"
    eligible = data["primary"]["paired"]["G0-G4"]["strict_root"]["eligible"]
    fig.text(.045, .94, "证据干预对有据根因命中率的影响", fontsize=22, color=ink, weight="bold")
    fig.text(.045, .874, f"{eligible} 道已确认缺陷 · 每项比较仅纳入前后两组均可判定的任务", color=secondary)
    fig.text(.045, .808, "证据条件", color=secondary, fontsize=10)
    fig.text(.435, .808, "命中率配对差（百分点）", ha="center", color=secondary, fontsize=10)
    columns = [.26, .63, .825, 1.]
    for x, heading in zip(columns, ["差值 [95% 区间]", "题数", "转入", "转出"]):
        table_ax.text(x, 1.017, heading, transform=table_ax.transAxes, ha="center", color=secondary, fontsize=10)
    effect_ax.set_xlim(-50, 50)
    effect_ax.set_xticks([-40, -20, 0, 20, 40])
    effect_ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:+.0f}".replace("-", "−") if v else "0"))
    effect_ax.tick_params(axis="x", colors=secondary, labelsize=9)
    effect_ax.grid(axis="x", color="#E1E6E8", linewidth=.8)
    effect_ax.axvline(0, color="#899AA2", lw=1.2)
    for index, (pair, caption) in enumerate(COMPARISONS):
        m = data["primary"]["paired"][pair]["strict_root"]
        up, down, n = m["right_only"], m["left_only"], m["scored"]
        delta = m["right_minus_left"] * 100
        low, high = (v * 100 for v in m["paired_bootstrap_95_interval"])
        if not isclose((up-down)/n * 100, delta, abs_tol=1e-8):
            raise ValueError(f"Inconsistent paired counts for {pair}")
        y = 4-index
        highlight = index == 0
        color = accent if highlight else ink
        weight = "bold" if highlight else "normal"
        label_ax.text(0, y+.076, pair.replace("-", " → "), ha="left", va="center",
                      color=color, fontsize=13.5, weight=weight)
        label_ax.text(0, y-.225, caption, color=secondary, ha="left", va="center", fontsize=9)
        effect_ax.errorbar(delta, y, xerr=[[delta-low], [high-delta]], fmt="D" if highlight else "o",
                           color=color, capsize=4, elinewidth=1.8, capthick=1.4, markersize=6.5, zorder=3)
        numbers = [f"{signed(delta)} [{signed(low)}, {signed(high)}]", str(n), str(up), str(down)]
        for x, value in zip(columns, numbers):
            table_ax.text(x, y, value, ha="center", va="center", color=color, fontsize=11, weight=weight)
    reps = data["inference"]["paired_bootstrap_replicates"]
    fig.text(.045, .116, f"横线表示按任务成对重采样 {reps:,} 次得到的逐项 95% 百分位区间。正值表示后一组命中率更高。", fontsize=10, color=secondary)
    fig.text(.045, .069, "转入指同一道题由漏检转为命中，转出指由命中转为漏检。", fontsize=10, color=secondary)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=200, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("-o", "--output", type=Path,
                        default=Path(__file__).resolve().parents[1] / "figures/paired_root_effects.png")
    args = parser.parse_args()
    plot(args.results, args.output)
