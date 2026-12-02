#!/usr/bin/env python3
"""Build web/app/model-names.json: every model's display name, as POD Go Edit and HX Edit show it.

    {"HD2_CabMicIr_4x121960AT75": "4x12 1960A T75", "HD2_AmpBrit2204": "Brit 2204", ...}

MORF-X uses it to name blocks that have no tone set (cabs, IRs, loops) the way Line 6's editors do.
Read from the model catalogues in the user's own installs (Line 6's files; only the names are kept):

Usage: python3 tools/make_model_names.py \\
         "/Applications/Line6/POD Go Edit.app/Contents/Resources/PGModelCatalog.json" \\
         "/Applications/Line6/HX Edit.app/Contents/Resources/HX_ModelCatalog.json"
"""
import json
import os
import sys

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'web', 'app', 'model-names.json')


def names_in(path):
    found = {}

    def walk(o):
        if isinstance(o, dict):
            if isinstance(o.get('id'), str) and isinstance(o.get('name'), str):
                found[o['id']] = o['name']
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(json.load(open(path)))
    return found


def main(*catalogues):
    names = {}
    for c in catalogues:
        names.update(names_in(c))      # later catalogues (HX Edit) fill in the models the POD Go doesn't have
    with open(OUT, 'w') as fh:
        json.dump(dict(sorted(names.items())), fh, separators=(',', ':'))
    print(f'{len(names)} model names -> {os.path.relpath(OUT)}')


if __name__ == '__main__':
    main(*sys.argv[1:])
