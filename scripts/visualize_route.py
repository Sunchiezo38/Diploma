"""
visualize_route.py
==================
Two visualisation figures for DJ route seed=54 (diploma presentation).

Output:
  outputs/figures/route_energy_arc_seed54.png
  outputs/figures/route_transition_map_seed54.png
"""
import warnings
warnings.filterwarnings("ignore")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import pandas as pd
from pathlib import Path

ROOT    = Path(__file__).resolve().parent.parent
FIG_DIR = ROOT / "outputs" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

# ── Paths ──────────────────────────────────────────────────────────────────
ROUTE_CSV  = ROOT / "outputs/tables/selfmade_transition_v6_15_seed54_route.csv"
STYLE_CSV  = ROOT / "outputs/tables/selfmade_transition_effects_style_diag.csv"
CONT_CSV   = ROOT / "outputs/tables/selfmade_transition_effects_continuity.csv"

# ── Colours ────────────────────────────────────────────────────────────────
EFFECT_COLORS = {
    "vinyl_scratch": "#9B59B6",
    "impact":        "#E74C3C",
    "whoosh":        "#1ABC9C",
    "riser":         "#F39C12",
    "drum_roll":     "#2ECC71",
    "":              "#95A5A6",
}
EFFECT_LABELS = {
    "vinyl_scratch": "vinyl scratch",
    "impact":        "impact",
    "whoosh":        "whoosh",
    "riser":         "riser",
    "drum_roll":     "drum roll",
    "":              "no effect",
}

# ── Helpers ────────────────────────────────────────────────────────────────
def short_label(title: str, maxlen: int = 11) -> str:
    """ASCII-safe short label from track title."""
    t = str(title)
    t = t.replace(".mp3", "").replace(".wav", "")
    if " - " in t:
        t = t.split(" - ")[0].strip()
    # keep only printable ASCII
    t = "".join(c for c in t if 32 <= ord(c) < 128).strip()
    return (t[:maxlen] + "…") if len(t) > maxlen else (t or "Track")


# ── Load data ──────────────────────────────────────────────────────────────
route_df = pd.read_csv(ROUTE_CSV, encoding="utf-8-sig")
style_df = pd.read_csv(STYLE_CSV, encoding="utf-8")
cont_df  = pd.read_csv(CONT_CSV,  encoding="utf-8")

N = len(route_df)  # 7 transitions

# 8 track energies and labels
track_E  = ([float(route_df.iloc[0]["A_energy"])] +
            [float(r["B_energy"]) for _, r in route_df.iterrows()])
track_L  = ([short_label(str(route_df.iloc[0]["A_title"]))] +
            [short_label(str(r["B_title"])) for _, r in route_df.iterrows()])

effects  = list(style_df["effect_type"].fillna(""))
eff_pres = list(style_df["eff_pre_roll"].astype(float))

# ── Build mix timeline ─────────────────────────────────────────────────────
pieces   = cont_df.to_dict("records")
segments = []
t        = 0.0
step_i   = 0
pi       = 0

while pi < len(pieces):
    p    = pieces[pi]
    kind = p["kind"]
    h    = float(p["heard_sec"])

    if kind == "intro":
        segments.append(dict(t0=t, t1=t+h, kind="intro",
                             energy=track_E[0], label=track_L[0],
                             step=None, effect=""))
        t += h + 0.02;  pi += 1

    elif kind == "trans_a":
        pb     = pieces[pi + 1]
        bh     = float(pb["heard_sec"])
        ep     = eff_pres[step_i] if step_i < N else 6.0
        fade   = max(0.1, h - ep)
        tdur   = h + bh - fade
        eff    = effects[step_i] if step_i < N else ""
        segments.append(dict(t0=t, t1=t+tdur, kind="trans",
                             energy=track_E[step_i], energy_b=track_E[step_i+1],
                             label=track_L[step_i+1], step=step_i, effect=eff))
        t     += tdur + 0.02;  step_i += 1;  pi += 2

    elif kind == "body":
        segments.append(dict(t0=t, t1=t+h, kind="body",
                             energy=track_E[step_i], label=track_L[step_i],
                             step=step_i, effect=""))
        t += h + 0.02;  pi += 1

    elif kind == "outro":
        segments.append(dict(t0=t, t1=t+h, kind="outro",
                             energy=track_E[-1], label=track_L[-1],
                             step=None, effect=""))
        t += h;  pi += 1
    else:
        pi += 1

