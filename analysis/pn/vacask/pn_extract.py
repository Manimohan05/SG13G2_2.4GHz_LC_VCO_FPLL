#!/usr/bin/env python3
"""VCO phase noise from a VACASK transient-noise run, against its noiseless control.

Why this script exists
----------------------
`vco_osc.sim` produces two transients of the same oscillator over the same
interval:

    quiet.raw   noise sources OFF - the numerical floor of the integrator
    noisy.raw   noise sources ON  - floor + real device noise

Phase noise is only believable where the noisy run sits **well above** the quiet
one. Where the two meet, the number being reported is the simulator's own
truncation error, not the circuit. The first attempt at this measurement never
ran the control, which is precisely why its 3 MHz and 10 MHz rows had to be
withdrawn - see FINDINGS.md.

Method, per raw file
--------------------
Identical to analysis/pll/phasenoise.py, applied to the differential tank
voltage instead of a logic output:

    v_d(t)   = v(OUTp) - v(OUTn)
    t_k      rising crossings of v_d through 0, linearly interpolated
    T0, t00  least-squares fit of t_k against k      -> f_osc = 1/T0
    r_k      = t_k - (t00 + k*T0)                    TIE, seconds
    phi_k    = 2*pi*r_k/T0                           phase error, radians
    S_phi    Welch PSD of phi_k sampled at f_osc
    L(f)     = S_phi(f)/2                            SSB, dBc/Hz

phi_k is indexed by cycle number, so its sample rate is f_osc and the FFT axis
is offset frequency directly.

The window-independence test
----------------------------
Every result is reported at several FFT lengths. This is not redundancy - it is
the validation. A genuine noise density cannot depend on segment length. The
ngspice-transient numbers this project used to quote moved by tens of dB with
the window (analysis/loop/binwidth_test.py); if the VACASK result holds still
across the same sweep, that is the positive evidence that it is real noise.

Memory
------
noisy.raw runs to several GB. The file is memory-mapped and crossings are found
in chunks, so peak RSS stays near zero regardless of file size.

    python3 pn_extract.py                      # both raws, default offsets
    python3 pn_extract.py --raw noisy.raw      # one file
"""
import argparse
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CHUNK = 1 << 22          # records per chunk when scanning for crossings
OFFSETS = (1e5, 3e5, 1e6, 3e6, 1e7, 3e7)
NFFTS = (2048, 4096, 8192)


# ---------------------------------------------------------------- raw reading
def read_header(path):
    """Parse a VACASK/SPICE3 binary raw header.

    Returns (names, n_vars, n_points, data_offset, complex_flag).

    `No. Points` is written as a blank padded field and only filled in on a
    clean exit, so a killed run leaves it empty. When that happens the count is
    recovered from the file size instead.
    """
    names, n_vars, n_points, is_complex = [], None, None, False
    with open(path, "rb") as f:
        while True:
            line = f.readline()
            if not line:
                raise ValueError(f"{path}: no 'Binary:' marker found")
            text = line.decode("ascii", "replace").strip()
            if text.startswith("Flags:"):
                is_complex = "complex" in text.lower()
            elif text.startswith("No. Variables:"):
                n_vars = int(text.split(":", 1)[1])
            elif text.startswith("No. Points:"):
                field = text.split(":", 1)[1].strip()
                n_points = int(field) if field else None
            elif text.startswith("Variables:"):
                for _ in range(n_vars):
                    parts = f.readline().decode("ascii", "replace").split()
                    names.append(parts[1])
            elif text.startswith("Binary:"):
                return names, n_vars, n_points, f.tell(), is_complex


