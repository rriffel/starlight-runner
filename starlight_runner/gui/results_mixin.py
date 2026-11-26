"""Auto-generated mixin module for Starlight Runner GUI."""
import sys, os, glob, json, re, traceback
import numpy as np
import pandas as pd

from PyQt5.QtWidgets import *
from PyQt5.QtCore import *
from PyQt5.QtGui import *

from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.backends.backend_qt5agg import NavigationToolbar2QT as NavigationToolbar
from matplotlib.figure import Figure
import matplotlib.pyplot as plt

from . import constants

from ..pylight_reader import (
    starlightPars, popVectors, StSyntesis, pylight_properties, format_pylight_value,
    agn_fc_exponent, agn_bb_temperature
)
from ..montecarlo import load_mc_outputs, mc_statistics, mean_and_std, write_mc_table
from ..custom_widgets import PylightConfigDialog
from ..fit_plot import draw_fit

class ResultsMixin:
    def _create_step4_results(self):
        page = QWidget()
        layout = QHBoxLayout(page)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(16)

        # Left control / Metrics panel
        left_panel = QWidget()
        left_panel.setFixedWidth(380)
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(12)

        # File Select
        grp_out = QGroupBox("1. Select Starlight Fit (.out)")
        f_out = QVBoxLayout(grp_out)
        btn_open_out = QPushButton("Open Result(s) (.out)")
        btn_open_out.setToolTip("Select one fit, or several fits of the same spectrum\n"
                                "(Monte Carlo realizations) to show mean ± std.")
        btn_open_out.clicked.connect(self._on_open_out_dialog)
        self.lbl_out_file = QLabel("No fit loaded")
        self.lbl_out_file.setProperty("role", "mutedLabel")
        self.lbl_out_file.setStyleSheet("font-size: 11px;")
        f_out.addWidget(btn_open_out)
        f_out.addWidget(self.lbl_out_file)
        left_layout.addWidget(grp_out)

        # Metric Summary Cards
        grp_metrics = QGroupBox("2. Fit Metrics & Physical Properties")
        f_met = QFormLayout(grp_metrics)
        self.lbl_chi2 = QLabel("—")
        self.lbl_adev = QLabel("—")
        self.lbl_snr = QLabel("—")
        self.lbl_av = QLabel("—")
        self.lbl_v0 = QLabel("—")
        self.lbl_vd = QLabel("—")
        self.lbl_age_l = QLabel("—")
        self.lbl_age_m = QLabel("—")
        self.lbl_z_l = QLabel("—")
        self.lbl_z_m = QLabel("—")

        f_met.addRow("Reduced χ²:", self.lbl_chi2)
        f_met.addRow("adev (%):", self.lbl_adev)
        f_met.addRow("S/N in Window:", self.lbl_snr)
        f_met.addRow("Dust A_V (mag):", self.lbl_av)
        f_met.addRow("Velocity v_0 (km/s):", self.lbl_v0)
        f_met.addRow("Dispersion σ_d (km/s):", self.lbl_vd)
        f_met.addRow("⟨log t_*⟩_L (yr):", self.lbl_age_l)
        f_met.addRow("⟨log t_*⟩_M (yr):", self.lbl_age_m)
        f_met.addRow("⟨Z_*⟩_L (Z_sun):", self.lbl_z_l)
        f_met.addRow("⟨Z_*⟩_M (Z_sun):", self.lbl_z_m)
        left_layout.addWidget(grp_metrics)

        # Galaxy Distance input (needed for M* / SFR in V4 files)
        grp_dist = QGroupBox("Galaxy Distance")
        f_dist = QHBoxLayout(grp_dist)
        f_dist.addWidget(QLabel("D (Mpc):"))
        self.sb_gal_dist = QDoubleSpinBox()
        self.sb_gal_dist.setRange(0, 1e6)
        self.sb_gal_dist.setDecimals(4)
        self.sb_gal_dist.setValue(0.0)
        self.sb_gal_dist.setToolTip(
            "Galaxy distance in Mpc.\n"
            "For V5 files this is auto-filled from LumDistInMpc.\n"
            "For V4 files you must set it manually to get correct M* and SFR."
        )
        f_dist.addWidget(self.sb_gal_dist)
        left_layout.addWidget(grp_dist)

        # Pylight Configuration
        grp_config = QGroupBox("3. Pylight Configuration")
        f_config = QVBoxLayout(grp_config)
        btn_config = QPushButton("Open Configuration Editor...")
        btn_config.setMinimumHeight(40)
        btn_config.clicked.connect(self._open_pylight_config)
        f_config.addWidget(btn_config)
        left_layout.addWidget(grp_config)

        # Export Buttons
        btn_save_plot = QPushButton("Export Plots (PNG/PDF)")
        btn_save_plot.clicked.connect(self._on_export_figures)
        left_layout.addWidget(btn_save_plot)

        btn_save_table = QPushButton("Export Table (.csv)")
        btn_save_table.clicked.connect(self._on_export_table)
        left_layout.addWidget(btn_save_table)

        btn_batch = QPushButton("Batch Files (all .out)...")
        btn_batch.setToolTip("Detached window: PyLight table (one CSV, one row per fit) and figures\n"
                             "of every .out matching a pattern in a directory, at once")
        btn_batch.setStyleSheet("background-color: #10B981; color: white; font-weight: bold; padding: 6px;")
        btn_batch.clicked.connect(self._open_batch_window)
        left_layout.addWidget(btn_batch)

        left_layout.addStretch()

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setMinimumWidth(360)
        scroll_area.setMaximumWidth(500)
        scroll_area.setFrameShape(QFrame.NoFrame)
        scroll_area.setWidget(left_panel)

        # Right Plots
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)

        self.fig_results = Figure(figsize=(9, 8), constrained_layout=True)
        self.canvas_results = FigureCanvas(self.fig_results)
        self.toolbar_results = NavigationToolbar(self.canvas_results, self)

        right_layout.addWidget(self.toolbar_results)
        right_layout.addWidget(self.canvas_results)

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(scroll_area)
        splitter.addWidget(right_panel)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        layout.addWidget(splitter)

        return page

    def _open_pylight_config(self):
        if hasattr(self, '_sync_pylight_zs'):
            self._sync_pylight_zs()  # Zs from the Step 3 Base File
        dlg = PylightConfigDialog(self, self.pylight_config)
        if dlg.exec_() == QDialog.Accepted:
            self.pylight_config = dlg.config
            self._plot_results()
            self.statusBar().showMessage("Plots updated with new configuration.")

    def _open_batch_window(self):
        """Detached Batch Files window (one instance, raised if already open)."""
        from .batch_window import BatchResultsWindow
        win = getattr(self, '_batch_window', None)
        if win is None:
            win = self._batch_window = BatchResultsWindow(self)
        win.show()
        win.raise_()
        win.activateWindow()

    def _on_open_out_dialog(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "Open STARLIGHT Output(s)", "", "Starlight Output (*.out);;All Files (*)"
        )
        if len(files) == 1:
            self.load_starlight_out(files[0])
        elif len(files) > 1:
            self.load_mc_set(files)

    def load_starlight_out(self, filepath):
        self.results_files = [filepath]  # reopened by Load Config / Load Script
        try:
            # Use the PyLight standard reader
            pars, ParList, popin, popend, syntin, version = starlightPars(filepath)
            pop, popComps = popVectors(filepath)
            spec = StSyntesis(filepath)

            # Save raw arrays so _plot_results and _on_export_table can use them
            self.parsed_output = {
                'pars': pars,
                'ParList': ParList,
                'pop': pop,
                'popComps': popComps,
                'spec': spec,
                'filename': os.path.basename(filepath),
                'version': version,
            }
            self.lbl_out_file.setText(os.path.basename(filepath))

            # Map parameters by name from ParList
            def get_par(name):
                for i, p in enumerate(ParList):
                    if name in p: return pars[i]
                return np.nan

            chi2 = get_par('chi2/Nl_eff')
            if np.isnan(chi2): chi2 = get_par('chi2]')
            adev = get_par('adev')
            snr = get_par('S/N in S/N window')
            av = get_par('AV_min')
            v0 = get_par('v0_min')
            vd = get_par('vd_min')

            # Store version-specific parameters for CSV export
            if version == 'V5':
                fobs_norm = get_par('fobs_norm')
                lum_dist = get_par('LumDistInMpc')
                Mini_t = get_par('Mini_tot')
                Mcor_t = get_par('Mcor_tot')
                self.parsed_output['fobs_norm'] = fobs_norm
                self.parsed_output['Mini_t'] = Mini_t
                self.parsed_output['Mcor_t'] = Mcor_t
                self.parsed_output['LumDistInMpc'] = lum_dist
                # Auto-fill distance for V5 files
                if not np.isnan(lum_dist) and lum_dist > 0:
                    self.sb_gal_dist.setValue(lum_dist)
            else:  # V4
                fobs_norm = get_par('fobs_norm (in input units)')
                Mini_tot = get_par('Mini_tot')
                Mcor_tot = get_par('Mcor_tot')
                self.parsed_output['fobs_norm'] = fobs_norm
                self.parsed_output['Mini_tot_raw'] = Mini_tot
                self.parsed_output['Mcor_tot_raw'] = Mcor_tot

            # Calculate mean ages and metallicities from pop arrays
            # pop columns: 0=x_j(%), 1=Mini_j(%), 2=Mcor_j(%), 3=age_j(yr), 4=Z_j, 5=(L/M)_j, 6=j
            # AGN components always have Z = 0: means sum stellar populations only.
            # Light: weights are fractions of the TOTAL light (FC included) -- not
            # renormalized to the stellar light. Mass: AGN components have no mass.
            stellar = pop[:, 4] > 0
            x_j = pop[stellar, 0]
            mcor_j = pop[stellar, 2]
            age_yr = pop[stellar, 3]
            log_age = np.log10(np.where(age_yr > 0, age_yr, 1))
            Z_j = pop[stellar, 4]

            tot_x = np.sum(pop[:, 0])
            tot_m = np.sum(mcor_j)

            mean_log_age_l = np.sum(x_j * log_age) / tot_x if tot_x > 0 else np.nan
            mean_z_l = np.sum(x_j * Z_j) / tot_x if tot_x > 0 else np.nan

            mean_log_age_m = np.sum(mcor_j * log_age) / tot_m if tot_m > 0 else np.nan
            mean_z_m = np.sum(mcor_j * Z_j) / tot_m if tot_m > 0 else np.nan

            # Update Labels
            self.lbl_chi2.setText(f"{chi2:.3f}" if not np.isnan(chi2) else "—")
            self.lbl_adev.setText(f"{adev:.2f}%" if not np.isnan(adev) else "—")
            self.lbl_snr.setText(f"{snr:.1f}" if not np.isnan(snr) else "—")
            self.lbl_av.setText(f"{av:.3f}" if not np.isnan(av) else "—")
            self.lbl_v0.setText(f"{v0:.1f}" if not np.isnan(v0) else "—")
            self.lbl_vd.setText(f"{vd:.1f}" if not np.isnan(vd) else "—")
            self.lbl_age_l.setText(f"{mean_log_age_l:.2f}" if not np.isnan(mean_log_age_l) else "—")
            self.lbl_age_m.setText(f"{mean_log_age_m:.2f}" if not np.isnan(mean_log_age_m) else "—")
            self.lbl_z_l.setText(f"{mean_z_l:.4f}" if not np.isnan(mean_z_l) else "—")
            self.lbl_z_m.setText(f"{mean_z_m:.4f}" if not np.isnan(mean_z_m) else "—")

            self._plot_results()
            self.statusBar().showMessage(f"Loaded fit: {os.path.basename(filepath)}")
        except Exception as e:
            QMessageBox.critical(self, "Error Reading .out File", str(e))

    # -----------------------------------------------------------------
    # Monte Carlo uncertainties
    # -----------------------------------------------------------------

    def load_mc_set(self, files):
        """Load N fits of the same galaxy and show mean ± error of every quantity."""
        self.results_files = list(files)  # reopened by Load Config / Load Script
        try:
            mc = load_mc_outputs(files)
        except Exception as e:
            QMessageBox.critical(self, "Error Reading Monte Carlo Fits", str(e))
            return
        if mc['n'] < 2:
            QMessageBox.warning(self, "Monte Carlo", "At least two readable fits are needed.")
            return
        base = re.sub(r"_mc\d+$", "", os.path.splitext(os.path.basename(mc['files'][0]))[0])
        self.parsed_output = {
            'pars': mc['pars'][0],
            'ParList': mc['ParList'],
            'pop': mc['pop'][0],
            'popComps': mc['popComps'],
            'spec': mc['spec'][0],
            'filename': f"{base}_mc.out",
            'version': mc['version'],
            'mc': mc,
        }
        self.lbl_out_file.setText(f"{base}: {mc['n']} Monte Carlo fits")
        self._update_mc_labels()
        self._plot_results()
        msg = f"Loaded {mc['n']} Monte Carlo fits of {base}"
        if mc['skipped']:
            msg += f" ({len(mc['skipped'])} skipped)"
        self.statusBar().showMessage(msg)

    def _update_mc_labels(self):
        mc = self.parsed_output['mc']
        stats = mc_statistics(mc, self.pylight_config, self.sb_gal_dist.value())

        def show(lbl, key, fmt):
            if key not in stats.index or np.isnan(stats.at[key, 'mean']):
                lbl.setText("—")
                return
            lbl.setText(f"{stats.at[key, 'mean']:{fmt}} ± {stats.at[key, 'std']:{fmt}}")

        show(self.lbl_chi2, 'ChiSqrt', '.3f')
        show(self.lbl_adev, 'Adev', '.2f')
        show(self.lbl_snr, 'SNR', '.1f')
        show(self.lbl_av, 'Av', '.3f')
        show(self.lbl_v0, 'v0', '.1f')
        show(self.lbl_vd, 'vd', '.1f')
        show(self.lbl_age_l, 'Mage_L', '.2f')
        show(self.lbl_age_m, 'Mage_M', '.2f')
        show(self.lbl_z_l, 'MZ_L', '.4f')
        show(self.lbl_z_m, 'MZ_M', '.4f')

    def _plot_results(self):
        draw_fit(self.fig_results, self.parsed_output, self.pylight_config)
        self.canvas_results.draw()

    def _on_export_figures(self):
        if self.parsed_output is None:
            QMessageBox.warning(self, "No Fit Loaded", "Please load a .out file first.")
            return

        filename = self.parsed_output.get('filename', 'fit.out') if isinstance(self.parsed_output, dict) else getattr(self.parsed_output, 'filename', 'fit.out')
        base_name = os.path.splitext(filename)[0]

        out_path, _ = QFileDialog.getSaveFileName(
            self, "Save Figure", f"{base_name}_fit.png",
            "PNG Image (*.png);;PDF Document (*.pdf);;SVG Vector (*.svg);;All Files (*)"
        )
        if out_path:
            try:
                self.fig_results.savefig(out_path, dpi=200, bbox_inches='tight')
                QMessageBox.information(self, "Figure Saved", f"Saved: {out_path}")
            except Exception as e:
                QMessageBox.critical(self, "Error Saving Figure", f"Failed to save figure:\n{str(e)}")

    def _on_export_table(self):
        """Export CSV with all pylight-derived quantities, matching the original pylight.py output format."""
        if self.parsed_output is None:
            QMessageBox.warning(self, "No Fit Loaded", "Please load a .out file first.")
            return

        data = self.parsed_output
        filename = data.get('filename', 'fit.out')
        base_name = os.path.splitext(filename)[0]
        config = self.pylight_config
        version = data.get('version', 'V4')

        out_path, _ = QFileDialog.getSaveFileName(
            self, "Save Parameters Table",
            f"{base_name}_props.csv" if 'mc' in data else f"{base_name}_summary.csv",
            "CSV Table (*.csv);;TXT Table (*.txt);;All Files (*)"
        )
        if not out_path:
            return

        try:
            gal_D = self.sb_gal_dist.value()
            if 'mc' in data:
                # Monte Carlo set: mean and error (std_) of the N fits
                stats = mc_statistics(data['mc'], config, gal_D)
                write_mc_table(stats, out_path, name=base_name, pylight_config=config)
            else:
                props = pylight_properties(data['pars'], data['ParList'], data['pop'],
                                           data.get('popComps', np.array([])), version, config, gal_D)
                out_d = {'File': filename}
                out_d.update({k: format_pylight_value(k, v, config) for k, v in props.items()})
                df = pd.DataFrame([out_d])
                if out_path.endswith('.txt'):
                    df.to_csv(out_path, sep='\t', index=False)
                else:
                    df.to_csv(out_path, index=False)

            QMessageBox.information(self, "Table Saved", f"Saved: {out_path}")
        except Exception as e:
            QMessageBox.critical(self, "Error Saving Table", f"Failed to save table:\n{str(e)}\n{traceback.format_exc()}")


