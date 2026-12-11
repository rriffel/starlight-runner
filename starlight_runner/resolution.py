"""
resolution.py — Spectral resolution homogenization between the observed
spectra and the STARLIGHT base (ported from urutau v2.0.1).

When it is on (``StarlightConfig.homogenize_resolution``), before the grids
are written the resolution of the data and of the base are compared over the
fit window, a common resolution is chosen and whichever side is sharper is
convolved with a Gaussian to reach it:

* the base spectra are convolved once into a cached copy next to the bases
  folder (``<bases dir>_slr_<base list>_FWHM<base>to<target>`` or
  ``..._LSF<hash>``), reused by every later run with the same settings
  (AGN components, e.g. agn_fc_*/agn_bb_*, are copied unchanged);
* each spectrum is convolved where it is sharper than the common resolution
  and written to ``starlight_input/homogenized/`` (flux and error, as in
  urutau; flag column unchanged).

Resolution specifications (data and base), all in the rest frame of the
spectra as STARLIGHT fits them (an observed-frame FWHM is divided by 1+z):

    3.0                     constant FWHM (Angstrom)
    {"FWHM": v}             FWHM (Angstrom)
    {"sigma": v}            Gaussian sigma (Angstrom)
    {"sigma_kms": v}        velocity dispersion (km/s): FWHM = 2.355 v / c * lambda
    {"R": v}                resolving power: FWHM = lambda / R
    {"poly": [c_n, ..., c_0]}  FWHM(lambda) polynomial (numpy.polyval order)
    {"max": [spec, ...]}    broadest of several specs at each wavelength

where v is a number or two columns (wavelength, value) given as the path of a
text file or as an (N, 2) array, interpolated onto any grid (edge values
outside it).

Common (target) resolution: None / "max" (default) = wavelength dependent,
max(data(lambda), base(lambda)); "auto" = constant, the broadest data or base
FWHM in the fit window; a number = constant FWHM (Angstrom).
"""

import hashlib
import math
import os
import shutil
import uuid

import numpy as np
from scipy import sparse

from .pylight_reader import is_agn_component

FWHM_TO_SIGMA = 1. / (2. * math.sqrt(2. * math.log(2.)))  # 1 / 2.3548
C_KMS = 299792.458
# Below this kernel sigma (in pixels) a 3-point kernel with the exact variance
# is used instead of a sampled Gaussian (which would under-broaden).
SUBPIXEL_LIMIT = 0.6
CACHE_TAG = "_slr_"
HOMOGENIZED_DIR = "homogenized"
KINDS = ("FWHM", "sigma", "sigma_kms", "R")


# ----------------------------------------------------------------- resolution specs
def read_table(value):
    """
    A wavelength-dependent resolution -> (wave, value) sorted by wavelength.
    ``value`` is the path of a text file or an array with two columns
    (wavelength, value). Returns None for a number.
    """
    if isinstance(value, (str, os.PathLike)):
        if isinstance(parse_value(value), float):  # a number given as text
            return None
        table = np.loadtxt(value, ndmin=2)
        source = f"resolution file {value}"
    else:
        table = np.asarray(value, dtype=float)
        if table.ndim == 0:
            return None
        source = "resolution array"
    if table.ndim != 2 or table.shape[1] < 2 or table.shape[0] < 1:
        raise ValueError(f"{source} needs two columns: wavelength, value (R, FWHM or sigma)")
    order = np.argsort(table[:, 0])
    return table[order, 0], table[order, 1]


def parse_value(text):
    """GUI/state value: a number (str or float) -> float, a file path -> str; empty -> None."""
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return float(text)
    text = str(text).strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return text


def make_spec(kind, value):
    """{kind: value} from a GUI kind ('FWHM', 'sigma', 'sigma_kms', 'R') and a number or file path."""
    value = parse_value(value)
    if value is None:
        return None
    if kind not in KINDS:
        raise ValueError(f"invalid resolution type {kind!r} (use one of {', '.join(KINDS)})")
    return {kind: value}


