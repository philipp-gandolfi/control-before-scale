# GI-WP-2026-02_model_v2.0.py
# Model calculations, tables and figures for Gandolfi Insight Working Paper 2026/02:
# "Human Approvals as a Design Variable: A Design Science Method for Measuring and Raising
# the Automation Ceiling of Business Processes" (Version 2.0, December 2026).
#
# Paper:    https://doi.org/10.5281/zenodo.24870580
# Software: https://doi.org/10.5281/zenodo.24870582
# Author:   Philipp Gandolfi, Gandolfi Insight, Basel, Switzerland (ORCID 0009-0001-6326-384X)
# License:  Apache License 2.0 (see LICENSE.txt). Figures and tables: CC BY 4.0.
#
# Requirements: Python 3.10 or later, NumPy and Matplotlib. The figures use the Inter typeface
# (SIL Open Font License 1.1) when it is installed or passed with --font-dir, and DejaVu Sans
# otherwise. All inputs are fixed constants. The script uses no random numbers and no network.
#
# Usage:
#   python GI-WP-2026-02_model_v2.0.py --lang EN --output output/EN            # SVG, PNG and CSV
#   python GI-WP-2026-02_model_v2.0.py --lang DE --output output/DE
#   python GI-WP-2026-02_model_v2.0.py --lang EN --print --output print/EN    # PDF for the paper
#
# The screen versions (SVG and PNG) carry the assertion title and the evidence class in the
# image. The print versions (PDF) leave both out because the paper sets them in the caption.

"""Generate the approval-ceiling figures, the model tables and the checks of Working Paper 2026/02."""

import argparse
import csv
import math
import os
from pathlib import Path
from statistics import NormalDist
from textwrap import fill

os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyArrowPatch, Polygon, Rectangle
from matplotlib.ticker import FuncFormatter
import numpy as np


LANG = "EN"
PRINT = False
PREFIX = "GI-WP-2026-02"
WIDTH = 6.25            # inches: about 160 mm in print, 1600 px at 256 dpi on screen
DPI = 256
OCHRE, BROWN, GRAY = "#C98400", "#7F4800", "#56616A"
LINE, GRID, TEXT = "#B8C0C6", "#D6DCE0", "#1B252A"
ACCENT, TINT, WHITE = "#F2A71B", "#FDF3E1", "#FFFFFF"

N = 8
DEMO_P = 0.10
LOCAL_TARGET, NETWORK_TARGET = 0.84, 0.95
PI, REVIEW_COST, LOSS, DETECTION = 0.02, 25.0, 1500.0, 0.9
SEPARABILITIES = (1.5, 2.0, 3.0)
SLOPE = REVIEW_COST * (1 - PI) / (PI * (DETECTION * LOSS - REVIEW_COST))
BREAK_EVEN_D = REVIEW_COST / LOSS
NORMAL = NormalDist()
STEPS = (
    ("Order intake", "Auftragseingang", "A"),
    ("Rate", "Frachtrate", "A"),
    ("Carrier booking", "Frachtbuchung", "A"),
    ("Documents", "Dokumente", "M"),
    ("Status", "Status", "A"),
    ("Customs data", "Zolldaten", "U"),
    ("Invoice", "Rechnung", "M"),
    ("Cost reconciliation", "Kostenabgleich", "A"),
)
ASSET_NAMES = {
    "Abb01": "Freigabegrenze", "Abb02": "Nachweis", "Abb03": "ROC",
    "Abb04": "Methode", "Abb05": "Zielpfad", "Abb06": "Kostenkurven",
    "Tab05": "Fallgrenzen", "Tab06": "Pruefschwelle", "Tab07": "Uebertragung",
}


def tr(english, german):
    return german if LANG == "DE" else english


def number(value, digits=0):
    formatted = f"{value:.{digits}f}"
    return formatted.replace(".", ",") if LANG == "DE" else formatted


def money(value, digits=2):
    """Currency amounts: 1,500.00 in English and 1'500.00 in Swiss German."""
    formatted = f"{value:,.{digits}f}"
    return formatted.replace(",", "'") if LANG == "DE" else formatted


def percent(value, digits=0):
    return number(100 * value, digits) + tr("%", " %")


def ceiling(steps, load):
    return 1 - load / steps


def cost(fpr, tpr):
    return REVIEW_COST * trigger(fpr, tpr) + LOSS * PI * (1 - DETECTION * tpr)


def trigger(fpr, tpr):
    return PI * tpr + (1 - PI) * fpr


def normal_cdf(z):
    # erfc preserves precision in the lower tail. Arrays use deterministic evaluation.
    return 0.5 * math.erfc(-z / math.sqrt(2))


