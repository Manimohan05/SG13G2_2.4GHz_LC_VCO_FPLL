# IHP-SG13G2 gm/I<sub>D</sub> lookup tables

[Technology overview](https://www.ihp-microelectronics.com/services/research-and-prototyping-service/mpw-prototyping-service/sigec-bicmos-technologies)
[PDK GitHub](https://github.com/IHP-GmbH/IHP-Open-PDK/)

`techsweep_<device>.spice` sweeps a device over L, V<sub>GS</sub>, V<sub>DS</sub>
and V<sub>SB</sub> in ngspice; `techsweep_txt_to_mat.ipynb` converts the resulting
`.txt` into the `.mat` table that `lookup()` reads.

## Which tables are tracked

| Device | `.mat` tracked | Used by |
|---|---|---|
| `sg13_lv_nmos` | yes | `../CP/sizing.ipynb`, `../LC_VCO/sizing.ipynb` |
| `sg13_lv_pmos` | yes | `../CP/sizing.ipynb`, `../LC_VCO/sizing.ipynb` |
| `sg13_hv_nmos` | no | nothing in this design |
| `sg13_hv_pmos` | no | nothing in this design |

Every transistor in this PLL is a low-voltage device. The only high-voltage part is
the `sg13_hv_svaricap` varactor, which is a capacitor and has no gm/I<sub>D</sub>
table. The two high-voltage tables were therefore 140 MB of a 414 MB clone that
nothing read, and they are no longer tracked.

They are still reproducible. `techsweep_sg13_hv_nmos.spice` and
`techsweep_sg13_hv_pmos.spice` are here, so to use `devices[2]` or `devices[3]` in
`techsweep_plots_from_mat.ipynb`:

```bash
cd simulation
ngspice -b techsweep_sg13_hv_nmos.spice    # writes techsweep_sg13_hv_nmos.txt
```

then run `techsweep_txt_to_mat.ipynb` with the matching `choice`. The two
low-voltage tables need no such step.
