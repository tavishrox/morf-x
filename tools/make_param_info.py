#!/usr/bin/env python3
"""Build web/app/param-info.json: every model's parameter ranges, as POD Go Edit and HX Edit define them.

    {"display": ["generic_knob", "percent", ...],
     "models": {"HD2_AmpBrit2204": {"Drive": [0, 1, 1, 0], ...}, ...},
     "podgo": {<same shape, only where the POD Go's range differs from HX Edit's>}}

Each parameter is [min, max, valueType (0 int, 1 float, 2 switch), index into "display"]. MORF-X uses it to give
its knobs their real range and units (dB, Hz, ms, %). Read from the *.models files in the user's own installs
(Line 6's files; only the ranges are kept):

Usage: python3 tools/make_param_info.py "/Applications/Line6/POD Go Edit.app/Contents/Resources" \\
                                         "/Applications/Line6/HX Edit.app/Contents/Resources"
"""
import glob
import json
import os
import sys

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'web', 'app', 'param-info.json')


def read(folder):
    models = {}
    for f in sorted(glob.glob(os.path.join(folder, '*.models'))):
        try:
            data = json.load(open(f))
        except ValueError:
            continue
        for m in data:
            sym = m.get('symbolicID')
            if not isinstance(sym, str) or sym.startswith('@'):
                continue
            ps = {}
            for p in m.get('params', []):
                name, lo, hi, vt = p.get('symbolicID'), p.get('min'), p.get('max'), p.get('valueType')
                if not isinstance(name, str) or vt not in (0, 1, 2):
                    continue
                if vt == 2:
                    lo, hi = 0, 1
                ps[name] = [lo, hi, vt, p.get('displayType') or '']
            if ps:
                models[sym] = ps
    return models


def main(podgo_dir, hx_dir):
    pg, hx = read(podgo_dir), read(hx_dir)
    display, out, podgo = [], {}, {}

    def pack(ps):
        o = {}
        for n, (lo, hi, vt, dt) in ps.items():
            if dt not in display:
                display.append(dt)
            o[n] = [lo, hi, vt, display.index(dt)]
        return o

    for sym, ps in hx.items():
        out[sym] = pack(ps)
    for sym, ps in pg.items():
        if sym not in hx:
            out[sym] = pack(ps)
            continue
        diff = {n: v for n, v in ps.items() if hx[sym].get(n) != v}
        if diff:
            podgo[sym] = pack(diff)
    with open(OUT, 'w') as fh:
        json.dump({'display': display, 'models': out, 'podgo': podgo}, fh, separators=(',', ':'))
    print(f'{len(out)} models, {sum(len(v) for v in out.values())} parameters; POD Go differs on {len(podgo)} models '
          f'-> {os.path.relpath(OUT)} ({os.path.getsize(OUT) // 1024} KB)')


if __name__ == '__main__':
    main(*sys.argv[1:])