def optimum(separability):
    z = -(math.log(SLOPE) + separability**2 / 2) / separability
    fpr, tpr = normal_cdf(z), normal_cdf(separability + z)
    probability = trigger(fpr, tpr)
    return (
        fpr, tpr, probability, cost(fpr, tpr),
        ceiling(N, probability), ceiling(N, 1 + probability),
        N * (1 - NETWORK_TARGET) - probability,
    )


def roc(separability):
    # Include both operating extremes and the closed-form operating point.
    z_star = -(math.log(SLOPE) + separability**2 / 2) / separability
    z = np.sort(np.append(np.linspace(-8, 8, 801), z_star))
    fpr = np.fromiter((normal_cdf(v) for v in z), dtype=float, count=len(z))
    tpr = np.fromiter((normal_cdf(v + separability) for v in z), dtype=float, count=len(z))
    return np.r_[0.0, fpr, 1.0], np.r_[0.0, tpr, 1.0]


def grid_check():
    fpr = np.linspace(0.0, 1.0, 10_001)
    z = [NORMAL.inv_cdf(v) for v in fpr[1:-1]]
    for separability in SEPARABILITIES:
        tpr = np.r_[0.0, [normal_cdf(v + separability) for v in z], 1.0]
        k = cost(fpr, tpr)
        j = int(np.argmin(k))
        fpr_star, _, _, best, *_ = optimum(separability)
        dx = abs(fpr[j] - fpr_star)
        dk = k[j] - best
        assert dx < 0.002 and -1e-10 <= dk < 0.002
        yield (separability, fpr[j], dx, dk)


def name(key):
    return f"{PREFIX}_{key}_{ASSET_NAMES[key]}"


def write_csv(out, filename, headers, rows):
    with (out / filename).open("x", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(headers)
        writer.writerows(rows)


def plot_data(out, key, headers, rows):
    """Keep numeric data files independent of the language used to draw labels."""
    if not PRINT:
        write_csv(out, f"{name(key)}_Daten.csv", headers, rows)


def tab5(out):
    scenarios = (
        (tr("Exports, fixed", "Exporte, fest"), tr("Invoice fixed", "Rechnung fest"), 1.0),
        (tr("Imports, fixed", "Importe, fest"), tr("Invoice and customs fixed", "Rechnung und Zoll fest"), 2.0),
        (tr("Exports, conditional", "Exporte, bedingt"), tr("Invoice conditional", "Rechnung bedingt"), DEMO_P),
        (tr("Imports, conditional", "Importe, bedingt"),
         tr("Customs fixed, invoice conditional", "Zoll fest, Rechnung bedingt"), 1 + DEMO_P),
    )
    yes, no = tr("Yes", "Ja"), tr("No", "Nein")
    rows = []
    for scenario, approvals, load in scenarios:
        limit = ceiling(N, load)
        rows.append((scenario, approvals, number(load, 2), number(100 * limit, 2),
                     yes if limit >= LOCAL_TARGET else no,
                     yes if limit >= NETWORK_TARGET else no, tr("MODEL", "MODELL")))
    headers = (tr("Scenario", "Szenario"), tr("Approvals", "Freigaben"),
               tr("Approval load (steps per case)", "Freigabelast (Schritte je Fall)"),
               tr("Ceiling (%)", "Grenze (%)"),
               tr(f"Permits {percent(LOCAL_TARGET)}?", f"Lässt {percent(LOCAL_TARGET)} zu?"),
               tr(f"Permits {percent(NETWORK_TARGET)}?", f"Lässt {percent(NETWORK_TARGET)} zu?"),
               tr("Evidence", "Evidenz"))
    if not PRINT:
        write_csv(out, f"{name('Tab05')}_{LANG}.csv", headers, rows)
    return headers, rows


def tab6(out):
    rows = []
    for separability in SEPARABILITIES:
        fpr, tpr, p, k, exports, imports, max_share = optimum(separability)
        rows.append((number(separability, 1), number(fpr, 4), number(tpr, 4), number(p, 4),
                     money(k, 2), number(100 * exports, 2), number(100 * imports, 2),
                     number(100 * max_share, 1)))
    headers = ("d′", "FPR*", "TPR*", "p*", tr("K* (USD per case)", "K* (USD je Fall)"),
               tr("Ceiling exports (%)", "Grenze Exporte (%)"), tr("Ceiling imports (%)", "Grenze Importe (%)"),
               tr("Max import share for 95% (%)", "Max. Importanteil für 95 % (%)"))
    if not PRINT:
        write_csv(out, f"{name('Tab06')}_{LANG}.csv", headers, rows)
    return headers, rows


def tab7(out):
    scenarios = (
        (tr("Accounts payable", "Kreditorenrechnungen"), 6, 1.0,
         tr("R invoice fixed; G payment fixed", "R Rechnung fest; G Zahlung fest"),
         0.15, tr("Invoice conditional", "Rechnung bedingt")),
        (tr("Motor insurance claims", "Motorfahrzeugschäden"), 7, 0.08,
         tr("R settlement fixed; G coverage denial review", "R Regulierung fest; G Prüfung Deckungsablehnung"),
         0.20, tr("Settlement above authority limit", "Regulierung über Kompetenzgrenze")),
    )
    rows = []
    for domain, steps, retained, before, p, change in scenarios:
        g_rate = f"G p = {number(retained, 2)}"
        rows.append((domain, steps, f"{before} ({g_rate})", number(100 * ceiling(steps, 1 + retained), 2),
                     f"{change}, p = {number(p, 2)}", number(100 * ceiling(steps, p + retained), 2),
                     tr("MODEL", "MODELL")))
    headers = (tr("Domain", "Bereich"), "N", tr("Approvals before", "Freigaben vorher"),
               tr("Ceiling before (%)", "Grenze vorher (%)"), tr("Change", "Änderung"),
               tr("Ceiling after (%)", "Grenze nachher (%)"), tr("Evidence", "Evidenz"))
    if not PRINT:
        write_csv(out, f"{name('Tab07')}_{LANG}.csv", headers, rows)
    return headers, rows


def canvas(height, title, evidence, margins=None):
    fig, ax = plt.subplots(figsize=(WIDTH, height))
    if margins:
        fig.subplots_adjust(**margins)
    if not PRINT:
        fig.text(0.045, 0.962, fill(title, 80), size=9, weight="bold", va="top", color=TEXT)
        fig.text(0.045, 0.027, evidence, size=8, color=TEXT)
    return fig, ax


def grid(ax, axis):
    ax.set_axisbelow(True)
    ax.grid(axis=axis, color=GRID, linewidth=0.6)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)


