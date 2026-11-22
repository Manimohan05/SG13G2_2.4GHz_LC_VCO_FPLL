"""Minimal ngspice binary rawfile reader (real, single-plot)."""
import numpy as np

def read_raw(path):
    with open(path, "rb") as f:
        raw = f.read()
    i = raw.find(b"Binary:\n")
    if i < 0:
        raise ValueError("not a binary rawfile")
    hdr = raw[:i].decode("latin-1")
    body = raw[i + len(b"Binary:\n"):]
    nv = int([l for l in hdr.splitlines()
              if l.startswith("No. Variables:")][0].split(":")[1])
    npts = int([l for l in hdr.splitlines()
                if l.startswith("No. Points:")][0].split(":")[1])
    flags = [l for l in hdr.splitlines() if l.startswith("Flags:")][0]
    cplx = "complex" in flags
    names = []
    lines = hdr.splitlines()
    k = lines.index("Variables:")
    for l in lines[k+1:k+1+nv]:
        names.append(l.split("\t")[2] if "\t" in l else l.split()[1])
    dt = np.complex128 if cplx else np.float64
    d = np.frombuffer(body, dtype=dt, count=npts*nv).reshape(npts, nv)
    return names, (d.real if cplx else d)