total_dur = t
print(f"Mix timeline built: {total_dur:.1f}s  ({len(segments)} segments)")


# ═══════════════════════════════════════════════════════════════════════════
# GRAPH 1 — Energy Arc
# ═══════════════════════════════════════════════════════════════════════════
fig1, ax1 = plt.subplots(figsize=(12, 6))
fig1.patch.set_facecolor("white")

# Build smooth (t, energy) curve
t_arr, e_arr = [], []
for seg in segments:
    if seg["kind"] == "trans":
        t_arr += [seg["t0"], seg["t1"]]
        e_arr += [seg["energy"], seg["energy_b"]]
    else:
        t_arr += [seg["t0"], seg["t1"]]
        e_arr += [seg["energy"], seg["energy"]]

t_arr = np.array(t_arr)
e_arr = np.array(e_arr)
e_max = float(e_arr.max())

# Background fill + line
ax1.fill_between(t_arr, 0, e_arr, alpha=0.20, color="#3498DB")
ax1.plot(t_arr, e_arr, color="#2471A3", linewidth=2.2, zorder=4)

# Vertical markers at transition starts + track labels
trans_segs   = [s for s in segments if s["kind"] == "trans"]
legend_seen  = set()
legend_hs    = []

for seg in trans_segs:
    eff   = seg["effect"]
    color = EFFECT_COLORS.get(eff, EFFECT_COLORS[""])
    tm    = seg["t0"]

    ax1.axvline(x=tm, color=color, linewidth=2.0, alpha=0.80,
                linestyle="--", zorder=3)
    ax1.text(tm + 1.0, e_max * 1.12, seg["label"],
             fontsize=8, color=color, rotation=28,
             va="bottom", ha="left", fontweight="bold", zorder=5)

    lbl = EFFECT_LABELS.get(eff, "no effect")
    if lbl not in legend_seen:
        legend_hs.append(mpatches.Patch(color=color, label=lbl))
        legend_seen.add(lbl)

# Track name annotations at body/intro/outro midpoints
for seg in segments:
    if seg["kind"] in ("intro", "body", "outro"):
        tm = (seg["t0"] + seg["t1"]) / 2
        ax1.text(tm, seg["energy"] + e_max * 0.025, seg["label"],
                 fontsize=7.5, ha="center", va="bottom",
                 color="#2C3E50", alpha=0.80)

ax1.set_xlabel("Mix Time (s)", fontsize=11)
ax1.set_ylabel("Track Energy", fontsize=11)
ax1.set_title(
    "DJ Route Energy Arc — seed=54\n"
    "Anchor: Tommee Profitt · 8 tracks · ~291s · structure_aware_v2 + effects",
    fontsize=12, fontweight="bold", pad=12)
ax1.set_xlim(-2, total_dur + 4)
ax1.set_ylim(0, e_max * 1.30)

ax1.legend(handles=legend_hs, title="Effect type",
           loc="lower right", fontsize=9, title_fontsize=9,
           framealpha=0.9)
ax1.grid(axis="x", alpha=0.25, linestyle=":")
ax1.spines["top"].set_visible(False)
ax1.spines["right"].set_visible(False)

plt.tight_layout()
out1 = FIG_DIR / "route_energy_arc_seed54.png"
fig1.savefig(out1, dpi=150, bbox_inches="tight", facecolor="white")
plt.close(fig1)
print(f"Saved: {out1.name}")


# ═══════════════════════════════════════════════════════════════════════════
# GRAPH 2 — Transition Map
# ═══════════════════════════════════════════════════════════════════════════
fig2, ax2 = plt.subplots(figsize=(12, 6))
fig2.patch.set_facecolor("white")