def export(out, key, fig, title, alt):
    stem = f"{name(key)}_{LANG}"
    if PRINT:
        metadata = {"Title": title, "Subject": alt, "Author": "Philipp Gandolfi",
                    "Creator": "GI-WP-2026-02_model_v2.0.py", "CreationDate": None}
        with (out / f"{stem}.pdf").open("xb") as handle:
            fig.savefig(handle, format="pdf", bbox_inches="tight", pad_inches=0.04, metadata=metadata)
    else:
        with (out / f"{stem}.svg").open("xb") as handle:
            fig.savefig(handle, format="svg", metadata={"Title": title, "Description": alt, "Date": None})
        with (out / f"{stem}.png").open("xb") as handle:
            fig.savefig(handle, dpi=DPI, format="png", metadata={"Title": title, "Description": alt})
    plt.close(fig)


def truncated_marker(ax):
    ax.plot([0], [0], ls="none", marker=[(-1, -0.5), (1, 0.5)],
            markersize=10, markeredgewidth=1.2, color=TEXT,
            transform=ax.transAxes, clip_on=False)


def fig1(out):
    title = tr("A conditional invoice approval lifts the export ceiling above 95% and the import ceiling above 84%.",
               "Eine bedingte Rechnungsfreigabe hebt die Exportgrenze über 95 % und die Importgrenze über 84 %.")
    evidence = tr("MODEL (ceilings) · PROPOSAL (targets)", "MODELL (Grenzen) · VORSCHLAG (Ziele)")
    fig, ax = canvas(3.15, title, evidence, dict(left=0.24, right=0.96, bottom=0.24, top=0.76))
    grid(ax, "x")
    ax.set(xlim=(50, 100), ylim=(-0.38, 1.58), yticks=[0, 1],
           yticklabels=[tr("Imports\n(customs fixed)", "Import\n(Zoll fest)"), tr("Exports", "Export")],
           xlabel=tr("Automation ceiling (%) · axis starts at 50%", "Automatisierungsgrenze (%) · Achse beginnt bei 50 %"))
    ax.set_xticks(range(50, 101, 10))
    truncated_marker(ax)
    for target, label, alignment, offset in (
        (LOCAL_TARGET, tr("Day 120\nGeneral cargo", "Tag 120\nStückgut"), "right", -4),
        (NETWORK_TARGET, tr("Day 365\nNetwork", "Tag 365\nNetzwerk"), "left", 4),
    ):
        ax.axvline(100 * target, color=LINE, linestyle="--", lw=1.4)
        ax.annotate(f"{percent(target)}\n{label}", (100 * target, 1.57), (offset, 0),
                    textcoords="offset points", ha=alignment, va="top", color=TEXT, fontsize=8)
    data = []
    for y, base, flow in [(0, 1, "imports"), (1, 0, "exports")]:
        fixed, conditional = ceiling(N, base + 1), ceiling(N, base + DEMO_P)
        ax.hlines(y, 100 * fixed, 100 * conditional, color=LINE, linewidth=2)
        ax.scatter(100 * fixed, y, color=GRAY, marker="s", zorder=3, s=32)
        ax.scatter(100 * conditional, y, color=OCHRE, marker="o", zorder=3, s=35)
        for v, offset, ha in [(fixed, -5, "right"), (conditional, -2, "right")]:
            ax.annotate(percent(v, 2), (100 * v, y), (offset, -8),
                        textcoords="offset points", ha=ha, va="top", color=TEXT, zorder=4,
                        bbox=dict(boxstyle="square,pad=0.12", facecolor=WHITE, edgecolor="none"))
        data.append((flow, N, base, 1, DEMO_P, fixed, conditional, LOCAL_TARGET, NETWORK_TARGET))
    ax.scatter([], [], color=GRAY, marker="s", label=tr("Invoice approval fixed", "Rechnungsfreigabe fest"))
    ax.scatter([], [], color=OCHRE, marker="o",
               label=f"{tr('Conditional', 'Bedingt')}, p = {number(DEMO_P, 2)}")
    ax.legend(loc="upper left", bbox_to_anchor=(-0.03, 1.10), frameon=False, borderaxespad=0)
    plot_data(out, "Abb01", ("flow", "N", "fixed_customs", "invoice_fixed_p", "invoice_conditional_p",
                              "fixed_ceiling", "conditional_ceiling", "general_cargo_target", "network_target"), data)
    export(out, "Abb01", fig, title,
           tr("The export ceiling rises from 87.50% to 98.75%, and the import ceiling rises from 75.00% to 86.25%. "
              "Dashed markers show the day-120 general cargo target of 84% and the day-365 network target of 95%.",
              "Die Exportgrenze steigt von 87,50 % auf 98,75 % und die Importgrenze von 75,00 % auf 86,25 %. "
              "Gestrichelte Markierungen zeigen das Stückgutziel von 84 % für Tag 120 und das Netzwerkziel von 95 % für Tag 365."))


