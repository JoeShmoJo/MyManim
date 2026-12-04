"""Render a May 15 reservoir storage duration curve animation."""
import argparse
import csv
from datetime import date, datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FFMpegWriter
from matplotlib.collections import LineCollection
from matplotlib.ticker import MultipleLocator, StrMethodFormatter
import numpy as np

START, END = 1935, 2019
BG, INK, MUTED = "#101b27", "#f4f2e9", "#a7bac9"
TEAL, GOLD = "#75e0cc", "#ffce7c"


def read_observation(row):
    fields = {key.strip().lower(): value.strip() for key, value in row.items()}
    day = fields["date"]
    if ", " in day:
        # The export labels end-of-day readings 24:00 on their reporting date.
        day = datetime.strptime(day.split(", ", 1)[0], "%d %b %Y").date()
    else:
        day = date.fromisoformat(day)
    return day, float(fields["storage"].replace(",", ""))


def load_data(path):
    if path:
        with path.open(newline="", encoding="utf-8-sig") as stream:
            rows = sorted(map(read_observation, csv.DictReader(stream)))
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


def render(days, storage, units, synthetic, destination, fps, min_con_kaf=None):
    if min_con_kaf is not None:
        storage = storage / 1000 - min_con_kaf
    selected = np.array([(day.month, day.day) == (5, 15) for day in days], dtype=bool)
    annual = storage[selected]
    dates = np.array([day.toordinal() for day in days])
    years = np.array([day.year for day in days])[selected]
    n = len(annual)
    if n < 2:
        raise ValueError("At least two May 15 observations are needed.")
    order = np.argsort(-annual, kind="stable")
    rank = np.argsort(order) + 1
    exceedance = 100 * rank / (n + 1)
    focus = order[(n - 1) // 2]
    colors = np.full(n, TEAL, dtype=object)
    colors[focus] = GOLD

    pad = max(np.ptp(storage) * .06, 1)
    low, high = storage.min() - pad, storage.max() + pad
    fig = plt.figure(figsize=(16, 9), dpi=100, facecolor=BG)
    panels = min(3, int(np.ceil(n / 30)))
    rows_per_panel = int(np.ceil(n / panels))
    panel_width = .86 / panels
    row_height = min(.023, .63 / rows_per_panel)
    offsets = panel_width * np.array([.12, .39, .65, .87])
    left_edges = .07 + panel_width * np.arange(panels)
    slots = np.arange(n)
    table_left = left_edges[slots // rows_per_panel]
    table_y = .749 - row_height * (slots % rows_per_panel)
    sorted_left, sorted_y = table_left[rank - 1], table_y[rank - 1]
    font = 9
    axis_left, axis_bottom, axis_width, axis_height = .107, .195, .82, .565
    plot_x = axis_left + axis_width * exceedance / 100
    plot_y = axis_bottom + axis_height * (annual - low) / (high - low)
    stack_y = axis_bottom + .55 * (1 - exceedance / 100)
    storage_label = f"Storage ({units})" if units else "Storage"

    if min_con_kaf is not None:
        storage_label = "Storage above minimum conservation (kaf)"

    def label(x, y, value, size=18, color=INK, **options):
        fig.text(x, y, value, fontsize=size, color=color, **options)

    def axes(bounds, xlabel, alpha=1, percent_axis=False):
        ax = fig.add_axes(bounds, facecolor=BG)
        ax.spines[["top", "right"]].set_visible(False)
        ax.spines[["left", "bottom"]].set_color(MUTED)
        ax.tick_params(colors=MUTED, labelsize=12, which="both")
        ax.set_ylim(low, high)
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#293e4e", linewidth=.8)
        ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
        ax.set_xlabel(xlabel, color=INK, fontsize=15, labelpad=10)
        ax.set_ylabel(storage_label, color=INK, fontsize=15)
        if percent_axis:
            ax.set_xlim(0, 100)
            ax.xaxis.set_major_locator(MultipleLocator(10))
            ax.xaxis.set_minor_locator(MultipleLocator(5))
            ax.xaxis.set_major_formatter(StrMethodFormatter("{x:.0f}%"))
            ax.tick_params(axis="x", which="major", length=7)
            ax.tick_params(axis="x", which="minor", length=4)
        tick_lines = [line for axis in (ax.xaxis, ax.yaxis)
                      for tick in axis.get_major_ticks() + axis.get_minor_ticks()
                      for line in (tick.tick1line, tick.tick2line)]
        for artist in [*ax.spines.values(), *ax.get_xticklabels(), *ax.get_yticklabels(),
                       *tick_lines, *ax.get_ygridlines(), ax.xaxis.label, ax.yaxis.label]:
            artist.set_alpha(alpha)
        return ax

    def draw_timeseries(t):
        alpha = 1 - ease((t - 6) / 2)
        highlights = ease((t - 1.3) / 2)
        ax = axes([axis_left, axis_bottom, axis_width, axis_height], "Year", alpha)
        ax.set_xlim(dates[0], dates[-1])
        tick_years = range(days[0].year + 5, days[-1].year + 1, 10)
        tick_years = list(tick_years)
        ax.set_xticks([date(year, 1, 1).toordinal() for year in tick_years], tick_years)
        for tick in ax.get_xticklabels():
            tick.set_alpha(alpha)
        ax.plot(dates, storage, color=MUTED, lw=.8, alpha=.64 * alpha)
        ax.scatter(dates[selected], annual, s=23, color=TEAL, alpha=alpha * highlights, zorder=3)

    def draw_table(t):
        arrive = ease((t - 6) / 2)
        sort = ease((t - 12) / 6)
        show_rank = ease((t - 19) / 1.4)
        show_percent = ease((t - 23) / 1.4)
        fade = ease((t - 29) / 2)
        compress = ease((t - 31) / 3)
        if not arrive:
            return
        chronological_x = axis_left + axis_width * (dates[selected] - dates[0]) / (dates[-1] - dates[0])
        chronological_y = axis_bottom + axis_height * (annual - low) / (high - low)
        xs = lerp(table_left, sorted_left, sort)
        ys = lerp(table_y, sorted_y, sort)
        # Give crossing rows a little vertical separation while they change slots.
        ys += .012 * np.sin(np.pi * sort) * np.sign(sorted_y - table_y)
        outline = []
        for panel, left in enumerate(left_edges):
            count = min(rows_per_panel, n - panel * rows_per_panel)
            right = left + panel_width - .012
            top = .801
            bottom = .749 - row_height * (count - .5)
            outline.extend([((left, top), (right, top)), ((left, bottom), (right, bottom))])
            for y in .749 + row_height * (.5 - np.arange(count)):
                outline.append(((left, y), (right, y)))
            for x in [left, *(left + panel_width * np.array([.23, .56, .75])), right]:
                outline.append(((x, top), (x, bottom)))
            for x, header, opacity in zip(left + offsets, ["Year", "Storage", "Rank", "Exceed."],
                                          [1, 1, show_rank, show_percent]):
                label(x, .781, header, 11, MUTED, ha="center", va="center",
                      alpha=arrive * opacity * (1 - compress))
        grid = LineCollection(outline, colors="#395160", linewidths=.55,
                              alpha=arrive * (1 - compress), transform=fig.transFigure)
        fig.add_artist(grid)
        for i in range(n):
            color = GOLD if i == focus else INK
            storage_text = f"{annual[i]:.1f}" if min_con_kaf is not None else f"{annual[i]:,.0f}"
            values = [str(years[i]), storage_text, str(rank[i]), f"{exceedance[i]:.1f}%"]
            for column, (value, opacity) in enumerate(zip(values, [1 - fade, 1, show_rank * (1 - fade), show_percent])):
                x = lerp(chronological_x[i], xs[i] + offsets[column], arrive)
                y = lerp(chronological_y[i], ys[i], arrive)
                if column in (1, 3):
                    x = lerp(x, .61 if column == 1 else .80, compress)
                    y = lerp(y, stack_y[i], compress)
                label(x, y, value, font, color, ha="center", va="center",
                      alpha=arrive * opacity * (1 - compress))
        if 23 <= t < 29:
            label(.5, .063, f"P = 100 × rank / ({n} + 1)     ·     Rank {rank[focus]} → {exceedance[focus]:.1f}%",
                  14, GOLD, ha="center", alpha=show_percent)
        if compress:
            draw_stacks(t, compress)

    def draw_stacks(t, alpha=1):
        tip = ease((t - 34) / 4)
        axis_landing = ease((t - 43) / 2)
        angle = tip * np.pi / 2
        ceiling = axis_bottom + axis_height + .026
        percent_x = lerp(.80, plot_x, np.sin(angle))
        percent_y = lerp(axis_bottom, .56, tip) + (stack_y - axis_bottom) * np.cos(angle)
        percent_y = lerp(percent_y, axis_bottom, axis_landing)
        storage_x = lerp(.61, plot_x, np.sin(angle))
        storage_y = lerp(axis_bottom, ceiling, tip) + (stack_y - axis_bottom) * np.cos(angle)
        show_numbers = alpha * ease((t - 37.5) / .8) * (1 - ease((t - 43) / .8))
        if show_numbers:
            label(axis_left, ceiling - .108, storage_label, 13, TEAL, alpha=show_numbers)
            label(axis_left, .56 - .108, "Percent exceedance", 13, GOLD, alpha=show_numbers)
            for i in order:
                storage_text = f"{annual[i]:.1f}" if min_con_kaf is not None else f"{annual[i]:,.0f}"
                label(storage_x[i], storage_y[i] - .015, storage_text, 9, TEAL,
                      rotation=90, ha="center", va="top", alpha=show_numbers, zorder=4)
                label(percent_x[i], percent_y[i] - .015, f"{exceedance[i]:.1f}%", 9, GOLD,
                      rotation=90, ha="center", va="top", alpha=show_numbers, zorder=4)
        # Stagger the releases slightly in rank order, then accelerate toward each shelf.
        drop = np.clip((t - 46 - .65 * exceedance / 100) / 2, 0, 1) ** 2
        storage_y = lerp(storage_y, plot_y, drop)
        shrink = ease((drop - .60) / .40)
        marks = fig.add_axes([0, 0, 1, 1], facecolor="none", zorder=3)
        marks.set(xlim=(0, 1), ylim=(0, 1))
        marks.set_axis_off()
        for x, y, size, color, opacity in [
            (percent_x, percent_y, 20, GOLD, alpha * (1 - ease((t - 44.2) / .8))),
            (storage_x, storage_y, 25 * (1 - shrink), TEAL, alpha),
        ]:
            marks.scatter(x, y, s=size, color=color, marker="s", linewidth=0, alpha=opacity)
        if t >= 46:
            marks.scatter(storage_x, storage_y, s=13 * shrink, color=colors, linewidth=0, alpha=alpha)

    def draw_duration(t):
        x_landing = ease((t - 44) / 1)
        ax = axes([axis_left, axis_bottom, axis_width, axis_height],
                  "Percent exceedance", x_landing, percent_axis=True)
        reveal = ease((t - 49) / 2)
        ax.plot(exceedance[order], annual[order], color=TEAL, lw=1.8, alpha=reveal)
        draw_stacks(t)

    def draw(t):
        fig.clear()
        if t < 8:
            draw_timeseries(t)
        if 6 <= t < 34:
            draw_table(t)
        if t >= 34:
            draw_duration(t)

        if t < 6:
            title = "Daily reservoir storage"
            note = f"Each dot marks May 15 in one of {n} years."
            if min_con_kaf is not None:
                note += f"  Zero represents minimum conservation storage ({min_con_kaf:g} kaf)."
        elif t < 12:
            title = "May 15 storage by year"
            note = "One observation per year makes it possible to compare the same calendar day."
        elif t < 23:
            title = "May 15 storage ranked from highest to lowest"
            note = "The largest storage value gets rank 1." if t >= 19 else ""
        elif t < 29:
            title, note = "Percent exceedance from rank", ""
        elif t < 46:
            title = "From ranked storage to a duration curve"
            note = "Exceedance sets the horizontal position of each observation."
        elif t < 49:
            title = "May 15 reservoir storage duration curve"
            note = "The height of each point shows the storage recorded on May 15."
        else:
            title = "May 15 reservoir storage duration curve"
            value = f"{annual[focus]:,.1f}"
            unit = "kaf above minimum conservation" if min_con_kaf is not None else units
            if unit:
                value += f" {unit}"
            note = f"May 15 storage is estimated to meet or exceed {value} in {exceedance[focus]:.1f}% of years."
        label(.065, .956, f"RESERVOIR STORAGE  /  {days[0].year}–{days[-1].year}",
              12, TEAL, weight="bold")
        if synthetic:
            label(.935, .956, "SYNTHETIC DATA", 12, MUTED, ha="right")
        label(.065, .882, title, 28, weight="bold")
        if note:
            label(.065, .063, note, 14, MUTED)

    writer = FFMpegWriter(fps=fps, codec="libx264",
                          extra_args=["-pix_fmt", "yuv420p", "-movflags", "+faststart"])
    with writer.saving(fig, str(destination), dpi=100):
        for frame in range(55 * fps):
            draw(frame / fps)
            writer.grab_frame()
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, help="Daily storage CSV with date,storage headers")
    parser.add_argument("--units", help="Storage units to display on the plot")
    parser.add_argument("--min-con-kaf", type=float,
                        help="Convert CSV storage in acre-feet to kaf and subtract this baseline")
    parser.add_argument("--output", type=Path, default=Path("may15_duration_curve.mp4"))
    parser.add_argument("--fps", type=int, default=20)
    args = parser.parse_args()
    if args.fps < 1:
        parser.error("--fps must be at least 1")
    if args.min_con_kaf is not None and (args.csv is None or not np.isfinite(args.min_con_kaf)):
        parser.error("--min-con-kaf requires a CSV in acre-feet and a finite baseline")
    days, storage = load_data(args.csv)
    units = args.units or ("" if args.csv else "thousand acre-ft")
    render(days, storage, units, args.csv is None, args.output, args.fps, args.min_con_kaf)


if __name__ == "__main__":
    main()
