"""Curated plots for every block testbench netlisted from Xschem and run."""
import sys, os, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
sys.path.insert(0, "analysis/pll")
from rawread import read_raw as _read_raw
S, OUT = "simulations", "images/blocks"
os.makedirs(OUT, exist_ok=True)

# Which make target produces which raw file, so a missing one says what to run
# instead of raising FileNotFoundError from inside rawread.
MAKES = {
    "tb_BGR_transient.raw": "sim-bgr", "tb_BGR_temp.raw": "sim-bgr",
    "CP_tran.raw": "sim-cp", "tb_CP_LF_tran.raw": "sim-cp",
    "tb_PHASE_FREQ_DET.raw": "sim-pfd",
    "tb_DSM_N_FREQ_DIV.raw": "sim-dsm",
    "tb_LC_VCO_tran.raw": "sim-vco", "LC_VCO_fft.raw": "sim-vco",
}


def read_raw(path):
    if not os.path.exists(path):
        t = MAKES.get(os.path.basename(path))
        sys.exit("missing %s\n  run 'make %s' from the repository root first"
                 % (path, t) if t else "missing %s" % path)
    return _read_raw(path)

def grab(names, d, want):
    c = {n: i for i, n in enumerate(names)}
    return [(w, d[:, c[w]]) for w in want if w in c]

def panel(ax, x, sigs, xl, yl, title, xs=1.0):
    for n, y in sigs:
        ax.plot(x*xs, y, lw=.9, label=n)
    ax.set_xlabel(xl); ax.set_ylabel(yl); ax.set_title(title, fontsize=10)
    ax.grid(alpha=.3); ax.legend(fontsize=7, ncol=2)

res = {}

# ---------------------------------------------------- BANDGAP
n, d = read_raw(f"{S}/tb_BGR_transient.raw"); t = d[:, 0]
s = grab(n, d, ["v(vbgr)", "v(vdd)"])
nt, dt_ = read_raw(f"{S}/tb_BGR_temp.raw"); T = dt_[:, 0]
st = grab(nt, dt_, ["v(vbgr)"])
fig, ax = plt.subplots(1, 2, figsize=(12, 4))
panel(ax[0], t, s, "time (ms)", "V", "BANDGAP_REF - startup (tb_BGR)", 1e3)
panel(ax[1], T, st, "temperature (C)", "V", "BANDGAP_REF - vs temperature")
vb = dict(s)["v(vbgr)"]; vt = dict(st)["v(vbgr)"]
res["BANDGAP_REF"] = [f"VBGR settled = {vb[-1]*1e3:.2f} mV",
    f"VBGR over temp = {vt.min()*1e3:.2f} .. {vt.max()*1e3:.2f} mV "
    f"(spread {(vt.max()-vt.min())*1e3:.2f} mV, "
    f"{(vt.max()-vt.min())/vt.mean()*1e6/ (T.max()-T.min()):.1f} ppm/C)"]
plt.tight_layout(); plt.savefig(f"{OUT}/01_BANDGAP_REF.png", dpi=135); plt.close()

# ---------------------------------------------------- CHARGE PUMP
n, d = read_raw(f"{S}/CP_tran.raw"); t = d[:, 0]
fig, ax = plt.subplots(1, 2, figsize=(12, 4))
panel(ax[0], t, grab(n, d, ["v(up)", "v(dn)", "v(ctrl)", "v(vcp)"]),
      "time (us)", "V", "CHARGE_PUMP - tb_CP", 1e6)
panel(ax[1], t, grab(n, d, ["v(vbp)", "v(vbn)"]),
      "time (us)", "V", "CHARGE_PUMP - bias", 1e6)
c = {k: i for i, k in enumerate(n)}
res["CHARGE_PUMP"] = [f"VCP {d[:,c['v(vcp)']].min():.4f} .. "
                      f"{d[:,c['v(vcp)']].max():.4f} V",
                      f"CTRL end {d[-1,c['v(ctrl)']]:.4f} V"]
