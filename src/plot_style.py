"""Shared chart style for the Kopi Kipi notebooks (static PNG figures).

Colours come from a validated categorical palette (CVD-safe for two series):
TikTok = slot 1 blue, Shopee = slot 2 orange. Orange sits below 3:1 contrast on
white, so every chart that uses it carries direct labels or a legend plus a table.
"""

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

PLATFORM_COLORS = {"shopee": "#f47230", "tiktok": "#257de0"}
PLATFORM_NAMES = {"shopee": "Shopee", "tiktok": "TikTok Shop"}
TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e6e6e6"
NEUTRAL = "#b3b3b3"          # deductions in waterfalls, reference marks
BLUE_RAMP = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
SEQUENTIAL = LinearSegmentedColormap.from_list("kk_blue", BLUE_RAMP)


def apply_style() -> None:
    mpl.rcParams.update({
        "figure.dpi": 110,
        "savefig.dpi": 200,
        "savefig.bbox": "tight",
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "axes.edgecolor": GRID,
        "axes.labelcolor": TEXT_2,
        "axes.titlecolor": TEXT,
        "axes.titlesize": 12,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.axisbelow": True,
        "grid.color": GRID,
        "grid.linewidth": 0.8,
        "xtick.color": TEXT_2,
        "ytick.color": TEXT_2,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
        "font.size": 10,
        "legend.frameon": False,
        "text.color": TEXT,
    })


def rupiah_k(x: float) -> str:
    """Compact Rupiah label: 1250 -> 'Rp1.3k', 17500 -> 'Rp17.5k'."""
    return f"Rp{x / 1000:,.1f}k"


def save(fig, path) -> None:
    fig.savefig(path)
    plt.close(fig)

# Business drivers in the MMM decomposition (validated as a 4-slot adjacent set; baseline is neutral)
DRIVER_COLORS = {
    "Baseline": NEUTRAL,
    "Campaign days": "#f2a600",
    "Promo (discount, voucher, flash sale)": "#ee7fac",
    "Ads": "#6a4ce2",
    "Affiliate": "#00b894",
}