def values_on(wave, value):
    """A resolution value (number or two-column table) on the wavelengths ``wave``."""
    wave = np.asarray(wave, dtype=float)
    table = read_table(value)
    if table is None:
        return np.full_like(wave, float(value), dtype=float)
    return np.interp(wave, table[0], table[1])


def fwhm_array(wave, spec):
    """FWHM (Angstrom) of the resolution ``spec`` (see the module docstring) at each wavelength."""
    if spec is None:
        raise ValueError("resolution is not set")
    wave = np.asarray(wave, dtype=float)
    if np.isscalar(spec) and not isinstance(spec, str):
        return np.full_like(wave, float(spec), dtype=float)
    if not isinstance(spec, dict):
        raise ValueError(f"invalid resolution: {spec!r} (use a number or a dict)")

    spec = {str(k).lower(): v for k, v in spec.items()}
    if set(spec) == {"max"}:
        return np.max([fwhm_array(wave, item) for item in spec["max"]], axis=0)
    if len(spec) != 1:
        raise ValueError(f"invalid resolution: {spec!r} (use one of FWHM, sigma, sigma_kms, R or poly)")
    kind, value = next(iter(spec.items()))

    if kind == "fwhm":
        fwhm = values_on(wave, value)
    elif kind == "sigma":
        fwhm = values_on(wave, value) / FWHM_TO_SIGMA
    elif kind == "sigma_kms":
        fwhm = values_on(wave, value) / FWHM_TO_SIGMA / C_KMS * wave
    elif kind == "r":
        fwhm = wave / values_on(wave, value)
    elif kind == "poly":
        fwhm = np.polyval(np.asarray(value, dtype=float), wave)
    else:
        raise ValueError(f"invalid resolution type {kind!r} (use FWHM, sigma, sigma_kms, R or poly)")

    if np.any(~np.isfinite(fwhm)) or np.any(fwhm <= 0.):
        raise ValueError("resolution must be positive at all wavelengths")
    return fwhm


def resolve_spec(spec):
    """Spec with every file read into a (wave, value) table (so it can be hashed and re-evaluated)."""
    if not isinstance(spec, dict):
        return spec
    out = {}
    for key, value in spec.items():
        k = str(key).lower()
        if k == "max":
            out["max"] = [resolve_spec(item) for item in value]
        elif k in ("fwhm", "sigma", "sigma_kms", "r"):
            table = read_table(value)
            out[k] = float(value) if table is None else table
        else:
            out[k] = value
    return out


def fwhm_function(spec):
    """FWHM(lambda) of ``spec`` as a function of the wavelength (files read once)."""
    resolved = resolve_spec(spec)

    def evaluate(wave, item=resolved):
        wave = np.asarray(wave, dtype=float)
        if not isinstance(item, dict):
            return fwhm_array(wave, item)
        if "max" in item:
            return np.max([evaluate(wave, sub) for sub in item["max"]], axis=0)
        values = {k: (np.column_stack(v) if isinstance(v, tuple) else v) for k, v in item.items()}
        return fwhm_array(wave, values)

    return evaluate


def spec_key(spec):
    """Stable bytes describing a resolution spec (file contents included), for cache names."""
    resolved = resolve_spec(spec)

    def encode(item):
        if isinstance(item, dict):
            return "{" + ";".join(f"{k}={encode(item[k])}" for k in sorted(item)) + "}"
        if isinstance(item, tuple):
            table = np.round(np.column_stack(item).astype(float), 4)
            return "T" + hashlib.sha1(table.tobytes()).hexdigest()
        if isinstance(item, list):
            return "[" + ",".join(encode(x) for x in item) + "]"
        if isinstance(item, (int, float, np.floating)):
            return repr(round(float(item), 6))
        return repr(item)

    return encode(resolved).encode()


