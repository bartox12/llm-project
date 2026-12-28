"""One look for all figures."""

import matplotlib.pyplot as plt

from insider_market.settings import RESULTS

BLUE, ORANGE, GREEN, VIOLET = "#257de0", "#f47230", "#00b894", "#6a4ce2"
INK, MUTED, LIGHT = "#191919", "#666666", "#d9d9d9"

plt.rcParams.update({
    "figure.dpi": 110, "font.size": 10, "axes.titlesize": 10.5, "axes.titlelocation": "left",
    "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#c2c2c2",
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": "#e7e7e7", "axes.axisbelow": True,
    "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED,
    "legend.frameon": False, "figure.constrained_layout.use": True,
})


def save(figure: plt.Figure, name: str) -> None:
    """Keep a copy for the README and the report."""
    folder = RESULTS / "figures"
    folder.mkdir(exist_ok=True)
    figure.savefig(folder / f"{name}.png", dpi=160)
