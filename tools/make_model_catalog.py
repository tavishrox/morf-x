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

    names = {}                   # HX Edit's Stereo folders point back at the mono entry ({"id", "use_subcategory"}, no name)
    for c in cat['categories']:
        for lst in [c.get('models')] + [x.get('models') for x in c.get('subcategories') or []]:
            for m in lst or []:
                if m.get('name'):
                    names.setdefault(m.get('id'), m['name'])

    def models(lst, stereo_sub=False, twins=True):
        out, seen = [], set()
        for m in lst or []:
            mid = m.get('id', '')
            name = m.get('name') or names.get(mid)
            if stereo_sub:       # a Stereo folder: the stereo model, under the model's own name
                base = re.sub('(Mono|Stereo)$', '', mid)
                s = next((c for c in (base + 'Stereo', mid + 'Stereo', mid) if c in number), None)
                n = number.get(s) if s else None
            else:
                n, s = num(mid)
            if n is None or n in seen:
                continue
            seen.add(n)
            out.append([n, name or s, (load_st if s.endswith('Stereo') else load).get(mid, load.get(s)) if not stereo_sub
                        else load_st.get(mid, load.get(s)), s])
            if not twins:
                continue
            # no Stereo folder in this category: the stereo twin is listed after its mono model
            base = re.sub('(Mono|Stereo)$', '', s)
            for twin in (base + 'Stereo',):
                if twin != s and twin in number and number[twin] not in seen:
                    seen.add(number[twin])
                    out.append([number[twin], (name or s) + ' (stereo)', load.get(twin, load_st.get(mid, load_st.get(s))), twin])
        return out

    cats = []
    for c in cat['categories']:
        subl = c.get('subcategories') or []
        has_st = any('stereo' in (x.get('name') or '').lower() for x in subl)
        subs = [{'name': c.get('name'), 'models': models(c.get('models'))}] if c.get('models') else \
               [{'name': x.get('name'), 'models': models(x.get('models'), 'stereo' in (x.get('name') or '').lower(), not has_st)} for x in subl]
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