def is_constant_fwhm(spec):
    """True when ``spec`` is a single constant FWHM (a number or {"FWHM": number})."""
    if np.isscalar(spec) and not isinstance(spec, str):
        return True
    if isinstance(spec, dict) and len(spec) == 1:
        key, value = next(iter(spec.items()))
        return str(key).lower() == "fwhm" and isinstance(parse_value(value), float)
    return False


def describe(spec):
    """Short text of a resolution spec, for logs."""
    if spec is None:
        return "not set"
    if np.isscalar(spec) and not isinstance(spec, str):
        return f"FWHM {float(spec):g} A"
    parts = []
    for k, v in spec.items():
        unit = {"fwhm": " A", "sigma": " A", "sigma_kms": " km/s"}.get(str(k).lower(), "")
        name = {"sigma_kms": "sigma"}.get(str(k).lower(), str(k))
        parts.append(f"{name} {v:g}{unit}" if isinstance(v, (int, float)) else f"{name} from {v}")
    return ", ".join(parts)


# ----------------------------------------------------------------- convolution
def kernel_sigma(target_fwhm, fwhm):
    """Gaussian sigma (Angstrom) that takes ``fwhm`` to ``target_fwhm`` (0 where fwhm >= target)."""
    diff = np.asarray(target_fwhm, dtype=float) ** 2 - np.asarray(fwhm, dtype=float) ** 2
    return np.sqrt(np.clip(diff, 0., None)) * FWHM_TO_SIGMA


def kernel_matrix(wave, sigma, num_sigma=5.):
    """
    Sparse matrix K such that K @ spectrum convolves the spectrum with a
    normalized Gaussian of dispersion sigma[i] (Angstrom) centred at each
    wave[i]. Rows with sigma = 0 are the identity. Non-uniform grids are fine.
    """
    wave = np.asarray(wave, dtype=float)
    n = wave.size
    sigma = np.array(np.broadcast_to(np.asarray(sigma, dtype=float), wave.shape))
    all_widths = np.gradient(wave) if n > 1 else np.ones_like(wave)

    # Vectorized (no Python loop over pixels: bases have ~10^4-10^5 pixels per file).
    ident = ~(sigma > 0.)
    sub = np.zeros(n, dtype=bool)
    if n > 2:
        d_left = np.full(n, np.inf)
        d_right = np.full(n, np.inf)
        d_left[1:-1] = wave[1:-1] - wave[:-2]
        d_right[1:-1] = wave[2:] - wave[1:-1]
        sub[1:-1] = True
        sub &= ~ident & (sigma < SUBPIXEL_LIMIT * np.minimum(d_left, d_right))
    gauss = ~ident & ~sub

    row_parts, col_parts, val_parts = [], [], []

    i_id = np.flatnonzero(ident)
    row_parts.append(i_id)
    col_parts.append(i_id)
    val_parts.append(np.ones(i_id.size))

    # kernel narrower than a pixel: 3 points with exactly the variance s^2
    i_sub = np.flatnonzero(sub)
    if i_sub.size:
        dl, dr, s2 = d_left[i_sub], d_right[i_sub], sigma[i_sub] ** 2
        a = s2 / (dl * (dl + dr))
        b = s2 / (dr * (dl + dr))
        row_parts.append(np.repeat(i_sub, 3))
        col_parts.append((i_sub[:, None] + np.array([-1, 0, 1])).ravel())
        val_parts.append(np.column_stack([a, 1. - a - b, b]).ravel())

    i_g = np.flatnonzero(gauss)
    if i_g.size:
        s = sigma[i_g]
        lo = np.searchsorted(wave, wave[i_g] - num_sigma * s, side="left")
        hi = np.searchsorted(wave, wave[i_g] + num_sigma * s, side="right")
        counts = hi - lo
        rows = np.repeat(i_g, counts)
        starts = np.repeat(np.cumsum(counts) - counts, counts)
        cols = np.repeat(lo, counts) + (np.arange(rows.size) - starts)
        weights = np.exp(-0.5 * ((wave[cols] - wave[rows]) / sigma[rows]) ** 2) * all_widths[cols]
        weights /= np.bincount(rows, weights=weights, minlength=n)[rows]
        row_parts.append(rows)
        col_parts.append(cols)
        val_parts.append(weights)

    return sparse.csr_matrix((np.concatenate(val_parts), (np.concatenate(row_parts), np.concatenate(col_parts))),
                             shape=(n, n))