plt.tight_layout(); plt.savefig(f"{OUT}/02_CHARGE_PUMP.png", dpi=135); plt.close()

# ---------------------------------------------------- CP + LOOP FILTER
n, d = read_raw(f"{S}/tb_CP_LF_tran.raw"); t = d[:, 0]
c = {k: i for i, k in enumerate(n)}
fig, ax = plt.subplots(1, 2, figsize=(12, 4))
panel(ax[0], t, grab(n, d, ["v(up)", "v(dn)"]), "time (us)", "V",
      "CP+LF - pump control inputs", 1e6)
panel(ax[1], t, grab(n, d, ["v(vcp)", "v(ctrl)"]), "time (us)", "V",
      "CP+LF - pump output and VCTRL  (option-B filter)", 1e6)
res["CHARGE_PUMP+LOOP_FILTER"] = [
  f"VCP  peak {d[:,c['v(vcp)']].max():.4f} V   (README baseline 1.283 V)",
  f"CTRL peak {d[:,c['v(ctrl)']].max():.4f} V  (README baseline 1.176 V)",
  f"CTRL end  {d[-1,c['v(ctrl)']]:.4f} V       (README baseline 0.0770 V)"]
plt.tight_layout(); plt.savefig(f"{OUT}/03_CP_LOOP_FILTER.png", dpi=135); plt.close()

# ---------------------------------------------------- PFD
n, d = read_raw(f"{S}/tb_PHASE_FREQ_DET.raw"); t = d[:, 0]
fig, ax = plt.subplots(1, 2, figsize=(12, 4))
panel(ax[0], t, grab(n, d, ["v(f_ref)", "v(f_div)"]), "time (ns)", "V",
      "PHASE_FREQ_DET - inputs", 1e9)
panel(ax[1], t, grab(n, d, ["v(up)", "v(dn)"]), "time (ns)", "V",
      "PHASE_FREQ_DET - UP / DN outputs", 1e9)
c = {k: i for i, k in enumerate(n)}
res["PHASE_FREQ_DET"] = [f"UP  {d[:,c['v(up)']].min():+.4f} .. {d[:,c['v(up)']].max():+.4f} V",
                         f"DN  {d[:,c['v(dn)']].min():+.4f} .. {d[:,c['v(dn)']].max():+.4f} V"]
plt.tight_layout(); plt.savefig(f"{OUT}/04_PHASE_FREQ_DET.png", dpi=135); plt.close()

# ---------------------------------------------------- DSM + DIVIDER (rev-1 tb)
n, d = read_raw(f"{S}/tb_DSM_N_FREQ_DIV.raw"); t = d[:, 0]
fig, ax = plt.subplots(1, 2, figsize=(12, 4))
panel(ax[0], t, grab(n, d, ["v(rst)", "v(sclk)", "v(sdata)", "v(en)"]),
      "time (ns)", "V", "DSM_N_FREQ_DIV - serial load (1.8 V stimulus)", 1e9)
panel(ax[1], t, grab(n, d, ["v(freq_out)"]), "time (ns)", "V",
      "DSM_N_FREQ_DIV - divider output", 1e9)
# measure, do not hardcode: this testbench now runs revision 3
_c = {k: i for i, k in enumerate(n)}
_fo = d[:, _c["v(freq_out)"]]; _t = d[:, 0]
_a = (_fo[:-1] < 0.6) & (_fo[1:] >= 0.6); _i = np.flatnonzero(_a)
_fr = (0.6 - _fo[_i])/(_fo[_i+1] - _fo[_i]); _te = _t[_i] + _fr*(_t[_i+1]-_t[_i])
_FIN = 1/416.67e-12
if len(_te) > 2:
    _T = np.diff(_te[_te > 0.5e-6]) if (_te > 0.5e-6).sum() > 2 else np.diff(_te)
    res["DSM_N_FREQ_DIV"] = [
        f"edges {len(_te)}, mean period {_T.mean()*1e9:.3f} ns "
        f"-> mean N = {(_T*_FIN).mean():.4f}",
        f"instantaneous N {(_T*_FIN).min():.0f} .. {(_T*_FIN).max():.0f}  "
        f"(rev-1 baseline was a fixed 103.334 ns / N = 248.0)"]