def open_raw(path):
    """Memory-map a raw file. Returns (names, memmap[n_points, n_vars]).

    Trailing all-zero records from an interrupted write are trimmed: a valid
    transient never revisits t = 0 after its first row.
    """
    names, n_vars, n_points, offset, is_complex = read_header(path)
    if is_complex:
        raise ValueError(f"{path}: complex raw not supported here")

    width = n_vars * 8
    avail = (os.path.getsize(path) - offset) // width
    if n_points is None or n_points > avail:
        n_points = avail

    mm = np.memmap(path, dtype=np.float64, mode="r",
                   offset=offset, shape=(n_points, n_vars))

    # trim the zero-padded tail of a killed run by binary-searching the last
    # strictly increasing time value
    if n_points > 1 and mm[n_points - 1, 0] <= mm[0, 0]:
        lo, hi = 0, n_points - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if mm[mid, 0] > mm[0, 0]:
                lo = mid
            else:
                hi = mid - 1
        n_points = lo + 1
        mm = mm[:n_points]
        print(f"    (interrupted run: trimmed to {n_points:,} valid records)")

    return names, mm


# ---------------------------------------------------- crossings, chunk-safe
def rising_crossings(mm, ip, i_n):
    """Interpolated rising zero crossings of v(OUTp) - v(OUTn), streamed.

    Chunks overlap by one record so a crossing that straddles a chunk boundary
    is found exactly once.
    """
    n = mm.shape[0]
    out = []
    start = 0
    while start < n - 1:
        stop = min(start + CHUNK, n)
        t = np.asarray(mm[start:stop, 0], dtype=np.float64)
        vd = (np.asarray(mm[start:stop, ip], dtype=np.float64)
              - np.asarray(mm[start:stop, i_n], dtype=np.float64))
        below, above = vd[:-1] < 0.0, vd[1:] >= 0.0
        idx = np.flatnonzero(below & above)
        if idx.size:
            dv = vd[idx + 1] - vd[idx]
            frac = np.where(dv != 0.0, -vd[idx] / dv, 0.5)
            out.append(t[idx] + frac * (t[idx + 1] - t[idx]))
        start = stop - 1          # overlap one record
    if not out:
        raise ValueError("no rising crossings found - is the oscillator running?")
    return np.concatenate(out)


