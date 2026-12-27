"""One picture: word error rate against the noise level, from results.json."""

import json

from .config import LEVELS, RUNS

COLOURS = {"tiny": "#f59e0b", "turbo": "#38bdf8"}
NAMES = {"tiny": "Whisper tiny.en", "turbo": "Whisper large-v3-turbo"}


def draw() -> None:
    import matplotlib
    matplotlib.use("Agg")
    from matplotlib import pyplot
    results = json.loads((RUNS / "results.json").read_text(encoding="utf-8"))["batch"]
    pyplot.style.use("dark_background")
    figure, axes = pyplot.subplots(1, 2, figsize=(11, 4.6), sharey=True)
    for axis, noise, title in zip(axes, ("babble", "pink"), ("Babble (6 other voices)", "Pink noise"), strict=True):
        for model, by_scope in results.items():
            found = by_scope.get("test", {})
            points = [(place, found[name]["wer"]) for place, name in
                      enumerate(["clean", *(f"{noise}{level}" for level in LEVELS)]) if name in found]
            if len(points) < 2:
                continue
            x = [p for p, _ in points]
            axis.plot(x, [100 * w["value"] for _, w in points], marker="o", color=COLOURS[model], label=NAMES[model])
            axis.fill_between(x, [100 * w["low"] for _, w in points], [100 * w["high"] for _, w in points],
                              color=COLOURS[model], alpha=0.2, linewidth=0)
            for place, w in points:
                axis.annotate(f"{100 * w['value']:.0f}%", (place, 100 * w["value"]), xytext=(0, 7),
                              textcoords="offset points", ha="center", fontsize=9)
        axis.set_xticks(range(5), ["clean", *(f"{level} dB" for level in LEVELS)])
        axis.set_title(title)
        axis.set_xlabel("signal-to-noise ratio (more noise to the right)")
        axis.grid(axis="y", alpha=0.2)
    axes[0].set_ylabel("word error rate, %")
    axes[0].set_ylim(bottom=0)
    axes[0].legend(frameon=False, loc="upper left")
    figure.suptitle("Word errors against noise, 84 recordings of 27 test speakers, 95% intervals")
    figure.tight_layout()
    figure.savefig(RUNS / "wer-against-noise.png", dpi=150)
    print(RUNS / "wer-against-noise.png")
