"""Plot archived observations from four exact source files.

Solar imagery courtesy of NASA/SDO and the AIA, EVE, and HMI science teams.
See docs/assets/benchmark-observations.md and SOURCES.md for credits and access.
Retain the original figure metadata and manifest keys for byte comparison."""

import argparse
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path

from astropy.io import fits
import matplotlib

matplotlib.use("Agg")
from matplotlib import dates as mdates
from matplotlib import pyplot as plt
from matplotlib.colors import PowerNorm
from matplotlib.ticker import MaxNLocator
import numpy as np


SOURCES = {
    "aia_20240506_193.fits": (
        "abf85c09097613aff6978ad0db6e76c8e6e2eae6985313fff583d58cea446361",
        "https://jsoc1.stanford.edu/data/aia/synoptic/2024/05/06/H0000/AIA20240506_0000_0193.fits",
    ),
    "omni2_2024.dat": (
        "41f3b5891ce3f1220719d5c1ea808f3014f28a1704557d3363eefb5ee7c249b1",
        "https://spdf.gsfc.nasa.gov/pub/data/omni/low_res_omni/omni2_2024.dat",
    ),
    "solo_merged_hr2025.txt": (
        "3b539b0eb9f8ae8ac7b04ebb003c1ba6eeca1d87a9dd70bf4af9fae6c4bd61df",
        "https://spdf.gsfc.nasa.gov/pub/data/solar-orbiter/coho1hr_magplasma/ascii/solo_merged_hr2025.txt",
    ),
    "psp_merged_hr2025.txt": (
        "436dd8e5c76c2054f81c0b91fd4730d97332c32b920372f08a4a975c45815663",
        "https://spdf.gsfc.nasa.gov/pub/data/psp/coho1hr_magplasma/ascii/psp_merged_hr2025.txt",
    ),
}
WIDTHS = [4, 4, 3, 7, 7, 7, 9, 9, 9, 9, 8, 8, 8, 8, 8, 8, 8, 10]
BREAKS = np.r_[0, np.cumsum(WIDTHS)]
UTC = timezone.utc


def check(source):
    digest, url = SOURCES[source.name]
    data = source.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"Source differs from the registered bytes: {source.name}")
    return data, {"sha256": digest, "source_url": url, "bytes": len(data)}


def hour_key(year, day, hour):
    return datetime(int(year), 1, 1, tzinfo=UTC) + timedelta(days=int(day) - 1, hours=int(hour))


def hourly_window(begin, end, values):
    clock = [
        begin + timedelta(hours=index) for index in range(int((end - begin).total_seconds() / 3600))
    ]
    return clock, np.asarray([values.get(timestamp, np.nan) for timestamp in clock])


def dst_series(data, begin, end):
    values = {}
    for line in data.decode("ascii").splitlines():
        fields = line.split()
        if len(fields) != 55:
            raise ValueError(f"Unexpected standard OMNI2 format: {len(fields)} columns")
        value = float(fields[40])
        if value != 99999:
            values[hour_key(*fields[:3])] = value
    return hourly_window(begin, end, values)


def radial_series(data, begin, end):
    values = {}
    for line in data.decode("ascii").splitlines():
        fields = [line[BREAKS[index] : BREAKS[index + 1]] for index in range(len(WIDTHS))]
        speed = float(fields[10])
        density = float(fields[16])
        if 125 <= speed <= 1000 and 0.01 <= density <= 9500:
            values[hour_key(*fields[:3])] = speed
    return hourly_window(begin, end, values)


def title(ax, tag, name, note):
    ax.text(
        0,
        1.16,
        f"({tag})  {name}",
        transform=ax.transAxes,
        fontsize=9.5,
        fontweight="bold",
        color="#1a2834",
        va="baseline",
    )
    ax.text(0, 1.07, note, transform=ax.transAxes, fontsize=8, color="#3d4c58", va="baseline")


