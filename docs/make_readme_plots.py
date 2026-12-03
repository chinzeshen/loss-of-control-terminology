"""Redraw the example plots shown in README.md from the current data.

    .venv/bin/python docs/make_readme_plots.py

Runs the notebook's own plotting code (app.ipynb) and saves static PNGs to docs/images/.
Needs the `kaleido` package (in requirements.txt) for image export.
"""
import contextlib
import io
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "images"


def notebook_namespace():
    """Execute the notebook's code cells (setup + plotting functions) and return their variables."""
    os.chdir(ROOT)
    nb = json.loads((ROOT / "app.ipynb").read_text())
    ns = {}
    with contextlib.redirect_stdout(io.StringIO()):
        for cell in nb["cells"]:
            if cell["cell_type"] == "code":
                exec("".join(cell["source"]), ns)
    return ns


def main():
    ns = notebook_namespace()
    dims = ns["CODING_COLS"]
    pick = lambda name: next(c for c in dims if c.startswith(name))
    concrete, model, severe = pick("Concrete"), pick("Model-centric"), pick("Severe")
    OUT.mkdir(parents=True, exist_ok=True)

    fig2 = ns["scatter_2d"](concrete, model, show_labels="off", jitter=0.25, colour_by="time", size=1.8)
    fig2.update_layout(width=1300, height=900)
    fig2.write_image(OUT / "plot_2d_time.png", scale=1)

    fig3 = ns["scatter_3d"](severe, model, concrete, show_labels="off", jitter=0.25,
                            colour_by="jurisdiction", size=1.3)
    fig3.update_layout(width=1100, height=850)
    fig3.write_image(OUT / "plot_3d_jurisdiction.png", scale=1)
    print(f"saved {OUT.relative_to(ROOT)}/plot_2d_time.png and plot_3d_jurisdiction.png")


if __name__ == "__main__":
    main()
