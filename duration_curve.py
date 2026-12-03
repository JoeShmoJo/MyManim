"""Render a May 15 reservoir storage duration curve animation."""
import argparse
import csv
from datetime import date
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FFMpegWriter
import numpy as np

START, END = 1935, 2019
BG, INK, MUTED = "#101b27", "#f4f2e9", "#a7bac9"
TEAL, GOLD = "#75e0cc", "#ffce7c"


def load_data(path):
    if path:
        with path.open(newline="", encoding="utf-8-sig") as stream:
            rows = sorted((date.fromisoformat(row["date"]), float(row["storage"]))
                          for row in csv.DictReader(stream))
        rows = [(day, value) for day, value in rows if START <= day.year <= END]
        days = [day for day, _ in rows]
        values = np.array([value for _, value in rows])
        if len(set(days)) != len(days) or not np.isfinite(values).all():
            raise ValueError("The study period requires distinct dates and finite storage values.")
        return days, values

    first = date(START, 1, 1).toordinal()
    last = date(END, 12, 31).toordinal()
    days = [date.fromordinal(n) for n in range(first, last + 1)]
    elapsed = np.arange(len(days)) / 365.2425
    rng = np.random.default_rng(1935)
    anchors = np.arange(0, 89, 2)
    climate = np.interp(elapsed, anchors, rng.normal(0, 130, len(anchors)))
    seasonal = 160 * np.cos(2 * np.pi * (elapsed - .36))
    fluctuations = 12 * np.sin(2 * np.pi * elapsed * 7)
    return days, 640 + climate + seasonal + fluctuations


def ease(progress):
    t = np.clip(progress, 0, 1)
    return t * t * (3 - 2 * t)


def lerp(start, end, progress):
    return start + (end - start) * progress


