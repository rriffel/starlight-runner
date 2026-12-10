<p align="center">
  <img src="logo.png" alt="STARLIGHT-Runner" width="260">
</p>

# STARLIGHT-Runner

A modern, high-performance workflow suite and graphical interface for the **STARLIGHT** Stellar Population Synthesis code.

**STARLIGHT-Runner** provides an integrated 4-step scientific pipeline from raw observed spectra to publication-ready stellar population analysis and diagnostics (PyLight).

---

## 🚀 Key Features

* **Complete 4-Step Scientific Pipeline:**
  1. **Preprocessing & Telluric Cutting:** Galactic dereddening, rest-frame transformation, uniform linear rebinning ($\Delta\lambda$), and interactive telluric / boundary trimming.
  2. **Interactive Spectral Masking (CreateMasks Mode):** Full-screen interactive masking studio with 2-point point-and-click masking, weight controls ($0.0$ for excluded regions, $2.0$ for key features), and optical/NIR presets.
  3. **Multi-core Grid Generation & Parallel Execution:** Automated batch grid generation (`grid_*.inp`), base library validation, optional **resolution homogenization** of data and base, and multi-process STARLIGHT execution with live diagnostics console and progress tracking.
  4. **PyLight Results & Stellar Population Explorer:** Multi-panel visualization of best-fit synthetic spectra, residuals ($O - S$), age/metallicity population decompositions ($\Sigma x_j$, $\Sigma \mu_j$), and AGN feature analysis; **Batch Files** exports the PyLight table (one CSV) and the figures of every `.out` in a folder at once.
* **Extinction Laws:** Cardelli, Clayton, & Mathis (1989), Calzetti et al. (2000), Fitzpatrick (1999), Seaton (1979), and Gordon et al. (2024 SMC).
* **Self-Contained & Production-Ready:** Fully modular architecture with both an interactive GUI and a scriptable Python API.

---

## 📦 Installation Instructions

### 1. Prerequisites & Conda Environment Setup (Recommended)
We strongly recommend creating a dedicated Conda / Miniforge / Mamba virtual environment with **Python 3.10**:

```bash
# 1. Create a fresh conda environment
conda create -n starlight_env python=3.10 -y

# 2. Activate the environment
conda activate starlight_env
```

---