# Metric values
s2_raw  = [float(style_df.iloc[i]["score2"])      for i in range(N)]
ej_raw  = [float(style_df.iloc[i]["energy_jump"]) for i in range(N)]
ep_raw  = [float(style_df.iloc[i]["eff_pre_roll"]) for i in range(N)]

# Normalise to 0-1 for visual comparison
S2_MAX, EJ_MAX, EP_MAX = 1.5, 0.30, 8.0
s2_n = np.array(s2_raw) / S2_MAX
ej_n = np.array(ej_raw) / EJ_MAX
ep_n = np.array(ep_raw) / EP_MAX

x   = np.arange(N)
bw  = 0.24
BAR_ALPHA = 0.87

b1 = ax2.bar(x - bw,  s2_n,  width=bw, label=f"score2  (÷{S2_MAX})",
             color="#3498DB", alpha=BAR_ALPHA, zorder=3)
b2 = ax2.bar(x,        ej_n,  width=bw, label=f"energy_jump  (÷{EJ_MAX})",
             color="#E67E22", alpha=BAR_ALPHA, zorder=3)
b3 = ax2.bar(x + bw,  ep_n,  width=bw, label=f"eff_pre_roll  (÷{EP_MAX}s)",
             color="#27AE60", alpha=BAR_ALPHA, zorder=3)

# Reference line: score2 = 1.20 → normalised = 1.20 / 1.5 = 0.80
thresh_n = 1.20 / S2_MAX
ax2.axhline(y=thresh_n, color="#2980B9", linewidth=1.5,
            linestyle="--", alpha=0.75, zorder=2,
            label=f"score2 threshold (1.20 → {thresh_n:.2f})")

# Value annotations above bars
for xi, v in zip(x - bw, s2_raw):
    ax2.text(xi, s2_raw[int(xi)] / S2_MAX + 0.015, f"{v:.2f}",
             ha="center", va="bottom", fontsize=7, color="#1A5276")
for xi, v in zip(x, ej_raw):
    ax2.text(xi, ej_raw[int(xi)] / EJ_MAX + 0.015, f"{v:.3f}",
             ha="center", va="bottom", fontsize=7, color="#784212")
for xi, v in zip(x + bw, ep_raw):
    ax2.text(xi, ep_raw[int(xi)] / EP_MAX + 0.015, f"{v:.0f}s",
             ha="center", va="bottom", fontsize=7, color="#145A32")

# Effect name badges above each step
for si, eff in enumerate(effects):
    if eff:
        color = EFFECT_COLORS.get(eff, "#95A5A6")
        label = eff.replace("_", "\n")
        ax2.text(si, 1.02, label,
                 ha="center", va="bottom", fontsize=7,
                 color=color, fontweight="bold",
                 bbox=dict(boxstyle="round,pad=0.25", facecolor="white",
                           edgecolor=color, linewidth=1.0, alpha=0.90))

# X-ticks: step number + B track name
xlabels = [f"Step {i+1}\n{track_L[i+1]}" for i in range(N)]
ax2.set_xticks(x)
ax2.set_xticklabels(xlabels, fontsize=8.5)
ax2.set_ylabel("Normalised value  [0–1]", fontsize=11)
ax2.set_title(
    "Transition Metrics — seed=54\n"
    "score2 · energy_jump · eff_pre_roll  (normalised)  |  effects shown above",
    fontsize=12, fontweight="bold", pad=12)
ax2.set_ylim(0, 1.30)
ax2.legend(loc="upper right", fontsize=8.5, framealpha=0.92)
ax2.grid(axis="y", alpha=0.25, linestyle=":")
ax2.spines["top"].set_visible(False)
ax2.spines["right"].set_visible(False)

plt.tight_layout()
out2 = FIG_DIR / "route_transition_map_seed54.png"
fig2.savefig(out2, dpi=150, bbox_inches="tight", facecolor="white")
plt.close(fig2)
print(f"Saved: {out2.name}")

print("\nDone.")
print(f"  {out1}")
print(f"  {out2}")