def fig2(out):
    title = tr("Missing evidence counts against the rate, never for it.",
               "Fehlende Nachweise können die Quote nur senken.")
    fig, ax = canvas(2.38, title, tr("MODEL · One illustrative case", "MODELL · Ein Fallbeispiel"),
                     dict(left=0.05, right=0.96, bottom=0.18, top=0.80))
    ax.set(xlim=(0, N), ylim=(0, 1))
    ax.axis("off")
    split_german = {
        "Auftragseingang": "Auftrags-\neingang",
        "Frachtbuchung": "Fracht-\nbuchung",
        "Kostenabgleich": "Kosten-\nabgleich",
    }
    for j, (en, de, cls) in enumerate(STEPS):
        face = {"A": ACCENT, "M": GRAY, "U": WHITE}[cls]
        ax.add_patch(Rectangle((j + 0.035, 0.50), 0.93, 0.40, facecolor=face, edgecolor=LINE, lw=1))
        ax.text(j + 0.5, 0.70, "U ?" if cls == "U" else cls, weight="bold", ha="center", va="center",
                color=WHITE if cls == "M" else TEXT)
        label = tr(fill(en, 13, break_long_words=False), split_german.get(de, de))
        ax.text(j + 0.5, 0.44, label, ha="center", va="top")
    count_a = sum(cls == "A" for _, _, cls in STEPS)
    ax.text(0.04, 0.08, f"a = {count_a}/{N} = {percent(count_a / N, 1)}", weight="bold", size=9)
    ax.text(N - 0.04, 0.08, tr("A  Touchless     M  Manual     U  Evidence missing",
                              "A  Belegt ohne Handarbeit     M  Handarbeit     U  Nachweis fehlt"), ha="right")
    plot_data(out, "Abb02", ("step", "step_EN", "step_DE", "class"),
              ((j, en, de, cls) for j, (en, de, cls) in enumerate(STEPS, start=1)))
    export(out, "Abb02", fig, title,
           tr("An eight-step process band shows A on order intake, rate, carrier booking, status and cost reconciliation. "
              "Documents and invoice are M, and customs data is U, so the measured rate is 5/8, or 62.5%.",
              "Ein Band mit acht Schritten zeigt A bei Auftragseingang, Frachtrate, Frachtbuchung, Status und Kostenabgleich. "
              "Dokumente und Rechnung sind M, Zolldaten sind U, die gemessene Quote beträgt deshalb 5/8 oder 62,5 %."))