else:
    res["DSM_N_FREQ_DIV"] = ["too few edges to measure"]
plt.tight_layout(); plt.savefig(f"{OUT}/05_DSM_N_FREQ_DIV.png", dpi=135); plt.close()

# ---------------------------------------------------- LC-VCO
n, d = read_raw(f"{S}/tb_LC_VCO_tran.raw"); t = d[:, 0]
nf, df = read_raw(f"{S}/LC_VCO_fft.raw")
f = df[:, 0]; p = df[:, 1]
pk = int(np.argmax(p))                      # dB vector: plain argmax, not abs()
fig, ax = plt.subplots(1, 2, figsize=(12, 4))
panel(ax[0], t, grab(n, d, ["v(fout)", "v(x1.outp)", "v(vctrl)"]),
      "time (ns)", "V", "LC_VCO - transient", 1e9)
ax[0].set_xlim(400, 500)
ax[1].plot(f/1e9, p, lw=.7)
ax[1].set_xlim(0, 12); ax[1].set_xlabel("frequency (GHz)"); ax[1].set_ylabel("dB")
ax[1].set_title(f"LC_VCO - spectrum, peak {f[pk]/1e9:.5f} GHz", fontsize=10)
ax[1].grid(alpha=.3)
ax[1].annotate(f"{f[pk]/1e9:.5f} GHz\n{p[pk]:.2f} dB", (f[pk]/1e9, p[pk]),
               textcoords="offset points", xytext=(14, -20), fontsize=9,
               arrowprops=dict(arrowstyle="->", lw=.8))
c = {k: i for i, k in enumerate(n)}
op = d[:, c["v(x1.outp)"]]

# The FFT peak above is read off LC_VCO_fft.raw, whose window includes the
# 0.4 -> 0.8 V VCTRL ramp this testbench applies, and its bin width is far
# wider than the number deserves. Quoting it "at VCTRL = 0.80 V" is wrong on
# both counts. Measure the settled frequency the way measure_kvco.py does
# instead - count interpolated rising edges over the last part of the run,
# after VCTRL has reached its final value.
_vc = d[:, c["v(vctrl)"]]
_set = t >= t[0] + 0.5 * (t[-1] - t[0])
_ts, _ys, _vs = t[_set], op[_set], _vc[_set]
_thr = 0.5 * (_ys.min() + _ys.max())
_k = np.flatnonzero(np.diff((_ys > _thr).astype(np.int8)) == 1)
if len(_k) > 20:
    _e = _ts[_k] + (_thr - _ys[_k]) * (_ts[_k+1] - _ts[_k]) / (_ys[_k+1] - _ys[_k])
    _fosc = (len(_e) - 1) / (_e[-1] - _e[0])
    _fline = (f"oscillation {_fosc/1e9:.5f} GHz at VCTRL = {_vs.mean():.3f} V"
              f"  (edge count over the settled half; this deck runs"
              f" method=gear at 10 ps, which reads ~17 MHz low -"
              f" see docs/measurement_methods.md section 3)")
else:
    _fline = "too few edges to measure the settled frequency"

res["LC_VCO"] = [_fline,
                 f"FFT peak {f[pk]/1e9:.5f} GHz - bin-limited, and its window "
                 f"includes the VCTRL ramp; do not quote it as a tuning point",
                 f"OUTp swing {(op.max()-op.min())*1e3:.1f} mVpp "
                 f"(README baseline 769 mVpp at a different VCTRL)"]
plt.tight_layout(); plt.savefig(f"{OUT}/06_LC_VCO.png", dpi=135); plt.close()

print("="*74)
print("BLOCK-LEVEL VERIFICATION SUMMARY")
print("="*74)
for k, v in res.items():
    print(f"\n{k}")
    for line in v: print(f"    {line}")
print(f"\nplots in {OUT}/")
