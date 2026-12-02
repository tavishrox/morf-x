#!/usr/bin/env python3
"""Build web/app/model-catalog.json: the model picker's data, as POD Go Edit and HX Edit organise it.

    {"podgo": {"cats": [{"id": 1, "name": "Distortion", "color": ..., "subs": [{"name": ..., "models":
        [[model number, "Name", load %, "HD2_Symbol"], ...]}]}]}, "helix": {...}}

load is the model's DSP use in percent, as the editors' DSP meter counts it (POD Go: the preset's total is
10 % + the blocks' loads; the unit reports it x100 in command 0x17's key 0x53, e.g. 7461 = 74.61 %).
Read from the user's own installs (Line 6's files; only names, numbers, categories and loads are kept):

Usage: python3 tools/make_model_catalog.py "/Applications/Line6/POD Go Edit.app/Contents/Resources" \\
                                           "/Applications/Line6/HX Edit.app/Contents/Resources"
"""
import glob
import json
import os
import re
import sys

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'web', 'app', 'model-catalog.json')


def family(res, catalogue, symfile):
    cat = json.load(open(os.path.join(res, catalogue)))
    sym = json.load(open(os.path.join(res, symfile)))
    number = {m['symbol']: i for i, m in enumerate(sym)}
    load, load_st = {}, {}       # HX Edit gives some models load_mono / load_stereo instead of one load
    for f in glob.glob(os.path.join(res, '*.models')):
        try:
            for m in json.load(open(f)):
                sid = m.get('symbolicID')
                if not isinstance(sid, str):
                    continue
                mono = next((m[k] for k in ('load', 'load_mono', 'load_stereo') if isinstance(m.get(k), (int, float))), None)
                if mono is not None:
                    load[sid] = mono
                    load_st[sid] = m['load_stereo'] if isinstance(m.get('load_stereo'), (int, float)) else mono
        except ValueError:
            pass

    def num(s):          # the catalogue names a mono model without "Mono"
        for c in (s, s + 'Mono', re.sub('(Mono|Stereo)$', '', s), s + 'Stereo'):   # some exist only in stereo
            if c in number:
                return number[c], c
        return None, None

    def models(lst):
        out, seen = [], set()
        for m in lst or []:
            n, s = num(m.get('id', ''))
            if n is None or n in seen:
                continue
            seen.add(n)
            out.append([n, m.get('name', s), (load_st if s.endswith('Stereo') else load).get(m['id'], load.get(s)), s])
            # the catalogue lists a mono model once; its stereo twin is its own model on the unit
            base = re.sub('(Mono|Stereo)$', '', s)
            for twin in (base + 'Stereo',):
                if twin != s and twin in number and number[twin] not in seen:
                    seen.add(number[twin])
                    out.append([number[twin], m.get('name', s) + ' (stereo)', load.get(twin, load_st.get(m['id'], load_st.get(s))), twin])
        return out

    cats = []
    for c in cat['categories']:
        subs = [{'name': c.get('name'), 'models': models(c.get('models'))}] if c.get('models') else \
               [{'name': s.get('name'), 'models': models(s.get('models'))} for s in c.get('subcategories') or []]
        subs = [s for s in subs if s['models']]
        if subs:
            cats.append({'id': c.get('id'), 'name': c.get('name'), 'color': c.get('color'), 'subs': subs})
    return {'cats': cats}


def main(podgo_res, hx_res):
    out = {'podgo': family(podgo_res, 'PGModelCatalog.json', 'PodGo.sym'),
           'helix': family(hx_res, 'HX_ModelCatalog.json', 'Helix.sym')}
    with open(OUT, 'w') as fh:
        json.dump(out, fh, separators=(',', ':'))
    for k, v in out.items():
        print(k, len(v['cats']), 'categories,', sum(len(s['models']) for c in v['cats'] for s in c['subs']), 'models')
    print(f'-> {os.path.relpath(OUT)} ({os.path.getsize(OUT) // 1024} KB)')


if __name__ == '__main__':
    main(*sys.argv[1:])