# ----------------------------------------------------------------- common resolution
def choose_target(data_fwhm, wave, base_fwhm, fit_min, fit_max, target=None):
    """
    Common resolution on ``wave`` (data and base FWHM given on it), with a
    summary over the fit window [fit_min, fit_max]. ``target``: None/"max",
    "auto" or a number (see the module docstring).
    """
    data_fwhm = np.asarray(data_fwhm, dtype=float)
    base_arr = np.broadcast_to(np.asarray(base_fwhm, dtype=float), data_fwhm.shape)
    window = (wave >= fit_min) & (wave <= fit_max)
    if not window.any():
        window = np.ones_like(wave, dtype=bool)

    data_min, data_max = float(np.min(data_fwhm[window])), float(np.max(data_fwhm[window]))
    base_min, base_max = float(np.min(base_arr[window])), float(np.max(base_arr[window]))

    mode = "max" if target is None else target
    if isinstance(mode, str):
        mode = mode.strip().lower()
        if mode not in ("max", "auto"):
            mode = parse_value(mode)
            if not isinstance(mode, float):
                raise ValueError(f'invalid target resolution {target!r} (use "max", "auto" or a number)')
    else:
        mode = float(mode)

    if mode == "max":
        curve = np.maximum(data_fwhm, base_arr)
    else:
        value = mode if mode != "auto" else math.ceil(max(base_max, data_max) * 100. - 1e-9) / 100.
        curve = np.full_like(data_fwhm, value)

    warnings = []
    if np.any(curve[window] < data_fwhm[window] - 1e-6):
        warnings.append(f"the common FWHM ({float(np.min(curve[window])):.2f} A) is sharper than the data in part "
                        f"of the fit window (data up to {data_max:.2f} A): there the data stay broader than the base")
    if np.any(curve[window] < base_arr[window] - 1e-6):
        warnings.append(f"the common FWHM is sharper than the base (up to {base_max:.2f} A) in part of the fit "
                        f"window: the base cannot be sharpened and stays as it is there")

    return {
        "mode": "lambda" if mode == "max" else "constant",
        "curve": curve,
        "target": float(np.max(curve[window])),
        "target_min": float(np.min(curve[window])),
        "base": base_max, "base_min": base_min,
        "data_min": data_min, "data_max": data_max,
        "degrade_base": bool(np.any(curve[window] > base_arr[window] + 1e-6)),
        "degrade_data": bool(np.any(data_fwhm[window] < curve[window] - 1e-6)),
        "warnings": warnings,
    }


# ----------------------------------------------------------------- base
def read_base_list(base_list_path):
    """File names of the components listed in a STARLIGHT base list file."""
    with open(base_list_path, "r", encoding="utf-8", errors="replace") as fh:
        lines = [l for l in fh if l.strip() and not l.lstrip().startswith("#")]
    n_base = int(lines[0].split()[0])
    return [line.split()[0] for line in lines[1:1 + n_base]]


def convolve_base_file(src, dst, sigma):
    """
    Convolve one base spectrum (ASCII: wavelength, flux [, ...], '#' header
    lines kept) with a Gaussian of dispersion ``sigma`` (Angstrom): a number
    or a function of the wavelength. Returns the wavelengths.
    """
    with open(src, "r", encoding="utf-8", errors="replace") as fh:
        lines = fh.readlines()
    header, data_lines = [], []
    for line in lines:
        s = line.strip()
        if not s or s.startswith("#"):
            if not data_lines:
                header.append(line)
            continue
        data_lines.append(line)

    table = np.loadtxt(data_lines, ndmin=2)
    wave, flux = table[:, 0], table[:, 1]
    sig = sigma(wave) if callable(sigma) else np.full_like(wave, float(sigma))
    table[:, 1] = kernel_matrix(wave, sig) @ flux

    with open(dst, "w", encoding="utf-8") as fh:
        fh.writelines(header)
        np.savetxt(fh, table, fmt=["%.6E"] + ["%.8E"] * (table.shape[1] - 1), delimiter="  ")
    return wave