def fig3(out):
    title = tr("The cost-optimal approval threshold sits where the ROC curve is as steep as the cost ratio.",
               "Am Kostenoptimum entspricht die Steigung der ROC-Kurve dem Kostenverhältnis.")
    fig, ax = canvas(4.12, title, tr("MODEL · Illustrative screening model", "MODELL · Illustratives Prüfmodell"),
                     dict(left=0.13, right=0.67, bottom=0.20, top=0.83))
    sep = 2.0
    fpr, tpr = roc(sep)
    x, y, *_ = optimum(sep)
    xx = np.array([0.0, min(1.0, x + (1 - y) / SLOPE)])
    ax.plot([0, 1], [0, 1], color=GRID, lw=1)
    ax.plot(fpr, tpr, color=OCHRE, lw=2)
    ax.plot(xx, y + SLOPE * (xx - x), color=BROWN, lw=1.25, ls="--")
    ax.scatter([0, 1], [0, 1], color=GRAY, marker="s", s=22, clip_on=False, zorder=3)
    ax.scatter(x, y, color=BROWN, marker="D", s=28, zorder=4)
    ax.set(xlim=(0, 1), ylim=(0, 1), aspect="equal",
           xlabel=tr("False positive rate", "Falsch-positiv-Rate"),
           ylabel=tr("True positive rate", "Richtig-positiv-Rate"))
    ax.set_xticks(np.linspace(0, 1, 6))
    ax.set_yticks(np.linspace(0, 1, 6))
    axis_format = FuncFormatter(lambda v, _: number(v, 1))
    ax.xaxis.set_major_formatter(axis_format)
    ax.yaxis.set_major_formatter(axis_format)
    grid(ax, "both")
    ax.annotate(tr("Review none", "Kein Fall"), (0, 0), (10, 0.2), textcoords="offset points", va="bottom")
    ax.annotate(tr("Review every case", "Alle Fälle"), (1, 1), (8, -1), textcoords="offset points", va="top")
    fig.text(0.70, 0.63, f"ROC   d′ = {number(sep, 1)}", color=TEXT)
    fig.text(0.70, 0.53, f"{tr('Isocost slope', 'Isokostensteigung')}\nS* = {number(SLOPE, 4)}", color=TEXT)
    fig.text(0.70, 0.35, f"{tr('Operating point', 'Arbeitspunkt')}\n"
             f"FPR* = {number(x, 3)}\nTPR* = {number(y, 3)}", color=TEXT)
    plot_data(out, "Abb03", ("fpr", "tpr", "d_prime", "optimal_fpr", "optimal_tpr", "slope"),
              ((v, r, sep, x, y, SLOPE) for v, r in zip(fpr, tpr)))
    export(out, "Abb03", fig, title,
           tr("The marked optimum is at a false positive rate of approximately 0.168 and a true positive rate of 0.851, "
              "with an isocost slope of 0.9245. Reviewing none and reviewing every case are marked at (0, 0) and (1, 1).",
              "Das markierte Optimum liegt bei einer Rate falsch positiver Fälle von rund 0,168 und einer Rate richtig "
              "positiver Fälle von 0,851, bei einer Steigung der Isokostenlinie von 0,9245. Keine Prüfung und Prüfung "
              "jedes Falls sind bei (0, 0) und (1, 1) markiert."))


