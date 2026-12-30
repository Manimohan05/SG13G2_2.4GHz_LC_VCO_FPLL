#!/usr/bin/env python3
"""
PLL closed-loop results - one script, three figures
===================================================

Replaces plot_vctrl_transient.py, plot_phase_noise_settled.py and
plot_reference_spur.py, which duplicated the raw reader, the edge detector
and the style block between them.

    python3 plot_pll_results.py /path/to/pll.raw [-o OUTDIR]

Produces, in OUTDIR (default: ./figures next to this script):

    pll_vctrl_transient.{png,pdf}   lock behaviour of v(xpll.vctrl)
    pll_phase_noise.{png,pdf}       L(f) from CLK_OUT edge timing
    pll_reference_spur.{png,pdf}    spur level at the reference offset

Why one script
--------------
Each of the three old scripts hard-coded its own settled window. On a 100 us
run plot_phase_noise_settled.py analysed 55-75 us - a fifth of the data - and
reported -104.7 dBc/Hz at 1 MHz where the full window gives -110.5. That
window was sized for the older 40 us runs and never revisited.

The gap is a resolution artefact, not a disagreement between methods. Welch
with nperseg = N/8 over 20 us of a 2.448 GHz carrier gave 400 kHz bins, so a
1 MHz offset lands on bin 2.5. The period-jitter form divides by f^2, which
amplifies the error at low bin index. Both formulations agree once the bins
fall below about 150 kHz:

      window       bin      period-jitter   direct phase
      55-75 us     400 kHz     -104.7          -99.0
      40-90 us     160 kHz     -110.6         -110.6
      20-100 us    100 kHz     -110.6         -110.5

So this script locates the settled window from the data rather than assuming
it, and declines to quote any offset whose bin width cannot support it.

Phase noise comes from the time-interval error directly,

    phi[k] = 2*pi*(t_k - t0 - k*T0)/T0 ,    L(f) = S_phi(f)/2

which is algebraically identical to the period-jitter route
L = f0^4 * S_dT(f) / (2 f^2) but needs no division by f^2.
"""
import os
import argparse
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
from scipy.signal import welch
import scienceplots  # noqa: F401

# ---- palette, matching the other figures in this repository --------------
C_LINE = "#C0143C"      # crimson - primary trace
C_SPEC = "#F5A623"      # amber   - spec / annotation markers
C_VCTRL = "#0E7490"     # teal    - control voltage
C_SETTLE = "#15803D"    # green   - settled level
C_LOCK = "#B45309"      # amber   - lock-time marker
C_BAND = "#D97706"      # amber   - tolerance band fill
C_REF = "#2563EB"       # blue    - published reference level

STYLE = ["science", "no-latex"]
FIGSIZE = (3.5, 2.5)
RC = {"figure.dpi": 300, "axes.grid": True, "grid.alpha": 0.4,
      "legend.frameon": False}


# ---------------------------------------------------------------- raw file
def read_raw(path):
    """Minimal ngspice binary rawfile reader (real values, single plot)."""
    with open(path, "rb") as fh:
        raw = fh.read()
    i = raw.find(b"Binary:\n")
    if i < 0:
        raise ValueError(path + ": not a binary ngspice rawfile")
    hdr = raw[:i].decode("latin-1")
    body = raw[i + 8:]
    lines = hdr.splitlines()

    def field(key):
        return next(l for l in lines if l.startswith(key)).split(":")[1]

    nv = int(field("No. Variables"))
    npts = int(field("No. Points"))
    k = lines.index("Variables:")
    names = []
    for l in lines[k + 1:k + 1 + nv]:
        names.append(l.split("\t")[2] if "\t" in l else l.split()[1])
    d = np.frombuffer(body, dtype=np.float64, count=npts * nv)
    return names, d.reshape(npts, nv)


def column(names, d, *candidates):
    low = [n.lower() for n in names]
    for c in candidates:
        if c.lower() in low:
            return d[:, low.index(c.lower())]
    raise KeyError("none of " + str(candidates) + " found in the rawfile")


