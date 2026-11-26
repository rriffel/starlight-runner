"""
batch.py — PyLight table and figures of many STARLIGHT fits at once.

Like the PyLight loop over a folder: every .out matching a pattern is read, its
PyLight properties go to one CSV (one row per fit, one below the other) and,
optionally, its Step 4 figure is saved in a figures folder.

    from starlight_runner.batch import find_out_files, batch_results
    files = find_out_files("out", "*.out")
    batch_results(files, config, csv_path="out/pylight_props.csv", fig_dir="out/figures")
"""
import fnmatch
import glob
import os

import pandas as pd

from .pylight_reader import (
    starlightPars, popVectors, StSyntesis, pylight_properties, format_pylight_value,
    default_pylight_config,
)


def find_out_files(directory, pattern="*.out", recursive=False):
    """Sorted files in ``directory`` whose names match ``pattern`` (glob, e.g. '*.out', 'NGC*_r_*.out')."""
    directory = directory or "."
    if not os.path.isdir(directory):
        return []
    pattern = pattern.strip() or "*.out"
    if recursive:
        found = []
        for root, _dirs, names in os.walk(directory):
            found += [os.path.join(root, n) for n in fnmatch.filter(names, pattern)]
    else:
        found = glob.glob(os.path.join(directory, pattern))
    return sorted(f for f in found if os.path.isfile(f))


def read_fit(path):
    """Read a .out with the PyLight readers (same dict as the Results tab)."""
    pars, ParList, _popin, _popend, _syntin, version = starlightPars(path)
    pop, popComps = popVectors(path)
    spec = StSyntesis(path)
    # the readers do not raise on a file that is not a STARLIGHT output: check it here
    if len(pars) == 0 or len(pop) == 0 or getattr(spec, 'ndim', 0) != 2 or len(spec) == 0:
        raise ValueError("not a complete STARLIGHT output (no parameters, population or spectra)")
    return {'pars': pars, 'ParList': ParList, 'pop': pop, 'popComps': popComps,
            'spec': spec, 'filename': os.path.basename(path), 'version': version}


def fit_row(data, config, gal_dist=0.0, name=None):
    """One table row: File + the PyLight properties (as in Export Table / the run script)."""
    props = pylight_properties(data['pars'], data['ParList'], data['pop'],
                               data.get('popComps', []), data.get('version', 'V4'), config, gal_dist)
    row = {'File': name or data['filename']}
    row.update({k: format_pylight_value(k, v, config) for k, v in props.items()})
    return row


def figure_name(rel_name, fig_format="png"):
    """'sub/NGC1_r.out' -> 'sub__NGC1_r_fit.png' (same suffix as Export Plots)."""
    base = os.path.splitext(rel_name)[0].replace(os.sep, "__").replace("/", "__")
    return f"{base}_fit.{fig_format.lstrip('.')}"


def batch_results(files, config=None, gal_dist=0.0, csv_path=None, fig_dir=None,
                  fig_format="png", dpi=150, root=None, progress=None, should_stop=None):
    """
    Process ``files`` (.out). Writes the PyLight table of all of them to
    ``csv_path`` (one row per fit) and, if ``fig_dir`` is given, one figure per
    fit (``<name>_fit.<fig_format>``). ``root``: names in the table are relative
    to it (default: the folder of each file → its basename).

    ``progress(i, n, path, error)`` is called after each file; ``should_stop()``
    returning True ends the loop early (the table has the fits done so far).
    Files that cannot be read are skipped and listed in 'errors'.

    Returns dict(rows, table, figures, errors, stopped).
    """
    config = dict(config or default_pylight_config())
    fig = None
    if fig_dir:
        from matplotlib.figure import Figure
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from .fit_plot import draw_fit
        os.makedirs(fig_dir, exist_ok=True)
        fig = Figure(figsize=(14, 10), constrained_layout=True)
        FigureCanvasAgg(fig)

    rows, figures, errors = [], [], []
    stopped = False
    n = len(files)
    for i, path in enumerate(files, 1):
        if should_stop and should_stop():
            stopped = True
            break
        name = os.path.relpath(path, root) if root else os.path.basename(path)
        err = None
        try:
            data = read_fit(path)
            rows.append(fit_row(data, config, gal_dist, name))
            if fig is not None and draw_fit(fig, data, config):
                fpath = os.path.join(fig_dir, figure_name(name, fig_format))
                fig.savefig(fpath, dpi=dpi, bbox_inches='tight')
                figures.append(fpath)
        except Exception as e:  # noqa: BLE001 — one bad file must not stop the batch
            err = f"{type(e).__name__}: {e}"
            errors.append((path, err))
        if progress:
            progress(i, n, path, err)

    table = None
    if csv_path and rows:
        d = os.path.dirname(csv_path)
        if d:
            os.makedirs(d, exist_ok=True)
        df = pd.DataFrame(rows)
        if csv_path.endswith('.txt'):
            df.to_csv(csv_path, sep='\t', index=False)
        else:
            df.to_csv(csv_path, index=False)
        table = csv_path
    return {'rows': rows, 'table': table, 'figures': figures, 'errors': errors, 'stopped': stopped}