def fig4(out):
    title = tr("The method fixes the ceiling before the target and decides once.",
               "Die Methode setzt die Obergrenze vor dem Ziel und entscheidet einmal.")
    fig, ax = canvas(4.26, title, tr("PROPOSAL · Method and decision rights", "VORSCHLAG · Methode und Entscheidungsrechte"),
                     dict(left=0.05, right=0.97, bottom=0.11, top=0.87))
    ax.set(xlim=(0, 1), ylim=(0, 1))
    ax.axis("off")
    phases = [
        (0.92, "Measure", "Messen", "Fixed scope, evidence, baseline", "Fester Umfang, Nachweise, Ausgangswert",
         "Governing body approves", "Oberstes Organ genehmigt"),
        (0.72, "Bound", "Begrenzen", "Approval map and ceiling", "Freigabekarte und Obergrenze",
         "Process owner maps", "Prozessverantwortliche ordnen zu"),
        (0.52, "Design", "Gestalten", "Approval types, thresholds, updated ceiling", "Freigabetypen, Schwellen, neue Obergrenze",
         "Control owners decide", "Kontrollverantwortliche entscheiden"),
        (0.08, "Decide", "Entscheiden", "Registered rule, then scale, narrow or stop", "Vorab festlegen, dann ausweiten, eingrenzen oder stoppen",
         "Governing body decides", "Oberstes Organ entscheidet"),
    ]

    def arrow(a, b, connection="arc3"):
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", color=GRAY, lw=1.1,
                                     connectionstyle=connection, mutation_scale=9, shrinkA=0, shrinkB=0))

    for y, en, de, out_en, out_de, who_en, who_de in phases:
        ax.add_patch(Rectangle((0.03, y - 0.075), 0.59, 0.15, facecolor=TINT, edgecolor=LINE, lw=1))
        ax.text(0.325, y + 0.036, tr(en, de), ha="center", va="center", weight="bold", size=9)
        ax.text(0.325, y - 0.006, tr(out_en, out_de), ha="center", va="center")
        ax.text(0.325, y - 0.045, tr(who_en, who_de), ha="center", va="center")
    diamond = [(0.15, 0.30), (0.325, 0.38), (0.50, 0.30), (0.325, 0.22)]
    ax.add_patch(Polygon(diamond, closed=True, facecolor=WHITE, edgecolor=GRAY, lw=1))
    ax.text(0.325, 0.30, tr("Target ≤ ceiling?", "Ziel ≤ Obergrenze?"), ha="center", va="center")
    ax.add_patch(Rectangle((0.67, 0.23), 0.32, 0.14, facecolor=WHITE, edgecolor=LINE, lw=1))
    ax.text(0.83, 0.30, tr("Redesign or revise target\nGoverning body confirms",
                           "Neu gestalten oder Ziel ändern\nOberstes Organ bestätigt"), ha="center", va="center")
    for start, end in [(0.845, 0.795), (0.645, 0.595), (0.445, 0.38), (0.22, 0.155)]:
        arrow((0.325, start), (0.325, end))
    arrow((0.50, 0.30), (0.67, 0.30))
    arrow((0.82, 0.37), (0.62, 0.52), "angle,angleA=90,angleB=0,rad=5")
    ax.text(0.37, 0.183, tr("Yes", "Ja"), ha="left", va="center")
    ax.text(0.585, 0.325, tr("No", "Nein"), ha="center", va="center")
    plot_data(out, "Abb04", ("phase", "output", "responsibility", "next_condition_en"),
              ((en, o, w, condition) for (_, en, _, o, _, w, _), condition in zip(
                  phases, ("Scope approved", "Ceiling made visible", "Target at or below ceiling",
                           "Registered decision point"))))
    export(out, "Abb04", fig, title,
           tr("Measure, Bound and Design lead to a comparison of the target with the ceiling. An admissible target "
              "goes to Decide, while an infeasible one sends the governing body back to a revision.",
              "Messen, Begrenzen und Gestalten führen zum Vergleich des Ziels mit der Obergrenze. Ein zulässiges Ziel "
              "geht zum Entscheiden, ein unzulässiges schickt das oberste Organ zurück zur Überarbeitung."))


def fig5(out):
    title = tr("A staged pilot buys information before scale: a baseline, two milestones without a verdict, one decision.",
               "Ein gestufter Pilot kauft Information vor der Ausweitung: Ausgangswert, zwei Meilensteine ohne Entscheid, ein Entscheid.")
    fig, ax = canvas(3.46, title, tr("PROPOSAL · Target path, not measured progress", "VORSCHLAG · Zielpfad, kein gemessener Fortschritt"),
                     dict(left=0.06, right=0.98, bottom=0.17, top=0.80))
    ax.set(xlim=(-1.15, 5.32), ylim=(-0.55, 3.38))
    ax.axis("off")
    events = [
        (0, None, None, None, "Pilot starts", "Pilotbeginn"),
        (20, None, None, None, "Baseline\nestablished", "Ausgangswert\nbestimmen"),
        (60, 0.40, 0.55, None, "Milestone", "Meilenstein"),
        (90, 0.55, 0.72, None, "Milestone", "Meilenstein"),
        (120, 0.68, 0.84, None, "Go / no-go", "Go / No-Go"),
        (365, None, None, 0.95, "Scale target", "Ziel\nAusweitung"),
    ]
    ax.hlines(2.45, 0, 5, color=LINE, lw=1.4)
    names = (
        (1.53, OCHRE, "o", tr("Pilot branch", "Pilotfiliale")),
        (0.94, BROWN, "s", tr("General cargo", "Stückgut")),
        (0.35, GRAY, "^", tr("Network", "Netzwerk")),
    )
    for y, color, marker, label in names:
        ax.scatter(-1.04, y, s=21, marker=marker, color=color)
        ax.text(-0.90, y, label, va="center")
    for j, (day, pilot, cargo, network, event_en, event_de) in enumerate(events):
        color = BROWN if day == 120 else GRAY
        ax.scatter(j, 2.45, marker="D" if day == 120 else "o", s=24, color=color, zorder=3)
        ax.text(j, 2.69, f"{tr('Day', 'Tag')} {day}", ha="center", va="bottom", weight="bold")
        ax.text(j, 2.22, tr(event_en, event_de), ha="center", va="top")
        for (y, series_color, marker, _), value in zip(names, [pilot, cargo, network]):
            if value is not None:
                ax.scatter(j - 0.23, y, color=series_color, marker=marker, s=18)
                approx = "≈ " if day in (60, 90) else ""
                ax.text(j - 0.13, y, approx + percent(value), va="center")
    ax.text(5.25, -0.37, tr("Spacing shows sequence", "Abstände zeigen die Reihenfolge"), ha="right")
    plot_data(out, "Abb05", ("day", "pilot_branch_target", "general_cargo_target", "network_target",
                              "event_EN", "event_DE"),
              ((day, pilot, cargo, net, en.replace("\n", " "), de.replace("\n", " "))
               for day, pilot, cargo, net, en, de in events))
    export(out, "Abb05", fig, title,
           tr("The timeline begins at day 0 and leaves the baseline open to day 20. It lists about 40% and 55% at day 60, "
              "about 55% and 72% at day 90, 68% and 84% at the day-120 decision, and 95% for the network at day 365.",
              "Die Zeitachse beginnt an Tag 0 und lässt den Ausgangswert bis Tag 20 offen. Sie nennt rund 40 % und 55 % "
              "an Tag 60, rund 55 % und 72 % an Tag 90, 68 % und 84 % beim Entscheid an Tag 120 und 95 % für das "
              "Netzwerk an Tag 365."))


