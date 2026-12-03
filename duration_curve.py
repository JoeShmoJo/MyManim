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
    columns = [.20, .42, .60, .77]
    rows = [.64, .53, .42, .31]
    daily_rows = []
    for row, r in enumerate(chronological_rows):
        index = np.searchsorted(dates, date(int(ranked_years[r]), 5, 15).toordinal())
        neighbors = [i for i in (index - 1, index, index + 1)
                     if 0 <= i < len(days) and days[i].year == ranked_years[r]]
        for i in neighbors:
            daily_rows.append((i, r, row, i == index))
    daily_positions = np.linspace(.674, .23, len(daily_rows))
    daily_y = dict(zip((i for i, _, _, _ in daily_rows), daily_positions))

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
        transition = ease((t - 5) / 3)
        ax = plot_axes([.10, .23, .81, .49], "Year")
        ax.set_xlim(date(START, 1, 1).toordinal(), date(END, 12, 31).toordinal())
        ticks = [1935, 1950, 1965, 1980, 1995, 2010, 2019]
        ax.set_xticks([date(year, 1, 1).toordinal() for year in ticks], ticks)
        ax.plot(dates, storage, color=MUTED, lw=.8, alpha=.7)
        if transition:
            # Fade the full plot behind the observations moving into table rows.
            fig.patches.append(plt.Rectangle((0, .14), 1, .62, transform=fig.transFigure,
                                             color=BG, alpha=transition, zorder=2))
            points = np.array([i for i, _, _, _ in daily_rows])
            origins = fig.transFigure.inverted().transform(
                ax.transData.transform(np.column_stack((dates[points], storage[points])))
            )
            for (i, _, _, _), (x, y) in zip(daily_rows, origins):
                target = daily_y[i]
                label(lerp(x, columns[0], transition), lerp(y, target, transition),
                      days[i].strftime("%d %b %Y"), 15, alpha=transition, ha="center")
                label(lerp(x, columns[1], transition), lerp(y, target, transition),
                      f"{storage[i]:,.1f}", 15, alpha=transition, ha="center")
            label(columns[0], .735, "Date", 17, MUTED, ha="center", alpha=transition)
            label(columns[1], .735, "Storage", 17, MUTED, ha="center", alpha=transition)
        title = "Daily reservoir storage" if t < 5 else "Read the time series as a table"
        note = f"{len(days):,} daily observations" if t < 5 else "Selected rows from the daily record"
        return title, note

    def draw_daily_table(t):
        highlight = ease((t - 10) / 1.5)
        collapse = ease((t - 13) / 4)
        label(columns[0], .735, "Date", 17, MUTED, ha="center")
        label(columns[1], .735, "Storage", 17, MUTED, ha="center")
        for i, r, row, keep in daily_rows:
            position = lerp(daily_y[i], rows[row], collapse)
            opacity = 1 if keep else 1 - collapse
            color = GOLD if keep and highlight > 0 and r == focus else INK
            if keep and highlight:
                fig.patches.append(plt.Rectangle((.10, position - .012), .43, .039,
                                                 transform=fig.transFigure, color=TEAL,
                                                 alpha=.16 * highlight, zorder=2))
            label(columns[0], position, days[i].strftime("%d %b %Y"), 15 + 3 * collapse,
                  color, alpha=opacity, ha="center")
            label(columns[1], position, f"{storage[i]:,.1f}", 15 + 3 * collapse,
                  color, alpha=opacity, ha="center")
        if t < 10:
            return "Daily storage as a table", "Selected rows from the daily record"
        return "Keep May 15 in each year", f"{n} May 15 observations, shown here in year order"

    def draw_ranked_table(t):
        sorting = ease((t - 18) / 4)
        disclose_rank = ease((t - 22) / 1.5)
        disclose_percent = ease((t - 25) / 1.5)
        fade_rank = ease((t - 31) / 2)
        alphas = [1 - fade_rank, 1, disclose_rank * (1 - fade_rank), disclose_percent]
        for x, header, alpha in zip(columns, ["Date", "Storage", "Rank", "Exceedance"], alphas):
            label(x, .735, header, 17, MUTED, ha="center", alpha=alpha)
        for row, r in enumerate(sample):
            y = lerp(rows[chronological_rows.index(r)], rows[row], sorting)
            color = GOLD if r == focus else INK
            values = [f"15 May {ranked_years[r]}", f"{ranked[r]:,.1f}", str(r + 1), f"{percent[r]:.1f}%"]
            for x, value, alpha in zip(columns, values, alphas):
                label(x, y, value, 18, color, ha="center", alpha=alpha)
        if t < 25:
            return "Sort storage from highest to lowest", f"Selected rows from the {n}-observation table"
        example = f"P = 100r / (n + 1)     •     100 × {focus + 1} / ({n} + 1) = {percent[focus]:.1f}%"
        label(.15, .19, example, 20, GOLD, alpha=disclose_percent * (1 - fade_rank))
        if t < 31:
            return "Convert rank to percent exceedance", "Weibull plotting position · r is rank and n is the number of observations"
        return "Keep storage and percent exceedance", "Each storage value stays paired with its exceedance"

    def draw_curve(t):
        tip = ease((t - 34) / 4)
        settle = ease((t - 38) / 3)
        reveal = ease((t - 41) / 3)
        angle = tip * np.pi / 2
        ax = plot_axes([.12, .24, .77, .48], "Percent exceedance (%)")
        ax.set_xlim(0, 100)
        # The axes fade in as the two columns rotate into horizontal rows.
        for artist in [*ax.spines.values(), *ax.get_xticklabels(), *ax.get_yticklabels(),
                       *ax.get_xticklines(), *ax.get_yticklines(), *ax.get_ygridlines(),
                       ax.xaxis.label, ax.yaxis.label]:
            artist.set_alpha(tip)
        convert = fig.transFigure.inverted().transform
        coordinates = convert(ax.transData.transform(np.column_stack((percent, ranked))))
        label(columns[1], .735, "Storage", 17, MUTED, ha="center", alpha=1 - tip)
        label(columns[3], .735, "Exceedance", 17, MUTED, ha="center", alpha=1 - tip)
        for row, r in enumerate(sample):
            color = GOLD if r == focus else TEAL
            fx, fy = coordinates[r]
            distance = rows[row] - rows[len(sample) - 1]
            offset = distance * np.sin(angle) * 1.55
            height = distance * np.cos(angle)
            sx = lerp(columns[1], .81, tip) - offset
            px = lerp(columns[3], .81, tip) - offset
            sy = lerp(rows[len(sample) - 1], .35, tip) + height
            py = lerp(rows[len(sample) - 1], .189, tip) + height
            label(lerp(px, fx, settle), py, f"{percent[r]:.1f}%", 18,
                  color, ha="center", alpha=1 - settle)
            label(lerp(sx, fx, settle), lerp(sy, fy, settle), f"{ranked[r]:,.1f}", 18,
                  color, ha="center", alpha=1 - settle)
            ax.scatter([percent[r]], [ranked[r]], s=52 if r == focus else 26,
                       color=color, alpha=settle * (1 if r == focus else 1 - reveal), zorder=5)
        x, y = percent[focus], ranked[focus]
        ax.plot([x, x], [low, y], "--", color=GOLD, alpha=.65 * settle)
        ax.plot([0, x], [y, y], "--", color=GOLD, alpha=.65 * settle)
        ax.plot(percent, ranked, color=TEAL, lw=2.4, alpha=reveal)
        ax.scatter(percent, ranked, s=12, color=TEAL, alpha=reveal)
        note = "Percent sets each point’s horizontal position. Storage sets its height."
        if t >= 41:
            note = f"All {n} May 15 observations form the duration curve."
        return "May 15 reservoir storage duration curve", note

    writer = FFMpegWriter(fps=fps, codec="libx264",
                          extra_args=["-pix_fmt", "yuv420p", "-movflags", "+faststart"])
    with writer.saving(fig, str(destination), dpi=100):
        for frame in range(48 * fps):
            t = frame / fps
            fig.clear()
            if t < 8:
                title, note = draw_timeseries(t)
            elif t < 18:
                title, note = draw_daily_table(t)
            elif t < 34:
                title, note = draw_ranked_table(t)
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