### 2. STARLIGHT & SSP Base Libraries Requirement
> [!IMPORTANT]
> **STARLIGHT Executable & Base Spectra:**
> * The **STARLIGHT** synthesis code is available for download at: [http://www.starlight.ufsc.br/downloads/](http://www.starlight.ufsc.br/downloads/).
> * For **STARLIGHT** to function properly, the executable must be downloaded (or compiled) and the **stellar population base libraries** (SSP models) must be created or downloaded into your base library directory and referenced by your base file (e.g. `BasesXSLKrupaPCRR`).

---

### 3. Installing `starlight-runner`

#### Option A: Direct Installation via `pip` (from GitHub)
* **Public Repository (HTTPS):**
  ```bash
  pip install git+https://github.com/rriffel/starlight-runner.git
  ```
* **Private Repository or with SSH Key:**
  ```bash
  pip install git+ssh://git@github.com/rriffel/starlight-runner.git
  ```

#### Option B: Clone & Install in Editable / Development Mode
If you want to access the example spectra (`testfiles/`), base templates (`starlight_stuff/`), or modify the source code:

```bash
# 1. Clone the repository
git clone https://github.com/rriffel/starlight-runner.git

# 2. Enter the project directory
cd starlight-runner

# 3. Install in editable mode (-e)
pip install -e .
```

---

### 4. Dependencies
All required scientific packages (`numpy`, `scipy`, `pandas`, `matplotlib`, `PyQt5`) are resolved and installed automatically by `pip`. You can also manually install them via:

```bash
pip install -r requirements.txt
```

---

### 5. Verify Installation
To confirm everything is installed correctly, run the automated test suite directly inside your conda environment (from any directory):

```bash
python -m unittest starlight_runner.tests
```
or directly via the CLI flag:
```bash
starlight-runner --test
```
*(Note: If you are inside the cloned repository root directory, `python -m unittest discover tests` also works).*

---

## 🖥️ Graphical User Interface (GUI)

Launch the application directly from the terminal:

```bash
starlight-runner
```
or
```bash
python -m starlight_runner
```
(`starlight-runner-gui` does the same without keeping a terminal attached.)

**Video tutorial (PT-BR):** [tutorial/tutorial_starlight_runner_aula.mp4](tutorial/tutorial_starlight_runner_aula.mp4) — runs the class example in [`aula/`](aula/README.md) from download to results, including *Batch Files*.

**Small / old monitors (e.g. 1024×768, 1366×768):** the window opens at most the size of the screen and can be made smaller (minimum ≈ 890 px wide; the side panel and the step panels scroll). The **☰ Side panel** button at the right of the status bar (or **F9**) hides the side panel, giving its 240 px to the plots.

---

## 🛠️ Step-by-Step Workflow Guide

### Step ① — Data Ingestion & Preprocessing
1. **Load Spectrum:** Supports `.txt`, `.dat`, `.csv`, `.spec`, and `.fits` formats.
2. **Physical Corrections:**
   - **Extinction ($A_V, R_V$):** Applies dereddening using CCM89, Calzetti00, Fitzpatrick99, Seaton79, or Gordon24.
   - **Redshift ($z$):** Corrects wavelengths to the rest frame: $\lambda_{\text{rest}} = \lambda_{\text{obs}} / (1 + z)$.
3. **Downgrade Resolution (Optional Spectral Smoothing):**
   - Implements the analytic Fourier variable-dispersion Gaussian convolution algorithm (`varsmooth` / PACCE / Cappellari+22 / pPXF) with quadratic variance error propagation (Klein+21) in the rest-frame.
   - Allows choosing between:
     - **Resolving Power ($R = \lambda / \Delta\lambda$)**
     - **Velocity Dispersion ($\sigma_{\text{inst}}$ in $\text{km/s}$)**
     - **$\text{FWHM}$ (in $\text{\AA}$)**
   - Supports both constant scalar resolution values and 2-column wavelength-dependent resolution curve files ($\lambda$ vs $R/\sigma/\text{FWHM}$).
4. **Rebinning ($\Delta\lambda$):** Rebins fluxes and propagates errors onto a uniform integer or fractional linear grid (e.g. $\Delta\lambda = 1.0\text{ \AA}$) with automated deduplication.
5. **Telluric & Boundary Trimming:**
   - **Interactive Cutting:** Click directly on the plot or open the *Detached Cut Window (Full Screen)* to trim telluric bands or extreme boundaries.
   - **NIR Preset:** One-click application of standard NIR telluric water vapor bands ($1.34 - 1.42\ \mu\text{m}$ and $1.80 - 1.90\ \mu\text{m}$).
6. **Export:** Save the preprocessed spectrum (`<spectrum>_prepross.spec`) and advance to Step 2.

---

### Step ② — Interactive Spectral Masking (CreateMasks Studio)
1. **Interactive Masking on Canvas:**
   - **Right-Click:** 1st and 2nd click masks region with **Weight 0.0** (Red / Excluded from fit).
   - **Middle-Click:** 1st and 2nd click masks region with **Weight 2.0** (Green / Key diagnostic feature).
   - **Key `d`:** Hover over any masked band and press `d` to immediately remove it.
   - **Key `q` / `Esc`:** Finish editing / cancel current selection.
2. **Detached Full-Screen Studio:** Pop out a dedicated full-screen window for ultra-precise masking across wide spectral ranges.
3. **Standard Presets:**
   - **Optical Preset:** Masks prominent nebular emission lines ([O II], [O III], H$\beta$, H$\alpha$, [N II], [S II], etc.).
   - **NIR Preset:** Masks near-infrared emission lines and sky absorption artifacts.
4. **File Persistence:** Seamlessly load, save, and auto-sync `.mask` files.

---

### Step ③ — STARLIGHT Grid Generator & Parallel Execution
1. **Configuration:**
   - Select the STARLIGHT binary (`starlight_stuff/StarlightChains_v04RR_25klines_1000Base.exe` or custom executable downloaded from [http://www.starlight.ufsc.br/downloads/](http://www.starlight.ufsc.br/downloads/)).
   - Choose observed spectra directory (e.g. `testfiles/`), mask directory, `.config` file (`starlight_stuff/StCv04.C99.config`), base library directory, and base file (`starlight_stuff/BasesXSLKrupaPCRR`).
2. **Batch Grid Generation:** Automatically matches all spectrum files against corresponding masks and creates `grid_*.inp` files.
3. **Base Library Verification:** Validates that all SSP FITS/text files referenced in the base file exist before launching (downloaded or generated SSP base models).
4. **Resolution Homogenization (optional, *3. Resolution Homogenization*):** brings the spectra and the base to a common spectral resolution before the fit (see below).
5. **Parallel Execution:**
   - Multi-process worker pool utilizing all available CPU cores.
   - Real-time log console streaming STARLIGHT output per grid.
   - Progress bar with cancel/stop capabilities.

---

### Step ④ — Results & Stellar Population Explorer (PyLight)
1. **Load Results:** Open any STARLIGHT synthesis output (`.out`) file (supports V4 and V5).
2. **Comprehensive Multi-panel Plotting:**
   - **Observed vs. Synthetic Spectrum:** Full spectral fit comparison with masked regions highlighted.
   - **Residuals ($O - S$):** Detailed residual spectrum with zero-line reference.
   - **Summed Stellar Populations:** Light fractions ($\Sigma x_j$) and mass fractions ($\Sigma \mu_j$) grouped by SSP age.
   - **Decomposition by Metallicity:** Population vectors separated by metallicity ($Z / Z_\odot$).
   - **Binned Population Vectors:** Young ($t \le 100\text{ Myr}$), Intermediate ($100\text{ Myr} < t \le 2\text{ Gyr}$), and Old ($t > 2\text{ Gyr}$).
   - **AGN Components:** Visual analysis of featureless continuum (FC) power-law index $\alpha$ and hot dust (BB) temperature bins.
3. **Pylight Configuration Editor:** Dynamically adjust metallicity display lists, $Z_\odot$, age bin intervals, and AGN component toggles.
   Light-weighted $\langle\log t\rangle_L$ and $\langle Z\rangle_L$ use, by default, the fractions of the
   *total* light ($x_j$, FC included), so the stellar weights add up to $1 - FC/100$. The option
   **Mean age/Z (light) renormalized to stellar light** (`StellarNormLight` in scripts) uses
   $x_j/\sum x_{\rm SSP}$ instead, i.e. the means over the stellar light alone (the default values
   divided by $1 - FC/100$). Population vectors, FC fractions and mass-weighted means are not changed.
4. **Export:**
   - High-resolution publication figures (**PNG**, **PDF**, **SVG**).
   - Parameter tables (**CSV**, **TXT**).
5. **Monte Carlo results:** selecting several `.out` files of the same spectrum in *Open Result(s)* shows every property as **mean ± std** of the fits (metrics, histogram error bars, spectrum band and exported table). This is loaded automatically after a Monte Carlo run (Step ③).
6. **Batch Files (all .out):** a detached window that processes every `.out` matching a pattern
   (e.g. `*.out`, `NGC*_r_*.out`; optionally in subfolders) in a directory, like the PyLight loop:
   one CSV with all the fits (one row per spectrum, same columns as *Export Table*) and one figure per
   fit (`<name>_fit.png/pdf/svg`, same as *Export Plots*) in a directory you choose. It uses the
   PyLight configuration of the Configuration Editor (it can be opened from the window). Files that
   are not STARLIGHT outputs are skipped and listed in the log.

   **Galaxy info (different distances):** the file list is an editable table — type the distance
   *D* (Mpc) of each fit, used for masses and SFRs of V4 files; empty cells use the *Default D*. Or
   **Load CSV...** a table with a column with the `.out` / spectrum name (`file`, `name`,
   `spectrum`...; with or without extension) and one with the distance (`D`, `D_Mpc`, `dist`,
   `distance`...), e.g.

   ```text
   name,D,galaxy,type
   NGC1068_r,14.4,NGC 1068,Sy2
   NGC4151_r,16.9,NGC 4151,Sy1.5
   ```

   Any other column (galaxy name, z, type...) is shown and editable in the table and copied to the
   output CSV, after `File` and `D_Mpc` (the distance used for each fit). **Save CSV...** saves the
   edited table. From Python:

   ```python
   from starlight_runner.batch import find_out_files, batch_results
   files = find_out_files("out", "*.out")
   batch_results(files, csv_path="out/pylight_props.csv", fig_dir="out/figures",
                 gal_dist=20.0,                                   # default D (Mpc)
                 per_file={files[0]: {"D": 14.4, "galaxy": "NGC 1068"}})  # optional galaxy info
   ```

---

### 🔭 Resolution homogenization (data ↔ base)

When the spectra and the SSP base have different spectral resolutions (e.g. data at
R ≈ 1500 against a 3 Å base, or MUSE data against MILES), tick **Bring data and base to a
common resolution** in **Step ③ → 3. Resolution Homogenization** and give:

- **Data:** the resolution of the spectra as they reach STARLIGHT (after any Step ① downgrade;
  **Use Step 1 target** copies it), as FWHM (Å), σ (km/s), σ (Å) or R = λ/Δλ;
- **Base:** the resolution of the base (e.g. BC03 ≈ 3 Å, MILES 2.51 Å);
- **Common:** `max(data, base) at each λ` (default) — where the data are broader the base
  follows them, where they are sharper they are degraded to the base, so neither side is
  degraded more than needed (e.g. a spectrum better in the blue than in the red gives a base
  that is also better in the blue); or a constant FWHM (the broadest in the fit window, or a
  value you choose).

Each value is a number or a text file with two columns (wavelength in Å, value),
interpolated onto any grid. Resolutions are taken in the rest frame of the spectra that
STARLIGHT fits (an observed-frame FWHM is divided by 1 + z).

When the grids are written (*Generate Grid Files* / *Run STARLIGHT*), the sharper side is
convolved with a Gaussian of σ² = (FWHM²_common − FWHM²)/(8 ln 2), pixel by pixel:

- the base → a cached copy next to the bases folder, `<bases dir>_slr_<base file>_FWHM<base>to<common>`
  (constant) or `..._LSF<hash>` (λ-dependent, with the curve in `TARGET_FWHM.txt`), reused by every
  later run with the same settings; AGN components (`agn_fc_*`, `agn_bb_*`) are copied unchanged;
- the spectra → `starlight_input/homogenized/` (flux and error; the flag column is kept);

and the grids point to them. The console reports the data, base and common FWHM in the fit
window. It also works with Monte Carlo errors and in run scripts:

```python
runner.set_resolution(homogenize=True, data={"R": 1500}, base={"FWHM": 3.0},
                      target=None)          # None = max(data, base) at each λ; "auto"; or a FWHM (Å)
```

The same method is used by [urutau](https://github.com/ndmallmann/urutau) (v2.0.1) for data cubes.

### 🎲 Monte Carlo uncertainties

In **Step ③ (STARLIGHT Grid)**, tick **Monte Carlo errors**, set **N** and the **MC Directory** (default `./mcmc`). The option is only available when the input spectra have an **error spectrum** (3rd column, with *Error spectrum available* ticked). *Run STARLIGHT* then also fits, for every spectrum of the run, $N$ realizations with the flux perturbed within its errors ($f_{\rm sim} = \mathcal{N}(f_{\rm obs}, \sigma_f)$), using the **same setup** and the spectrum's own mask (`<mask_dir>/<spectrum><mask_ext>`). Every property is reported as **np.mean ± np.std** of the $N$ fits and, for a single spectrum, the result is shown in Step ④. Everything goes to `<MC Directory>/<spectrum>/`:

| | |
|---|---|
| `spec/` | the $N$ perturbed spectra — removed after the run unless **Keep perturbed spectra** is ticked |
| `out/` | the $N$ STARLIGHT fits |
| `<spectrum>_mc_props.csv` | mean (`p`) and std (`std_p`) of every property |
| `<spectrum>_mc.png` | final plot: mean spectra and population vectors with std error bars |
| `mc_grid_*.inp` | grid files (removed together with the spectra) |

Scripting / command line:

```bash
# 100 realizations with the setup saved from the GUI (Save Config State)
python -m starlight_runner.montecarlo testfiles/comb_major_6_clean.spec -n 100 \
       --state starlight_gui_config.json --mask mask_dir/comb_major_6_clean.mask --dist 10 --seed 42 \
       --mc-dir ./mcmc [--keep-spectra]
```

```python
from starlight_runner.montecarlo import run_monte_carlo, load_mc_outputs, mc_statistics, write_mc_table

outs  = run_monte_carlo("testfiles/comb_major_6_clean.spec", config, n_sim=100,
                        mask_file="mask_dir/comb_major_6_clean.mask", seed=42,
                        mc_dir="./mcmc", keep_spectra=False)
stats = mc_statistics(load_mc_outputs(outs), pylight_config, gal_dist=10.0)  # columns: mean, std, N
write_mc_table(stats, "comb_major_6_mc_props.csv", name="comb_major_6")    # p, std_p
```


---

## 🐍 Python Scripting API

You can also use `starlight-runner` as a standalone Python library in scripts and Jupyter Notebooks:

```python
from starlight_runner.preprocessing import preprocess_pipeline
from starlight_runner.masking import SpectralMask
from starlight_runner.runner import StarlightConfig, generate_grid_files
from starlight_runner.parser import StarlightOutput

# 1. Preprocess & Rebin Raw Spectrum
wl, flx, eflx = preprocess_pipeline(
    "testfiles/comb_major_6.txt",
    z=0.015,
    av=0.3,
    reddening_law="ccm",
    rebin_step=1.0,
    output_spec_path="testfiles/comb_major_6_clean.spec"
)

# 2. Build Spectral Mask
mask = SpectralMask.from_preset("optical")
mask.add_interval(6540.0, 6600.0, weight=0.0, name="Halpha+[NII]")
mask.save_to_file("testfiles/comb_major_6_clean.mask")

# 3. Configure and Generate STARLIGHT Grids
config = StarlightConfig(
    starlight_exe="starlight_stuff/StarlightChains_v04RR_25klines_1000Base.exe",
    base_file="starlight_stuff/BasesXSLKrupaPCRR",
    config_file="starlight_stuff/StCv04.C99.config",
    obs_dir="./testfiles/",
    mask_dir="./testfiles/",
    procs=4
)
grid_files = generate_grid_files(["testfiles/comb_major_6_clean.spec"], config)

# 4. Parse Synthesis Results
out = StarlightOutput("./synt/comb_major_6_clean.out")
print(f"Chi2/N_eff: {out.chi2:.2f}")
print(f"adev: {out.adev:.2f}%")
print(f"A_V: {out.av:.2f} mag")
print(f"Mean log(Age)_L: {out.mean_log_age_l:.2f} yr")
print(f"Mean Z_L: {out.mean_z_l:.4f}")
```

---

### Run scripts (`StarlightRunner`)

`StarlightRunner` does what Step 3 of the GUI does — CSV conversion, base check,
normalization window, standard mask, grids, STARLIGHT, Monte Carlo — and writes
the PyLight table of the fits, without the GUI:

```python
from starlight_runner import StarlightRunner

runner = StarlightRunner(procs=4, workdir="aula")      # paths below are relative to workdir
runner.set_paths(starlight_exe="StarlightChains_v04RR_25klines_1000Base.exe",
                 obs_dir="spectra", spec_pattern="*.csv",
                 mask_dir="mask", mask_ext=".mask", standard_mask=None,
                 config_file="StCv04.C99.config", base_dir="BasesDir",
                 base_file="Base.BC03.N", out_dir="out")
runner.set_synthesis(fit_range=(3700, 6900), norm_window=(4010, 4060),   # norm = S/N window
                     kinematics="FIT", error_spectrum=False)
runner.set_monte_carlo(enabled=False)
runner.set_resolution(homogenize=False)                # common resolution of data and base (see above)
runner.set_pylight(galaxy_distance=0.0, table="pylight_props.csv")
runner.execute()          # update_config_norm=True rewrites the .config if its window differs
```

In the GUI, **Export Script (.py)** writes the current configuration as such a
script and **Load Script (.py)** fills the GUI from one (as in urutau; loading
runs the script's code with a recording runner, STARLIGHT itself is not run).
From a saved GUI state: `python -m starlight_runner.scripting state.json -o run_starlight.py`,
or `StarlightRunner.from_gui_state("state.json").execute()`.

---

## 🧪 Worked Example: CSV spectrum + BC03 base (45 SSPs)

[`examples/bc03_csv/`](examples/bc03_csv/) fits one of the CSV spectra in `testfiles/`
with the 45-component `Base.BC03.N` of the official STARLIGHT v04 distribution.
Place `StarlightChains_v04.Distrib.tar.bz2` in `examples/bc03_csv/` (or let the
script download it) and run:

```bash
python examples/bc03_csv/run_example.py            # command line
python examples/bc03_csv/run_example.py --setup    # prepare bases/masks for the GUI
```

See [`examples/bc03_csv/README.md`](examples/bc03_csv/README.md) for where the
tarball goes and how to load the example in the GUI.

---

## 📂 Repository Structure

```
starlight-runner/
├── logo.png                                      # Application logo
├── pyproject.toml                                # Package build specification (PEP 517/518)
├── requirements.txt                              # Core dependencies
├── README.md                                     # Project documentation
├── .gitignore                                    # Git exclusion rules
├── starlight_stuff/                              # Auxiliary STARLIGHT & PyLight files
│   ├── StarlightChains_v04RR_25klines_1000Base.exe   # STARLIGHT binary (Linux x86_64)
│   ├── StCv04.C99.config                             # STARLIGHT default configuration template
│   ├── BasesXSLKrupaPCRR                             # Base file example (XSL / Kroupa)
│   ├── ConfigPylight                                 # PyLight plotting configuration
│   └── ConfigToStarlight                             # STARLIGHT grid configuration mapping
├── testfiles/                                    # Example test spectra & masks
│   └── comb_major_6.txt                              # Sample observed galaxy spectrum
├── tests/                                        # Automated unit tests
│   └── test_all.py
└── starlight_runner/                             # Core Python package
    ├── __init__.py
    ├── __main__.py                               # Package entrypoint (python -m starlight_runner)
    ├── assets/                                   # Icons and branding assets
    ├── main_gui.py                               # 4-step modern PyQt5 GUI application
    ├── custom_widgets.py                         # Detached studios, range widgets, plot canvases
    ├── preprocessing.py                          # Dereddening, rest-frame, linear rebinning
    ├── reddening.py                              # Extinction laws (CCM89, Calzetti00, etc.)
    ├── masking.py                                # SpectralMask manager, optical & NIR line presets
    ├── runner.py                                 # Grid generator & multi-core worker manager
    ├── parser.py                                 # StarlightOutput parser & DataFrame exporter
    ├── pylight_reader.py                         # PyLight output reader for parameters & populations
    ├── resolution.py                             # Resolution homogenization of data and base
    ├── montecarlo.py                             # Monte Carlo realizations, mean ± std of all properties  
    ├── fit_plot.py                               # Step 4 figure of a fit (GUI and batch export)
    ├── batch.py                                  # PyLight table & figures of many .out at once
    ├── gui/                                      # GUI modular mixins
    │   ├── preprocessing_mixin.py                # Step 1: Preprocessing UI & interactive cut
    │   ├── masking_mixin.py                      # Step 2: Masking UI & CreateMasks mode
    │   ├── grid_mixin.py                         # Step 3: Grid generator & execution UI
    │   ├── results_mixin.py                      # Step 4: PyLight results & export UI
    │   ├── batch_window.py                       # Step 4: detached Batch Files window
    │   ├── config_mixin.py                       # Global settings & JSON persistence
    │   └── constants.py                          # Theme tokens, styles, colors
    └── templates/                                # Built-in default configuration templates
```

---

## 👥 Authors & Scientific Citation

* **Rogério Riffel** (riffel@ufrgs.br) — *Universidade Federal do Rio Grande do Sul (UFRGS), Departamento de Astronomia.*
* **STARLIGHT** was developed by *Roberto Cid Fernandes and the SEAGal collaboration* (Cid Fernandes et al. 2005, MNRAS, 358, 363). The official STARLIGHT code, base models, and documentation are available at [http://www.starlight.ufsc.br/downloads/](http://www.starlight.ufsc.br/downloads/).

If you use this tool in your research, please cite the appropriate STARLIGHT and PyLight methodology papers.

---
## 📄 License
This project is licensed under the **MIT License**.