# ------------------------------------------------------------ measurement
def rising_edges(t, v, vth=None):
    """Threshold crossings, linearly interpolated between stored points."""
    if vth is None:
        vth = 0.5 * (v.max() + v.min())
    i = np.flatnonzero((v[:-1] < vth) & (v[1:] >= vth))
    frac = (vth - v[i]) / (v[i + 1] - v[i])
    return t[i] + frac * (t[i + 1] - t[i])


def find_settled(t, vctrl, tol_frac=0.02):
    """Last time VCTRL is outside tol_frac of its final mean -> lock time."""
    final = vctrl[t > t[-1] * 0.8].mean()
    tol = abs(final) * tol_frac
    # average over ~0.5 us so per-cycle ripple does not trip the test.
    # mode="valid" - "same" tapers at both ends of the array, which drags the
    # last samples below tolerance and reports lock at the end of the run.
    nb = max(1, int(len(t) * 0.5e-6 / (t[-1] - t[0])))
    sm = np.convolve(vctrl, np.ones(nb) / nb, mode="valid")
    ts = t[nb - 1:]
    bad = np.flatnonzero(np.abs(sm - final) > tol)
    return (ts[bad[-1]] if len(bad) else t[0]), final


def spur_level(te, f_target, span=0.05):
    """
    Discrete spur in dBc, which is NOT the phase-noise density at that offset.

    A tone of peak phase deviation phi_pk puts sidebands at 20*log10(phi_pk/2)
    relative to the carrier. Welch returns a density in dBc/Hz and cannot be
    read as a spur level, so the tone amplitude is taken from a plain FFT.
    """
    k = np.arange(len(te))
    design = np.vstack([k, np.ones_like(k)]).T
    T0, t0 = np.linalg.lstsq(design, te, rcond=None)[0]
    phi = 2 * np.pi * (te - (t0 + k * T0)) / T0
    phi = phi - phi.mean()
    w = np.hanning(len(phi))
    cg = w.sum() / len(phi)
    amp = 2.0 * np.abs(np.fft.rfft(phi * w)) / (len(phi) * cg)
    f = np.fft.rfftfreq(len(phi), T0)
    sb = 20 * np.log10(np.maximum(amp, 1e-30) / 2.0)   # sideband level, dBc
    sel = (f > f_target * (1 - span)) & (f < f_target * (1 + span))
    if not sel.any():
        return None, None, f[1:], sb[1:]
    j = np.argmax(amp[sel])
    return f[sel][j], sb[sel][j], f[1:], sb[1:]