def render(days, storage, units, synthetic, destination, fps):
    selected = np.array([(day.month, day.day) == (5, 15) for day in days], dtype=bool)
    annual = storage[selected]
    years = np.array([day.year for day in days])[selected]
    n = len(annual)
    if n < 2:
        raise ValueError("At least two May 15 observations are needed.")
    order = np.argsort(-annual, kind="stable")
    ranked = annual[order]
    ranked_years = years[order]
    percent = 100 * np.arange(1, n + 1) / (n + 1)
    focus = (n - 1) // 2
    sample = sorted({0, min(1, focus), focus, n - 1})
    chronological_rows = sorted(sample, key=lambda r: ranked_years[r])
    dates = np.array([day.toordinal() for day in days])
    pad = max(np.ptp(storage) * .08, 1)
    low, high = storage.min() - pad, storage.max() + pad
    fig = plt.figure(figsize=(12.8, 7.2), dpi=100, facecolor=BG)
    columns = [.15, .34, .55, .75]
    rows = [.66, .55, .44, .33]

    def label(x, y, value, size=18, color=INK, **options):
        fig.text(x, y, value, fontsize=size, color=color, **options)

    def plot_axes(bounds, xlabel):
        ax = fig.add_axes(bounds, facecolor=BG)
        ax.spines[["top", "right"]].set_visible(False)
        ax.spines[["bottom", "left"]].set_color(MUTED)
        ax.tick_params(colors=MUTED, labelsize=13)
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#2d4254", linewidth=.8)
        ax.set_ylim(low, high)
        ax.set_xlabel(xlabel, color=INK, fontsize=16, labelpad=10)
        ax.set_ylabel(f"Storage ({units})", color=INK, fontsize=16)
        return ax

    def draw_timeseries(t):
        highlighted = ease((t - 3) / 2)
        faded = ease((t - 6) / 2)
        title = "Daily reservoir storage" if t < 6 else "Keep one day per year"
        ax = plot_axes([.10, .23, .81, .49], "Year")
        ax.set_xlim(date(START, 1, 1).toordinal(), date(END, 12, 31).toordinal())
        ticks = [1935, 1950, 1965, 1980, 1995, 2010, 2019]
        ax.set_xticks([date(year, 1, 1).toordinal() for year in ticks], ticks)
        ax.plot(dates, storage, color=MUTED, lw=.8, alpha=.67 * (1 - faded))
        ax.plot(dates[selected], annual, color=TEAL, lw=1, alpha=.66 * faded)
        ax.scatter(dates[selected], annual, s=19, color=TEAL, alpha=highlighted)
        note = "Daily storage, 1935–2019" if t < 3 else f"{n} May 15 observations in year order"
        return title, note

    def draw_table(t):
        sorting = ease((t - 12) / 3)
        show_rank = ease((t - 15) / 1.3)
        show_percent = ease((t - 18) / 1.3)
        headers = ["Year", "Storage", "Rank", "Exceedance"]
        alphas = [1, 1, show_rank, show_percent]
        for x, header, alpha in zip(columns, headers, alphas):
            label(x, .74, header, 17, MUTED, alpha=alpha)
        label(columns[1], .705, units, 12, MUTED)
        for row, r in enumerate(sample):
            y = lerp(rows[chronological_rows.index(r)], rows[row], sorting)
            color = GOLD if r == focus else INK
            values = [str(ranked_years[r]), f"{ranked[r]:,.1f}", str(r + 1), f"{percent[r]:.1f}%"]
            for x, value, alpha in zip(columns, values, alphas):
                label(x, y, value, 20, color, alpha=alpha)
        for row, (previous, current) in enumerate(zip(sample, sample[1:])):
            if current - previous > 1:
                y = (rows[row] + rows[row + 1]) / 2
                label(columns[0], y, "⋮", 14, MUTED, alpha=show_rank)
        if t < 18:
            return "Sort storage from highest to lowest", f"Selected rows from the {n}-observation table"
        example = f"P = 100r / (n + 1)     •     100 × {focus + 1} / ({n} + 1) = {percent[focus]:.1f}%"
        label(.15, .19, example, 20, GOLD, alpha=show_percent)
        return "Convert rank to percent exceedance", "Weibull plotting position · r is rank and n is the number of observations"

    def draw_curve(t):
        settle = ease((t - 24) / 4)
        reveal = ease((t - 30) / 3)
        ax = plot_axes([.12, .24, .77, .48], "Percent exceedance (%)")
        ax.set_xlim(0, 100)
        x, y = percent[focus], ranked[focus]
        fx, fy = fig.transFigure.inverted().transform(ax.transData.transform((x, y)))
        row_y = rows[sample.index(focus)]
        if settle < 1:
            label(lerp(columns[3], fx, settle), lerp(row_y, .205, settle),
                  f"{x:.1f}%", 19, GOLD, rotation=-90 * np.sin(np.pi * settle))
            label(lerp(columns[1], .108, settle), lerp(row_y, fy, settle),
                  f"{y:,.1f}", 19, GOLD, alpha=1 - settle ** 4)
        else:
            ax.plot([x, x], [low, y], "--", color=GOLD, alpha=.65)
            ax.plot([0, x], [y, y], "--", color=GOLD, alpha=.65)
            ax.scatter([x], [y], color=GOLD, s=75, zorder=5)
            align = "right" if x > 60 else "left"
            ax.annotate(f"{x:.1f}%  /  {y:,.1f} {units}", (x, y),
                        xytext=(-11 if align == "right" else 11, 16), ha=align,
                        textcoords="offset points", color=GOLD, fontsize=14)
        ax.plot(percent, ranked, color=TEAL, lw=2.4, alpha=reveal)
        ax.scatter(percent, ranked, s=12, color=TEAL, alpha=reveal)
        note = "Exceedance sets the horizontal position. Storage sets the height."
        if t >= 30:
            note = "Each point represents one May 15 observation."
        return "May 15 reservoir storage duration curve", note

    writer = FFMpegWriter(fps=fps, codec="libx264",
                          extra_args=["-pix_fmt", "yuv420p", "-movflags", "+faststart"])
    with writer.saving(fig, str(destination), dpi=100):
        for frame in range(37 * fps):
            t = frame / fps
            fig.clear()
            if t < 10:
                title, note = draw_timeseries(t)
            elif t < 24:
                title, note = draw_table(t)
            else:
                title, note = draw_curve(t)
            label(.085, .94, "RESERVOIR STORAGE  /  1935–2019", 13, TEAL, weight="bold")
            label(.915, .94, "SYNTHETIC DATA" if synthetic else "CSV OBSERVATIONS", 13, MUTED, ha="right")
            label(.085, .85, title, 31, weight="bold")
            label(.085, .083, note, 16, MUTED)
            writer.grab_frame()
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, help="Daily storage CSV with date,storage headers")
    parser.add_argument("--units", help="Storage units to display on the plot")
    parser.add_argument("--output", type=Path, default=Path("may15_duration_curve.mp4"))
    parser.add_argument("--fps", type=int, default=20)
    args = parser.parse_args()
    if args.fps < 1:
        parser.error("--fps must be at least 1")
    days, storage = load_data(args.csv)
    units = args.units or ("units" if args.csv else "thousand acre-ft")
    render(days, storage, units, args.csv is None, args.output, args.fps)


if __name__ == "__main__":
    main()