def degraded_base_dir(bases_dir, base_list_path, base_fwhm, target, target_key=None):
    """
    Folder with the base spectra of ``base_list_path`` degraded from
    ``base_fwhm`` (a resolution spec) to ``target``: a constant FWHM, or a
    function of the wavelength (then ``target_key``, bytes describing it, is
    required for the cache name). Where the base is already broader than the
    target it is left as it is. Created next to ``bases_dir`` on first use and
    reused afterwards. AGN components are copied unchanged. Returns the path
    with a trailing '/'.
    """
    bases_dir = os.path.abspath(bases_dir)
    base_name = os.path.basename(os.path.normpath(base_list_path))
    base_on = fwhm_function(base_fwhm)

    if np.isscalar(target):
        target = float(target)
        if is_constant_fwhm(base_fwhm):
            b = float(parse_value(base_fwhm if not isinstance(base_fwhm, dict) else next(iter(base_fwhm.values()))))
            out_dir = f"{bases_dir}{CACHE_TAG}{base_name}_FWHM{b:.2f}to{target:.2f}"
        else:
            key = hashlib.sha1(spec_key(base_fwhm) + f"|{target:.4f}".encode()).hexdigest()[:10]
            out_dir = f"{bases_dir}{CACHE_TAG}{base_name}_LSF{key}"

        def target_on(wave):
            return np.full_like(np.asarray(wave, dtype=float), target)

        description = f"to a constant FWHM = {target:.4f} A"
        save_curve = False
    else:
        if target_key is None:
            raise ValueError("degraded_base_dir: a target function needs a target_key")
        target_on = target
        key = hashlib.sha1(spec_key(base_fwhm) + b"|" + target_key).hexdigest()[:10]
        out_dir = f"{bases_dir}{CACHE_TAG}{base_name}_LSF{key}"
        description = "to a wavelength-dependent FWHM (TARGET_FWHM.txt)"
        save_curve = True

    if os.path.isdir(out_dir):
        return os.path.join(out_dir, "")

    def sigma(wave):
        return kernel_sigma(target_on(wave), base_on(wave))

    tmp_dir = f"{out_dir}.tmp_{uuid.uuid4().hex[:8]}"
    os.makedirs(tmp_dir)
    try:
        curve_table = None
        for name in read_base_list(base_list_path):
            src = os.path.join(bases_dir, name)
            dst = os.path.join(tmp_dir, name)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if is_agn_component(name):
                shutil.copyfile(src, dst)
            else:
                wave = convolve_base_file(src, dst, sigma)
                if save_curve and curve_table is None:
                    curve_table = np.column_stack([wave, target_on(wave)])
        with open(os.path.join(tmp_dir, "RESOLUTION_INFO.txt"), "w", encoding="utf-8") as fh:
            fh.write(f"Base spectra from {bases_dir}\n"
                     f"listed in {base_name}, degraded by starlight-runner from {describe(base_fwhm)} "
                     f"{description} (rest frame).\nAGN components copied unchanged.\n")
        if curve_table is not None:
            np.savetxt(os.path.join(tmp_dir, "TARGET_FWHM.txt"), curve_table, fmt=["%.2f", "%.3f"],
                       header="rest wavelength (A)   target FWHM (A)")
        try:
            os.rename(tmp_dir, out_dir)  # atomic; another process may have won the race
        except OSError:
            pass
    finally:
        if os.path.isdir(tmp_dir):
            shutil.rmtree(tmp_dir, ignore_errors=True)
    return os.path.join(out_dir, "")