def phase_noise(te, nseg=1):
    """L(f) from time-interval error. Returns f, L, f0, jitter, bin width.

    nseg = 1 (a single periodogram) is the default, not Welch averaging.
    Welch averages segments to beat down RANDOM noise, but an ngspice
    transient integrates no device noise at all - the spectrum here is
    purely deterministic delta-sigma tones and spur skirts, so there is
    nothing to average and the 8x loss of resolution buys nothing. With
    nseg segments the bin is nseg/window; nseg=1 gives 1/window.

    On a 27 us settled window that is 37 kHz rather than 296 kHz. Pass
    nseg=2 as a cross-check: if the two disagree by more than about a dB
    the record is not stationary and the analysis window is wrong.
    """
    k = np.arange(len(te))
    design = np.vstack([k, np.ones_like(k)]).T
    T0, t0 = np.linalg.lstsq(design, te, rcond=None)[0]
    f0 = 1.0 / T0
    tie = te - (t0 + k * T0)
    phi = 2 * np.pi * tie / T0
    nper = max(64, len(phi) // nseg)
    f, S = welch(phi, fs=f0, nperseg=nper, window="hann",
                 scaling="density", noverlap=nper // 2)
    L = 10 * np.log10(np.maximum(S[1:] / 2.0, 1e-300))
    return f[1:], L, f0, tie.std(), f[1]


def tones(te, f_lo=1e5, f_hi=12e6, n=12):
    """Dominant DISCRETE tones, integrated over +-2 bins, in dBc.

    This - not L(f) - is the honest readout of an ngspice transient. The
    simulator integrates no device noise, so the spectrum is a LINE
    spectrum: finer bins do not converge on a noise density, they just
    resolve the lines and read near-nothing between them. Measured on the
    v1 100 us run, L(100 kHz) reads -86.0, -95.2 or -111.4 dBc/Hz purely
    according to bin width. An integrated tone level does not move.
    """
    k = np.arange(len(te))
    design = np.vstack([k, np.ones_like(k)]).T
    T0, t0 = np.linalg.lstsq(design, te, rcond=None)[0]
    phi = 2 * np.pi * (te - (t0 + k * T0)) / T0
    f, S = welch(phi, fs=1.0 / T0, nperseg=len(phi), window="hann",
                 scaling="density", noverlap=0)
    df = f[1]
    m = (f >= f_lo) & (f <= f_hi)
    out, seen = [], []
    for i in np.argsort(S[m])[::-1]:
        fo = f[m][i]
        if any(abs(fo - x) < 5 * df for x in seen):
            continue
        seen.append(fo)
        j = np.argmin(np.abs(f - fo))
        pw = S[max(0, j - 2):j + 3].sum() * df
        out.append((fo, 10 * np.log10(max(pw / 2.0, 1e-300))))
        if len(out) >= n:
            break
    return sorted(out, key=lambda z: -z[1])


def at(f, L, f_target):
    return L[np.argmin(np.abs(f - f_target))]


# ----------------------------------------------------------------- figures
def fig_vctrl(t, vctrl, t_lock, settled, out):
    with plt.style.context(STYLE):
        plt.rcParams.update(RC)
        fig, ax = plt.subplots(figsize=FIGSIZE)
        s = max(1, len(t) // 4000)
        ax.plot(t[::s] * 1e6, vctrl[::s], color=C_VCTRL, lw=0.8, zorder=3)
        ax.axhline(settled, color=C_SETTLE, lw=0.9, ls="--", zorder=4,
                   label="settled {:.4f} V".format(settled))
        ax.axvline(t_lock * 1e6, color=C_LOCK, lw=0.9, ls=":", zorder=4,
                   label="lock {:.1f} us".format(t_lock * 1e6))
        ax.fill_between([t_lock * 1e6, t[-1] * 1e6], settled * 0.98,
                        settled * 1.02, color=C_BAND, alpha=0.15, zorder=1)
        ax.set_xlabel("time (us)")
        ax.set_ylabel("$V_{\\mathrm{CTRL}}$ (V)", color=C_VCTRL)
        ax.legend(fontsize=5.5, loc="lower right")
        fig.savefig(out + ".png", dpi=600, bbox_inches="tight")
        fig.savefig(out + ".pdf", bbox_inches="tight")
        plt.close(fig)


# Fixed axis limits. Without these matplotlib autoscales each run to its own
# data, so the published and current spectra came out on different axes and
# could not be compared by eye - the September figure started at ~400 kHz and
# bottomed at -160 dBc/Hz, the November one at 10 kHz and -200. Pinning them
# costs nothing and makes every figure this script writes comparable with
# every other. Override with --free-axes if a run falls outside them.
PN_XLIM = (1e4, 1.5e9)
PN_YLIM = (-200.0, -30.0)
SPUR_XLIM = (1e4, 1.5e9)
SPUR_YLIM = (-180.0, 10.0)


def fig_phase_noise(f, L, marks, out, pin=True):
    with plt.style.context(STYLE):
        plt.rcParams.update(RC)
        fig, ax = plt.subplots(figsize=FIGSIZE)
        ax.semilogx(f, L, color=C_LINE, lw=1.4, zorder=4)
        for foff, val in marks:
            ax.plot(foff, val, "o", ms=3, color=C_SPEC, zorder=5)
            # Deliberately not "dBc/Hz": this is the continuum of a
            # transient's timing-error spectrum.  An ngspice transient
            # integrates no device noise, so the level between the tones is
            # deterministic leakage divided among the chosen bins and moves
            # ~17 dB with window and estimator (see the module docstring and
            # README section 9.4).  The device-noise budget, -107.2 dBc/Hz at
            # 1 MHz, is a different quantity and comes from
            # analysis/loop/pll_phase_noise.py.
            ax.annotate("{:.1f} @ {:g} MHz\nestimator-dependent"
                        .format(val, foff / 1e6),
                        (foff, val), textcoords="offset points",
                        xytext=(-10, -36), fontsize=5.5, color=C_SPEC,
                        ha="center", zorder=6,
                        arrowprops=dict(arrowstyle="-", lw=0.6,
                                        color=C_SPEC, alpha=0.8))
        if pin:
            ax.set_xlim(*PN_XLIM)
            ax.set_ylim(*PN_YLIM)
        ax.set_xlabel("offset frequency (Hz)")
        ax.set_ylabel("$\\mathcal{L}(f)$ (dBc/Hz)", color=C_LINE)
        ax.xaxis.set_major_formatter(ticker.EngFormatter(sep=" "))
        fig.savefig(out + ".png", dpi=600, bbox_inches="tight")
        fig.savefig(out + ".pdf", bbox_inches="tight")
        plt.close(fig)


def fig_spur(f, L, fref, spur, published, out, pin=True):
    with plt.style.context(STYLE):
        plt.rcParams.update(RC)
        fig, ax = plt.subplots(figsize=FIGSIZE)
        ax.semilogx(f, L, color=C_LINE, lw=1.0, zorder=3)
        ax.plot(fref, spur, "o", ms=3.5, color=C_SPEC, zorder=5)
        ax.annotate("{:.1f} dBc".format(spur), (fref, spur),
                    textcoords="offset points", xytext=(20, 20),
                    fontsize=6, color=C_SPEC, zorder=6,
                    arrowprops=dict(arrowstyle="-", lw=0.6,
                                    color=C_SPEC, alpha=0.8))
        if published is not None:
            ax.axhline(published, color=C_REF, lw=0.9, ls=":", zorder=2,
                       label="published {:.1f} dBc".format(published))
            ax.legend(fontsize=5.5, loc="upper right")
        if pin:
            ax.set_xlim(*SPUR_XLIM)
            ax.set_ylim(*SPUR_YLIM)
        ax.set_xlabel("offset from carrier (Hz)")
        ax.set_ylabel("spur level (dBc)", color=C_LINE)
        ax.xaxis.set_major_formatter(ticker.EngFormatter(sep=" "))
        fig.savefig(out + ".png", dpi=600, bbox_inches="tight")
        fig.savefig(out + ".pdf", bbox_inches="tight")
        plt.close(fig)


# -------------------------------------------------------------------- main
def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("raw", help="ngspice binary rawfile from the PLL testbench")
    ap.add_argument("-o", "--outdir",
                default=os.path.normpath(os.path.join(
                    here, "..", "..", "..", "images", "results")))
    ap.add_argument("--fref", type=float, default=10e6,
                    help="reference frequency, default 10 MHz")
    ap.add_argument("--published-spur", type=float, default=-40.2,
                    help="level drawn as the published reference line")
    ap.add_argument("--offsets", default="1e5,3e5,1e6,3e6,1e7")
    ap.add_argument("--free-axes", action="store_true",
                    help="autoscale each figure instead of using the fixed "
                         "limits; the fixed limits are what make the published "
                         "and current runs comparable, so only use this if a "
                         "run falls outside them")
    args = ap.parse_args()
    os.makedirs(args.outdir, exist_ok=True)

    names, d = read_raw(args.raw)
    t = d[:, 0]
    vctrl = column(names, d, "v(xpll.vctrl)", "v(vctrl)")
    clk = column(names, d, "v(clk_out)", "v(fout)")

    t_lock, settled = find_settled(t, vctrl)
    t0 = min(t_lock * 1.3, t[0] + 0.3 * (t[-1] - t[0]))
    m = t >= t0

    print("  file      : " + os.path.basename(args.raw))
    print("  span      : {:.1f} - {:.1f} us, {:,} points".format(
        t[0] * 1e6, t[-1] * 1e6, len(t)))
    print("  lock      : {:.2f} us,  settled {:.5f} V".format(
        t_lock * 1e6, settled))
    print("  analysed  : {:.1f} - {:.1f} us".format(t0 * 1e6, t[-1] * 1e6))

    te = rising_edges(t[m], clk[m])
    f, L, f0, jit, binw = phase_noise(te)
    f2, L2, _, _, binw2 = phase_noise(te, nseg=2)
    print("  carrier   : {:.6f} GHz, {:,} edges".format(f0 / 1e9, len(te)))
    print("  TIE rms   : {:.2f} ps  (absolute, over the analysed window)"
          .format(jit * 1e12))
    print("  period jit: {:.2f} ps rms  (cycle-to-cycle, window independent)"
          .format(np.diff(te).std() * 1e12))
    print("  bin width : {:.1f} kHz  (periodogram; 2-segment cross-check"
          " at {:.1f} kHz)".format(binw / 1e3, binw2 / 1e3))

    marks = []
    print("\n  deterministic content at each offset - NOT phase noise:")
    print("  a transient integrates no device noise, so this is a LINE")
    print("  spectrum: these values move with bin width. Use the")
    print("  integrated tones below, and the noise budget for L(f).")
    print("\n  {:>10}  {:>16}".format("offset", "S_phi/2"))
    for s in args.offsets.split(","):
        foff = float(s)
        label = ("{:.0f} kHz".format(foff / 1e3) if foff < 1e6
                 else "{:.0f} MHz".format(foff / 1e6))
        if foff < 3 * binw:
            print("  {:>10}  {:>9}   (bin {:.0f} kHz too coarse)".format(
                label, "--", binw / 1e3))
            continue
        val = at(f, L, foff)
        chk = at(f2, L2, foff)
        flag = "" if abs(val - chk) < 1.0 else "   <- 2-seg says {:.1f}".format(chk)
        print("  {:>10}  {:>9.1f} dBc/Hz{}".format(label, val, flag))
    # `marks` is deliberately left empty, so the figure carries no number.
    # The level printed above is the CONTINUUM of a transient's timing-error
    # spectrum - the row README section 9.4 lists as "not a valid quantity".
    # It stays in this console table, where the three lines of warning above
    # travel with it, and off the figure, where they do not: a reader seeing
    # "-124.9 dBc/Hz @ 1 MHz" in a box next to a -107.2 dBc/Hz device-noise
    # budget will compare the two, and the caption cannot stop them.
    #
    # plot_pn_comparison.py does annotate its two curves, and that is the
    # one place it is defensible: both runs go through one estimator there,
    # so the 29.5 dB between them is a real like-for-like result even though
    # neither absolute level is a density.

    f_spur, spur, f_sb, sb = spur_level(te, args.fref)
    if f_spur is None:
        print("\n  reference spur : not resolvable - the record is too short")
        print("                   (need several reference periods of settled data)")
    else:
        print("\n  reference spur : {:.1f} dBc at {:.4f} MHz".format(
              spur, f_spur / 1e6))

    print("\n  dominant discrete tones (integrated, resolution independent)")
    print("  {:>12}  {:>10}".format("frequency", "level"))
    for fo, lvl in tones(te)[:8]:
        print("  {:>9.4f} MHz  {:>7.1f} dBc".format(fo / 1e6, lvl))

    fig_vctrl(t, vctrl, t_lock, settled,
              os.path.join(args.outdir, "pll_vctrl_transient"))
    fig_phase_noise(f, L, marks,
                    os.path.join(args.outdir, "pll_phase_noise"),
                    pin=not args.free_axes)
    nfig = 2
    if f_spur is not None:
        fig_spur(f_sb, sb, f_spur, spur, args.published_spur,
                 os.path.join(args.outdir, "pll_reference_spur"),
                 pin=not args.free_axes)
        nfig = 3
    print("\n  wrote {} figures (png + pdf) to ".format(nfig) + args.outdir)


if __name__ == "__main__":
    main()