def fig6(out):
    title = tr("In this example, a more separating model moves the cost minimum to a higher ceiling and a lower cost.",
               "In diesem Beispiel verschiebt höhere Trennschärfe das Kostenminimum zu einer höheren Grenze und tieferen Kosten.")
    fig, ax = canvas(4.10, title, tr("MODEL · Three assumed separabilities", "MODELL · Drei angenommene Trennschärfen"),
                     dict(left=0.14, right=0.96, bottom=0.23, top=0.80))
    rows = []
    for sep, color, linestyle, marker in zip(SEPARABILITIES, [GRAY, BROWN, OCHRE], [":", "--", "-"], ["^", "D", "o"]):
        fpr, tpr = roc(sep)
        limits, costs = ceiling(N, trigger(fpr, tpr)), cost(fpr, tpr)
        _, _, _, k, exports, *_ = optimum(sep)
        ax.plot(100 * limits, costs, color=color, ls=linestyle, linewidth=1.6,
                label=f"d′ = {number(sep, 1)}   {percent(exports, 2)} · USD {money(k, 2)}")
        ax.scatter(100 * exports, k, color=color, marker=marker, s=34, zorder=4)
        rows.extend((sep, a, b, cost_, limit, k, exports)
                    for a, b, cost_, limit in zip(fpr, tpr, costs, limits))
    fixed = ceiling(N, 1)
    ax.scatter(100 * fixed, cost(1, 1), color=GRAY, marker="s", s=35, zorder=4, clip_on=False)
    ax.annotate(tr("Fixed approval · USD ", "Feste Freigabe · USD ") + money(cost(1, 1), 2),
                (100 * fixed, cost(1, 1)), (8, 4), textcoords="offset points")
    ax.set(xlim=(100 * fixed, 100), ylim=(0, 33),
           xlabel=tr("Export automation ceiling (%) · truncated axis", "Exportgrenze (%) · verkürzte Achse"),
           ylabel=tr("Expected control cost (USD per case)", "Erwartete Kontrollkosten (USD je Fall)"))
    ax.set_xticks([87.5, 90, 92.5, 95, 97.5, 100])
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: number(v, 1)))
    truncated_marker(ax)
    grid(ax, "both")
    ax.legend(loc="lower left", frameon=False, title=tr("Minima: ceiling and cost", "Minima: Grenze und Kosten"))
    plot_data(out, "Abb06", ("d_prime", "fpr", "tpr", "cost_usd_case", "export_ceiling",
                              "minimum_cost_usd_case", "ceiling_at_minimum"), rows)
    export(out, "Abb06", fig, title,
           tr("The fixed approval appears at 87.5% and USD 28.00 per case. As separability moves from 1.5 to 2.0 to 3.0 "
              "in this example, the marked minima shift toward higher export ceilings and lower costs.",
              "Die feste Freigabe liegt bei 87,5 % und USD 28.00 je Fall. Steigt die Trennschärfe in diesem Beispiel von "
              "1,5 über 2,0 auf 3,0, verschieben sich die markierten Minima zu höheren Exportgrenzen und tieferen Kosten."))