# ----------------------------------------------------------------- spectra
def homogenize(spec_files, config, out_dir, log=None):
    """
    Bring the spectra ``spec_files`` (STARLIGHT ASCII: lambda flux [err [flag]])
    and the base of ``config`` to a common resolution (``config.data_resolution``,
    ``config.base_resolution``, ``config.target_resolution``).

    Returns dict(spec_files, obs_dir, base_dir, info): the spectra to fit
    (convolved copies in ``out_dir`` when the data were degraded, otherwise
    the input files and obs_dir None) and the bases folder to use.
    """
    from .spectrum_io import read_spectrum_table, write_starlight_spectrum

    say = log or (lambda *_: None)
    data_spec, base_spec = config.data_resolution, config.base_resolution
    if data_spec is None or base_spec is None:
        raise ValueError("Resolution homogenization needs the data resolution and the base resolution.")

    data_on = fwhm_function(data_spec)
    base_on = fwhm_function(base_spec)
    lo, hi = float(config.olsyn_ini), float(config.olsyn_fin)
    grid = np.arange(math.floor(lo), math.ceil(hi) + 1.0, 1.0)
    info = choose_target(data_on(grid), grid, base_on(grid), lo, hi, config.target_resolution)

    if info["mode"] == "lambda":
        def target_on(wave):
            return np.maximum(data_on(wave), base_on(wave))
        common = f"FWHM(λ) = max(data, base): {info['target_min']:.2f}-{info['target']:.2f} Å"
    else:
        value = info["target"]

        def target_on(wave):
            return np.full_like(np.asarray(wave, dtype=float), value)
        common = f"constant FWHM {value:.2f} Å"

    base_text = (f"{info['base']:.2f} Å" if abs(info["base"] - info["base_min"]) < 5e-3
                 else f"{info['base_min']:.2f}-{info['base']:.2f} Å")
    say(f"🔭 Resolution (fit window {lo:.0f}-{hi:.0f} Å): data FWHM {info['data_min']:.2f}-"
        f"{info['data_max']:.2f} Å, base {base_text} → common {common}")

    base_dir = config.base_dir
    if info["degrade_base"]:
        if info["mode"] == "constant":
            base_dir = degraded_base_dir(config.base_dir, config.base_file, base_spec, info["target"])
        else:
            key = b"max|" + spec_key(data_spec)
            base_dir = degraded_base_dir(config.base_dir, config.base_file, base_spec, target_on, key)
        say(f"   base degraded → {os.path.relpath(base_dir)}/ (cached: reused by later runs)")
    else:
        say("   base unchanged (already at the common resolution)")

    new_files, n_conv = [], 0
    if info["degrade_data"]:
        os.makedirs(out_dir, exist_ok=True)
        for f in spec_files:
            data = read_spectrum_table(f)
            wave = data[:, 0]
            sig = kernel_sigma(target_on(wave), data_on(wave))
            dest = os.path.join(out_dir, os.path.basename(f))
            if np.any(sig > 0):
                k = kernel_matrix(wave, sig)
                data[:, 1] = k @ np.nan_to_num(data[:, 1])
                if data.shape[1] > 2:  # error convolved like the flux (as in urutau)
                    data[:, 2] = k @ np.nan_to_num(data[:, 2])
                n_conv += 1
            write_starlight_spectrum(data, dest)
            new_files.append(dest)
        say(f"   data degraded where sharper: {n_conv}/{len(spec_files)} spectrum(a) → {out_dir}/")
        obs_dir = out_dir
    else:
        new_files, obs_dir = list(spec_files), None
        say("   data unchanged (not sharper than the common resolution)")
    for w in info["warnings"]:
        say(f"   ⚠️ {w}")

    info["base_dir"] = base_dir
    return {"spec_files": new_files, "obs_dir": obs_dir, "base_dir": base_dir, "info": info}