def axes_format(ax, day_ticks, xlabel, ylabel):
    ax.grid(axis="y", color="#d6dee4", linewidth=0.55)
    ax.set_axisbelow(True)
    for edge in ("top", "right"):
        ax.spines[edge].set_visible(False)
    for edge in ("left", "bottom"):
        ax.spines[edge].set_color("#73828c")
        ax.spines[edge].set_linewidth(0.55)
    ax.xaxis.set_major_locator(mdates.DayLocator(bymonthday=day_ticks))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d", tz=UTC))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=4))
    ax.tick_params(labelsize=7.6, width=0.55, length=2.3, pad=2.2, colors="#283643")
    ax.set_xlabel(xlabel, fontsize=8, labelpad=3.6)
    ax.set_ylabel(ylabel, fontsize=8, labelpad=3.6)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "source_dir",
        type=Path,
        help="Directory with the four registered files (see SOURCES in this script)",
    )
    parser.add_argument("output_dir", type=Path)
    parser.add_argument(
        "--coho-dir", type=Path, help="Optional separate directory for the COHOWeb files"
    )
    parser.add_argument(
        "--omni-dir", type=Path, help="Optional separate directory for the OMNI2 input"
    )
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    provenance = {}
    aia, provenance["aia"] = check(args.source_dir / "aia_20240506_193.fits")
    omni, provenance["omni2"] = check((args.omni_dir or args.source_dir) / "omni2_2024.dat")
    coho_root = args.coho_dir or args.source_dir
    solo, provenance["solar_orbiter"] = check(coho_root / "solo_merged_hr2025.txt")
    psp, provenance["psp"] = check(coho_root / "psp_merged_hr2025.txt")

    with fits.open(args.source_dir / "aia_20240506_193.fits", memmap=False) as hdus:
        im = np.asarray(hdus[1].data, dtype=float)
        header = hdus[1].header
        if im.shape != (1024, 1024) or header["WAVELNTH"] != 193:
            raise ValueError("AIA image no longer matches the registered product")
    im[~np.isfinite(im) | (im < 0)] = 0
    extent = 468  # 1,123 arcsec from disk center at ~2.4 arcsec per pixel.
    crop = im[512 - extent : 512 + extent, 512 - extent : 512 + extent]
    vmax = np.quantile(crop[crop > 0], 0.992)
    provenance["aia"].update(
        {
            "observation_header_t_obs": header["T_OBS"],
            "angstrom": 193,
            "crop_center_px": [512, 512],
            "crop_half_width_px": extent,
            "display_gamma": 0.42,
            "display_positive_quantile": 0.992,
        }
    )

    d0, d1 = datetime(2024, 5, 9, tzinfo=UTC), datetime(2024, 5, 15, tzinfo=UTC)
    c0, c1 = datetime(2025, 9, 8, tzinfo=UTC), datetime(2025, 9, 25, tzinfo=UTC)
    days, dst = dst_series(omni, d0, d1)
    solar_days, solar_v = radial_series(solo, c0, c1)
    psp_days, psp_v = radial_series(psp, c0, c1)
    for key, begin, end, data in (
        ("omni2", d0, d1, dst),
        ("solar_orbiter", c0, c1, solar_v),
        ("psp", c0, c1, psp_v),
    ):
        provenance[key].update(
            {
                "start_inclusive_utc": begin.isoformat(),
                "end_exclusive_utc": end.isoformat(),
                "plotted_hours": int(np.isfinite(data).sum()),
                "window_hours": len(data),
            }
        )
    if any(x["plotted_hours"] < 20 for key, x in provenance.items() if key != "aia"):
        raise ValueError("An example series has too little verified data")

    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 8,
            "pdf.fonttype": 42,
            "axes.labelcolor": "#283643",
            "text.color": "#283643",
        }
    )
    fig = plt.figure(figsize=(7.05, 2.48), layout=None)
    grid = fig.add_gridspec(
        1,
        3,
        width_ratios=[0.91, 1.07, 1.13],
        wspace=0.40,
        left=0.016,
        right=0.987,
        top=0.783,
        bottom=0.222,
    )
    a, b, c = [fig.add_subplot(grid[0, index]) for index in range(3)]

    a.imshow(
        crop,
        origin="lower",
        cmap="inferno",
        norm=PowerNorm(0.42, vmin=0, vmax=vmax),
        interpolation="nearest",
    )
    a.set_anchor("W")
    a.set_xticks([])
    a.set_yticks([])
    for edge in a.spines.values():
        edge.set_visible(False)
    title(a, "a", "Solar imagery", "SDO/AIA 193 Å")
    a.text(
        0,
        -0.147,
        "6 May 2024, 00:00 UTC",
        va="top",
        fontsize=8,
        transform=a.transAxes,
        color="#283643",
    )

    b.axhline(0, color="#778693", linewidth=0.65)
    b.plot(days, dst, color="#21546d", linewidth=1.24)
    b.set_xlim(d0, d1)
    b.set_ylim(-470, 70)
    axes_format(b, [9, 11, 13], "May 2024 (UTC)", "Dst (nT)")
    title(b, "b", "Geomagnetic index", "Kyoto Dst via OMNI2")

    c.plot(solar_days, solar_v, color="#007a71", linewidth=1.11, label="Solar Orbiter")
    c.plot(psp_days, psp_v, color="#9a4815", linewidth=0.99, label="Parker Solar Probe")
    c.set_xlim(c0, c1)
    c.set_ylim(190, 760)
    axes_format(c, [8, 12, 16, 20, 24], "September 2025 (UTC)", r"Radial speed (km s$^{-1}$)")
    title(c, "c", "In situ solar wind", "NASA COHOWeb")
    c.legend(
        loc="upper right",
        fontsize=6.8,
        frameon=True,
        framealpha=0.96,
        edgecolor="#d6dee4",
        borderpad=0.38,
        handlelength=1.2,
        labelspacing=0.4,
    )

    out = args.output_dir / "dataset-examples.pdf"
    fig.savefig(
        out,
        dpi=370,
        metadata={"Title": "AlphaSolar dataset examples", "CreationDate": None, "ModDate": None},
    )
    fig.savefig(args.output_dir / "dataset-examples.png", dpi=200)
    plt.close(fig)
    provenance["output_sha256"] = sha256(out.read_bytes()).hexdigest()
    provenance["c5_mask"] = (
        "Radial speed 125–1,000 km/s and density 0.01–9,500 cm^-3; missing slots kept; no evaluated-origin selection"
    )
    provenance["c2_mask"] = "OMNI2 Dst fill value 99,999 dropped; no interpolation"
    (args.output_dir / "provenance.json").write_text(
        json.dumps(provenance, indent=2) + "\n", encoding="utf-8"
    )
    print("Checked four original source files and plotted the three observation panels")


if __name__ == "__main__":
    main()