def typeface(font_dir):
    """Use Inter when available (TrueType files for PDF output) and DejaVu Sans otherwise."""
    if font_dir:
        for path in sorted(Path(font_dir).glob("Inter-*.ttf")):
            font_manager.fontManager.addfont(str(path))
    entries = font_manager.fontManager.ttflist
    if any(e.name == "Inter" and e.fname.lower().endswith(".ttf") for e in entries):
        # Matplotlib embeds TrueType outlines reliably, so CFF-based files of the same family are set aside.
        font_manager.fontManager.ttflist = [e for e in entries if e.name != "Inter" or e.fname.lower().endswith(".ttf")]
        return "Inter"
    if not PRINT and any(e.name == "Inter" for e in entries):
        return "Inter"
    return "DejaVu Sans"


def main():
    global LANG, PRINT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lang", choices=("EN", "DE"), default=LANG)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--print", dest="print_mode", action="store_true",
                        help="write PDF figures without in-image title and evidence line, for the paper layout")
    parser.add_argument("--font-dir", type=Path, help="folder with Inter TrueType files (Inter-*.ttf)")
    args = parser.parse_args()
    LANG, PRINT = args.lang, args.print_mode
    out = args.output if args.output is not None else Path(("print_" if PRINT else "model_") + LANG)
    out.mkdir(parents=True, exist_ok=True)
    destinations = []
    for key in ASSET_NAMES:
        stem = name(key)
        if key.startswith("Abb"):
            destinations.extend([f"{stem}_{LANG}.pdf"] if PRINT else
                                [f"{stem}_{LANG}.svg", f"{stem}_{LANG}.png", f"{stem}_Daten.csv"])
        elif not PRINT:
            destinations.append(f"{stem}_{LANG}.csv")
    conflict = next((p for p in destinations if (out / p).exists()), None)
    if conflict:
        parser.error(f"Output already exists: {out / conflict}. Select a fresh output directory.")
    family = typeface(args.font_dir)
    plt.rcParams.update({
        "font.family": family, "font.size": 8.0, "axes.titlesize": 9,
        "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8, "legend.title_fontsize": 8,
        "axes.labelcolor": TEXT, "axes.edgecolor": LINE, "text.color": TEXT,
        "xtick.color": TEXT, "ytick.color": TEXT, "figure.facecolor": WHITE,
        "axes.facecolor": WHITE, "svg.fonttype": "none", "svg.hashsalt": PREFIX,
        "pdf.fonttype": 42,
    })
    for figure in (fig1, fig2, fig3, fig4, fig5, fig6):
        figure(out)
    print(tr("MODEL inputs and checks", "MODELL Eingaben und Prüfungen"), f"({family})")
    print(f"N = {N}; {tr('example', 'Beispiel')} p = {number(DEMO_P, 2)}; "
          f"π = {number(PI, 2)}; c = USD {money(REVIEW_COST, 2)}; "
          f"ℓ = USD {money(LOSS, 2)}; d = {number(DETECTION, 1)}")
    print(f"{tr('Imports', 'Importe')}: p ≤ {number(N * (1 - LOCAL_TARGET) - 1, 2)} {tr('for', 'für')} {percent(LOCAL_TARGET)}; "
          f"{tr('network', 'Netzwerk')}: p + s ≤ {number(N * (1 - NETWORK_TARGET), 2)} {tr('for', 'für')} {percent(NETWORK_TARGET)}")
    count = sum(cls == "A" for _, _, cls in STEPS)
    print(f"{tr('One case', 'Ein Fall')}: a = {count}/{N} = {percent(count / N, 1)}")
    print(f"S* = {number(SLOPE, 4)}; {tr('break-even d', 'Mindestwert d')} = {number(BREAK_EVEN_D, 6)} "
          f"({tr('rounded', 'gerundet')} {number(BREAK_EVEN_D, 3)}); "
          f"K(all) = USD {money(cost(1, 1), 2)}; K(none) = USD {money(cost(0, 0), 2)}")
    for sep, grid_x, dx, dk in grid_check():
        print(f"d′ = {number(sep, 1)}: {tr('grid', 'Gitter')} FPR = {number(grid_x, 4)}, "
              f"|Δ FPR| = {number(dx, 6)}, Δ K = USD {money(dk, 8)}")
    print(f"\n{tr('PROPOSAL milestones', 'VORSCHLAG Meilensteine')}: {tr('days', 'Tage')} 0, 20, 60, 90, 120, 365")
    for table_id, function in ((5, tab5), (6, tab6), (7, tab7)):
        headers, rows = function(out)
        print(f"\n{tr('Table', 'Tabelle')} {table_id}")
        print(" | ".join(headers))
        for row in rows:
            print(" | ".join(str(v) for v in row))


if __name__ == "__main__":
    main()