# ------------------------------------------------------------------- spectrum
def welch(x, fs, nfft):
    """One-sided PSD, Hann window, 50 % overlap, segment means removed."""
    w = np.hanning(nfft)
    step = nfft // 2
    acc = np.zeros(nfft // 2 + 1)
    nseg = 0
    for s in range(0, len(x) - nfft + 1, step):
        seg = x[s:s + nfft]
        acc += np.abs(np.fft.rfft((seg - seg.mean()) * w)) ** 2
        nseg += 1
    if nseg == 0:
        return None, None, 0
    acc /= nseg
    return (np.fft.rfftfreq(nfft, 1.0 / fs),
            acc * 2.0 / (fs * (w ** 2).sum()),
            nseg)


def phase_sequence(path):
    """-> (f_osc, phi[k], diagnostics dict) for one raw file."""
    print(f"  reading {os.path.basename(path)} "
          f"({os.path.getsize(path) / 1024**3:.2f} GB)")
    names, mm = open_raw(path)
    try:
        ip, i_n = names.index("OUTp"), names.index("OUTn")
    except ValueError:
        raise ValueError(f"{path}: need OUTp and OUTn, have {names}")

    te = rising_crossings(mm, ip, i_n)
    k = np.arange(len(te), dtype=np.float64)
    T0, t00 = np.linalg.lstsq(np.vstack([k, np.ones_like(k)]).T, te,
                              rcond=None)[0]
    resid = te - (t00 + k * T0)
    phi = 2.0 * np.pi * resid / T0

    diag = dict(cycles=len(te),
                span=te[-1] - te[0],
                f_osc=1.0 / T0,
                tie_rms=resid.std())
    print(f"    cycles {diag['cycles']:,}   span {diag['span']*1e6:.4f} us   "
          f"f_osc {diag['f_osc']/1e9:.4f} GHz   TIE rms {diag['tie_rms']*1e12:.3f} ps")
    return 1.0 / T0, phi, diag


def curves(f_osc, phi):
    """-> {nfft: (freq, L_dBc)} over NFFTS that fit in the record."""
    out = {}
    for nfft in NFFTS:
        f, S, nseg = welch(phi, f_osc, nfft)
        if f is None:
            continue
        out[nfft] = (f, 10.0 * np.log10(np.maximum(S / 2.0, 1e-300)), nseg)
    return out


def at(freq, L, target):
    return L[int(np.argmin(np.abs(freq - target)))]


def label(f):
    return f"{f/1e3:.0f} kHz" if f < 1e6 else f"{f/1e6:.0f} MHz"


# ------------------------------------------------------- asymptote fit
FIT_LO, FIT_HI, MIN_BIN = 1e6, 1e8, 3


def asymptote(curves):
    """Least-squares 1/f^2 fit, which is how L(1 MHz) should actually be read.

    Reading a single bin is a bad estimator here. With only 4-22 Welch segments
    each bin is chi-squared with 2*nseg degrees of freedom, so neighbouring bins
    scatter by several dB - the raw slope between adjacent bins swings between
    +25 and -58 dB/decade purely from that variance.

    Two bins are excluded outright. Bin 0 is DC and bin 1 carries whatever the
    least-squares detrend of phi left behind, so both sit far above the true
    curve; MIN_BIN = 3 keeps clear of them. The band stops at 100 MHz because
    the buffer's white phase noise starts to flatten the curve above that, and
    a 1/f^2 fit through a flattening tail biases low.

    Fitting the whole decade instead averages the scatter down and returns the
    slope as evidence: if the fitted slope comes back at -20 dB/decade, the band
    really is the thermal 1/f^2 region and extrapolating to 1 MHz is justified.
    """
    out = {}
    for nfft, (f, L, _) in sorted(curves.items()):
        j = np.arange(len(f))
        m = (j >= MIN_BIN) & (f >= FIT_LO) & (f <= FIT_HI)
        if m.sum() < 8:
            continue
        x, y = np.log10(f[m]), L[m]
        slope, icept = np.linalg.lstsq(
            np.vstack([x, np.ones_like(x)]).T, y, rcond=None)[0]
        resid = y - (slope * x + icept)
        out[nfft] = dict(slope=slope, l1=slope * 6.0 + icept,
                         resid=resid.std(), npts=int(m.sum()))
    return out


def physics(l1, f_osc):
    """Leeson noise factor and FOM implied by an L(1 MHz) figure."""
    k_b, q, r_p, v_d, p_core = 1.380649e-23, 16.91, 989.0, 0.7785, 714.7e-6
    p_sig = v_d ** 2 / (2 * r_p)
    l_f1 = 10 * np.log10((2 * k_b * 300.15 / p_sig)
                         * (f_osc / (2 * q * 1e6)) ** 2)
    return (l_f1, 10 ** ((l1 - l_f1) / 10),
            l1 - 20 * np.log10(f_osc / 1e6) + 10 * np.log10(p_core / 1e-3))


# ----------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__,
            formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw", action="append",
                    help="raw file(s); default noisy.raw and quiet.raw")
    ap.add_argument("--save", default=os.path.join(HERE, "pn_curves.npz"),
                    help="where to write the extracted curves")
    a = ap.parse_args()

    targets = a.raw or [os.path.join(HERE, "noisy.raw"),
                        os.path.join(HERE, "quiet.raw")]
    targets = [t for t in targets if os.path.isfile(t)]
    if not targets:
        sys.exit("no raw files found - has vco_osc.sim run?")

    print("=" * 74)
    print("  VCO PHASE NOISE - VACASK transient noise vs noiseless control")
    print("=" * 74)

    res = {}
    for path in targets:
        tag = "noisy" if "noisy" in os.path.basename(path) else "quiet"
        f_osc, phi, diag = phase_sequence(path)
        res[tag] = dict(curves=curves(f_osc, phi), diag=diag)
        print()

    # ---- window independence, the validation that the number is real noise
    for tag in ("noisy", "quiet"):
        if tag not in res:
            continue
        print(f"  {tag.upper()} - L(f) vs FFT length "
              f"(a real noise density must not move)")
        head = "    " + f"{'nfft':>7}{'bin':>11}{'segs':>6}"
        for ft in OFFSETS:
            head += f"{label(ft):>11}"
        print(head)
        for nfft, (f, L, nseg) in sorted(res[tag]["curves"].items()):
            row = f"    {nfft:>7}{f[1]/1e3:>9.0f} kHz{nseg:>6}"
            for ft in OFFSETS:
                row += f"{at(f, L, ft):>11.1f}"
            print(row)
        print()

    # ---- the margin: where the noisy run is actually measuring the circuit
    if "noisy" in res and "quiet" in res:
        nf = sorted(res["noisy"]["curves"])[-1]
        qf = sorted(res["quiet"]["curves"])[-1]
        fn, Ln, _ = res["noisy"]["curves"][nf]
        fq, Lq, _ = res["quiet"]["curves"][qf]
        print(f"  NOISE MARGIN above the numerical floor  (nfft={nf})")
        print(f"    {'offset':>10}{'noisy':>11}{'quiet':>11}{'margin':>10}   verdict")
        print("    " + "-" * 56)
        for ft in OFFSETS:
            ln, lq = at(fn, Ln, ft), at(fq, Lq, ft)
            m = ln - lq
            v = ("physical" if m > 10 else
                 "marginal" if m > 3 else "FLOOR-LIMITED - do not quote")
            print(f"    {label(ft):>10}{ln:>11.1f}{lq:>11.1f}{m:>+10.1f}   {v}")
        print()
        print("    margin > 10 dB : the floor contributes < 0.4 dB, result is the circuit")
        print("    margin 3-10 dB : floor contributes 0.4-3 dB, quote with the caveat")
        print("    margin < 3 dB  : the run is reporting its own truncation error")
        print()

    # ---- the number itself, from the asymptote rather than from one bin
    if "noisy" in res:
        fit = asymptote(res["noisy"]["curves"])
        if fit:
            print(f"  1/f^2 ASYMPTOTE FIT  (bins >= {MIN_BIN}, "
                  f"{FIT_LO/1e6:.0f}-{FIT_HI/1e6:.0f} MHz)")
            print(f"    {'nfft':>7}{'pts':>7}{'slope':>13}{'L(1MHz)':>11}"
                  f"{'resid':>9}")
            for nfft, v in sorted(fit.items()):
                print(f"    {nfft:>7}{v['npts']:>7}{v['slope']:>10.1f} dB/dec"
                      f"{v['l1']:>11.1f}{v['resid']:>9.1f}")
            l1s = [v["l1"] for v in fit.values()]
            l1 = float(np.mean(l1s))
            slopes = [v["slope"] for v in fit.values()]
            print()
            print(f"    L(1 MHz)           {l1:>8.1f} dBc/Hz")
            print(f"    spread over windows{max(l1s)-min(l1s):>8.1f} dB"
                  f"      <- must be small; this is the validation")
            print(f"    fitted slope       {float(np.mean(slopes)):>8.1f} dB/dec"
                  f"  <- -20 means pure thermal 1/f^2")

            f_osc = res["noisy"]["diag"]["f_osc"]
            l_f1, fac, fom = physics(l1, f_osc)
            print()
            print(f"    Leeson floor (F=1) {l_f1:>8.1f} dBc/Hz")
            print(f"    implied F          {fac:>8.1f}"
                  f"         <- cross-coupled pairs run 2..8")
            print(f"    FOM                {fom:>8.1f} dBc/Hz"
                  f"  <- 130nm LC-VCOs: -178..-190")
            print()

    np.savez(a.save, **{f"{tag}_{nfft}": np.vstack([c[0], c[1]])
                        for tag, r in res.items()
                        for nfft, c in r["curves"].items()})
    print(f"  curves saved to {a.save}")
    print("=" * 74)


if __name__ == "__main__":
    main()
