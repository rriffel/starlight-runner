"""
batch_window.py — detached window of the Results tab: PyLight table and figures
of every STARLIGHT fit (.out) matching a pattern in a folder, at once.

The table has one row per fit (all in the same CSV); the figures (same as the
Results tab) go to a folder chosen by the user. The PyLight configuration is the
one of the Configuration Editor (shared with the Results tab).

Galaxy info: the file table is editable (distance D in Mpc of each fit and any
other column, e.g. galaxy name or z) and can be loaded from / saved to a CSV
(a column with the .out / spectrum name and one with the distance). Each fit uses
its own D (empty → the default D); the other columns go to the output table.
"""
import os

from PyQt5.QtWidgets import (
    QWidget, QScrollArea, QFrame, QVBoxLayout, QHBoxLayout, QFormLayout, QGroupBox, QLineEdit, QPushButton,
    QCheckBox, QComboBox, QSpinBox, QDoubleSpinBox, QLabel, QProgressBar, QTextEdit,
    QTableWidget, QTableWidgetItem, QHeaderView, QFileDialog, QMessageBox, QApplication,
    QSplitter, QDialog,
)
from PyQt5.QtCore import Qt

import pandas as pd

from ..batch import (find_out_files, batch_results, info_key, read_galaxy_info,
                     parse_distance)
from ..custom_widgets import PylightConfigDialog
from . import constants


class BatchResultsWindow(QWidget):
    def __init__(self, main):
        super().__init__(main, Qt.Window)
        self.main = main
        self._running = False
        self._stop = False
        self._info = {}        # info_key(file) -> {"D": str, <extra column>: str}
        self._info_cols = []   # extra columns (after D), from the loaded info CSV
        self._info_source = ""
        self.setWindowTitle("Batch Files — PyLight table & figures of many fits")
        constants.fit_to_screen(self, 1150, 780)
        self._init_ui()
        self._refresh_files()

    # ------------------------------------------------------------------ UI
    def _browse_row(self, line_edit, slot):
        row = QHBoxLayout()
        row.addWidget(line_edit, 1)
        btn = QPushButton("...")
        btn.setFixedWidth(36)
        btn.clicked.connect(slot)
        row.addWidget(btn)
        return row

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        default_dir = self._default_dir()

        # 1. Input
        grp_in = QGroupBox("1. Fits (.out) to process")
        f_in = QFormLayout(grp_in)
        self.txt_dir = QLineEdit(default_dir)
        self._last_dir = default_dir
        self.txt_dir.editingFinished.connect(self._on_dir_changed)
        f_in.addRow("Directory:", self._browse_row(self.txt_dir, self._browse_dir))
        self.txt_pattern = QLineEdit("*.out")
        self.txt_pattern.setToolTip("Glob pattern of the file names, e.g. *.out, NGC*_r_*.out, *_mc*.out")
        self.txt_pattern.textChanged.connect(self._refresh_files)
        f_in.addRow("Pattern:", self.txt_pattern)
        self.chk_recursive = QCheckBox("Include subfolders")
        self.chk_recursive.toggled.connect(self._refresh_files)
        f_in.addRow("", self.chk_recursive)
        self.lbl_count = QLabel("")
        self.lbl_count.setProperty("role", "mutedLabel")
        f_in.addRow("", self.lbl_count)

        # 2. PyLight
        grp_pl = QGroupBox("2. PyLight configuration")
        f_pl = QFormLayout(grp_pl)
        btn_cfg = QPushButton("Open Configuration Editor...")
        btn_cfg.setToolTip("Same configuration as the Results tab (changes apply to both)")
        btn_cfg.clicked.connect(self._open_config)
        f_pl.addRow(btn_cfg)
        self.sb_dist = QDoubleSpinBox()
        self.sb_dist.setRange(0, 1e6)
        self.sb_dist.setDecimals(4)
        self.sb_dist.setValue(self.main.sb_gal_dist.value() if hasattr(self.main, 'sb_gal_dist') else 0.0)
        self.sb_dist.setToolTip("Galaxy distance in Mpc, for masses and SFRs of V4 files\n"
                                "(V5 files use their own LumDistInMpc).\n"
                                "Used for every fit whose D is empty in the file table.")
        f_pl.addRow("Default D (Mpc):", self.sb_dist)
        info_row = QHBoxLayout()
        btn_load_info = QPushButton("Load CSV...")
        btn_load_info.setToolTip("CSV with one row per galaxy: a column with the .out / spectrum name\n"
                                 "(file, name, spectrum...) and the distance (D, D_Mpc, dist, distance...).\n"
                                 "Other columns (galaxy, z, type...) are copied to the output table.")
        btn_load_info.clicked.connect(self._on_load_info)
        btn_save_info = QPushButton("Save CSV...")
        btn_save_info.setToolTip("Save the file table (name, D and the other columns) as a CSV")
        btn_save_info.clicked.connect(self._on_save_info)
        btn_clear_info = QPushButton("Clear")
        btn_clear_info.setToolTip("Forget the galaxy info (every fit uses the default D)")
        btn_clear_info.clicked.connect(self._on_clear_info)
        self.btn_load_info, self.btn_save_info = btn_load_info, btn_save_info
        info_row.addWidget(btn_load_info)
        info_row.addWidget(btn_save_info)
        info_row.addWidget(btn_clear_info)
        f_pl.addRow("Galaxy info:", info_row)
        self.lbl_info = QLabel("Edit D (and other columns) in the file table, or load a CSV.")
        self.lbl_info.setProperty("role", "mutedLabel")
        self.lbl_info.setWordWrap(True)
        f_pl.addRow("", self.lbl_info)

        # 3. Output
        grp_out = QGroupBox("3. Output")
        f_out = QFormLayout(grp_out)
        self.txt_csv = QLineEdit(os.path.join(default_dir, "pylight_props.csv"))
        f_out.addRow("Table (.csv):", self._browse_row(self.txt_csv, self._browse_csv))
        self.chk_figs = QCheckBox("Save one figure per fit")
        self.chk_figs.setChecked(True)
        f_out.addRow("", self.chk_figs)
        self.txt_fig_dir = QLineEdit(os.path.join(default_dir, "figures"))
        f_out.addRow("Figures directory:", self._browse_row(self.txt_fig_dir, self._browse_fig_dir))
        fmt_row = QHBoxLayout()
        self.combo_fmt = QComboBox()
        self.combo_fmt.addItems(["png", "pdf", "svg"])
        self.spin_dpi = QSpinBox()
        self.spin_dpi.setRange(50, 600)
        self.spin_dpi.setValue(150)
        fmt_row.addWidget(QLabel("Format:"))
        fmt_row.addWidget(self.combo_fmt)
        fmt_row.addSpacing(16)
        fmt_row.addWidget(QLabel("DPI:"))
        fmt_row.addWidget(self.spin_dpi)
        fmt_row.addStretch()
        f_out.addRow("", fmt_row)
        self.chk_figs.toggled.connect(self.txt_fig_dir.setEnabled)
        self.chk_figs.toggled.connect(self.combo_fmt.setEnabled)
        self.chk_figs.toggled.connect(self.spin_dpi.setEnabled)

        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.addWidget(grp_in)
        lv.addWidget(grp_pl)
        lv.addWidget(grp_out)
        run_row = QHBoxLayout()
        self.btn_run = QPushButton("Process All")
        self.btn_run.setStyleSheet("background-color: #10B981; color: white; font-size: 14px; "
                                   "font-weight: bold; padding: 6px;")
        self.btn_run.clicked.connect(self._on_run)
        self.btn_stop = QPushButton("Stop")
        self.btn_stop.setStyleSheet("background-color: #EF4444; color: white; font-size: 14px; "
                                    "font-weight: bold; padding: 6px;")
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self._on_stop)
        run_row.addWidget(self.btn_run, 3)
        run_row.addWidget(self.btn_stop, 1)
        lv.addLayout(run_row)
        lv.addStretch()

        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.addWidget(QLabel("Files and galaxy info (double-click a cell to edit)"))
        self.tbl_files = QTableWidget(0, 2)
        self.tbl_files.verticalHeader().setVisible(False)
        self.tbl_files.itemChanged.connect(self._on_cell_edited)
        rv.addWidget(self.tbl_files, 2)
        self.progress = QProgressBar()
        rv.addWidget(self.progress)
        self.txt_log = QTextEdit()
        self.txt_log.setReadOnly(True)
        self.txt_log.setStyleSheet("background-color: #0F172A; color: #38BDF8; "
                                   "font-family: 'Courier New', monospace; font-size: 12px; "
                                   "border-radius: 6px; padding: 8px;")
        rv.addWidget(self.txt_log, 1)

        # left panel scrolls: the window can be made small (old monitors)
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setFrameShape(QFrame.NoFrame)
        left_scroll.setWidget(left)

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(left_scroll)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([520, 630])
        layout.addWidget(splitter)

    def _default_dir(self):
        """Folder of the fit open in the Results tab, else the Step 3 output folder, else '.'."""
        files = getattr(self.main, 'results_files', None) or []
        if files and os.path.dirname(files[0]):
            return self._rel(os.path.dirname(files[0]))
        out = self.main.txt_out_dir.text().strip() if hasattr(self.main, 'txt_out_dir') else ""
        return out.rstrip("/") or "."

    # ------------------------------------------------------------------ files
    def _files(self):
        return find_out_files(self.txt_dir.text().strip(), self.txt_pattern.text(),
                              self.chk_recursive.isChecked())

    def _refresh_files(self, *_):
        files = self._files()
        self._fill_table(files)
        self.lbl_count.setText(f"{len(files)} file(s) match" if files
                               else "No file matches the pattern in this directory")
        self.btn_run.setEnabled(bool(files) and not self._running)

    # ------------------------------------------------------------------ galaxy info
    def _columns(self):
        return ["File", "D (Mpc)"] + list(self._info_cols)

    def _fill_table(self, files):
        root = self.txt_dir.text().strip() or "."
        cols = self._columns()
        t = self.tbl_files
        t.blockSignals(True)
        t.clear()
        t.setColumnCount(len(cols))
        t.setHorizontalHeaderLabels(cols)
        t.setRowCount(len(files))
        for i, f in enumerate(files):
            item = QTableWidgetItem(os.path.relpath(f, root))
            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
            item.setData(Qt.UserRole, f)
            t.setItem(i, 0, item)
            info = self._info.get(info_key(f), {})
            t.setItem(i, 1, QTableWidgetItem(str(info.get("D", ""))))
            for j, c in enumerate(self._info_cols, 2):
                t.setItem(i, j, QTableWidgetItem(str(info.get(c, ""))))
        hdr = t.horizontalHeader()
        hdr.setSectionResizeMode(QHeaderView.ResizeToContents)
        if len(cols) > 2:
            hdr.setStretchLastSection(True)
        t.blockSignals(False)

    def _on_cell_edited(self, item):
        if item.column() == 0:
            return
        f = self.tbl_files.item(item.row(), 0).data(Qt.UserRole)
        col = "D" if item.column() == 1 else self._info_cols[item.column() - 2]
        text = item.text().strip()
        if col == "D" and text and parse_distance(text) is None:
            self.txt_log.append(f"⚠ D of {os.path.basename(f)} is not a number: '{text}' (default D will be used)")
        self._info.setdefault(info_key(f), {})[col] = text

    def _on_load_info(self):
        path, _ = QFileDialog.getOpenFileName(self, "Load galaxy info (CSV)", self.txt_dir.text(),
                                              "Tables (*.csv *.txt *.tsv *.dat);;All Files (*)")
        if not path:
            return
        try:
            name_col, dist_col, df = read_galaxy_info(path)
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "Galaxy info", f"Could not read {path}:\n{e}")
            return
        self._info_cols = [c for c in df.columns if c not in (name_col, dist_col)]
        self._info = {}
        for _, r in df.iterrows():
            row = {c: r[c] for c in self._info_cols}
            row["D"] = r[dist_col] if dist_col else ""
            self._info.setdefault(info_key(r[name_col]), row)
        self._info_source = os.path.basename(path)
        files = self._files()
        self._fill_table(files)
        matched = sum(info_key(f) in self._info for f in files)
        unknown = sorted(set(self._info) - {info_key(f) for f in files})
        msg = (f"{self._info_source}: names from '{name_col}', D from '{dist_col}'" if dist_col
               else f"{self._info_source}: names from '{name_col}', no distance column (D, D_Mpc, dist, distance...)")
        msg += f" — {matched}/{len(files)} fit(s) matched"
        self.lbl_info.setText(msg)
        self.txt_log.append("📋 " + msg)
        if unknown:
            self.txt_log.append(f"   {len(unknown)} row(s) without a matching .out: " + ", ".join(unknown[:10])
                                + (" ..." if len(unknown) > 10 else ""))
        if not dist_col:
            QMessageBox.warning(self, "Galaxy info", "No distance column found (D, D_Mpc, dist, distance...):\n"
                                "the other columns were loaded; type D in the table or use the default D.")

    def _on_save_info(self):
        start = os.path.join(self.txt_dir.text().strip() or ".", "galaxy_info.csv")
        path, _ = QFileDialog.getSaveFileName(self, "Save galaxy info (CSV)", start,
                                              "CSV Table (*.csv);;All Files (*)")
        if not path:
            return
        t = self.tbl_files
        rows = []
        for i in range(t.rowCount()):
            row = {"file": t.item(i, 0).text(), "D_Mpc": t.item(i, 1).text()}
            for j, c in enumerate(self._info_cols, 2):
                row[c] = t.item(i, j).text()
            rows.append(row)
        try:
            pd.DataFrame(rows, columns=["file", "D_Mpc"] + list(self._info_cols)).to_csv(path, index=False)
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "Galaxy info", f"Could not save {path}:\n{e}")
            return
        self.txt_log.append(f"💾 Galaxy info saved: {path}")

    def _on_clear_info(self):
        self._info, self._info_cols, self._info_source = {}, [], ""
        self.lbl_info.setText("Edit D (and other columns) in the file table, or load a CSV.")
        self._refresh_files()

    def _per_file(self, files):
        """{file: {"D": ..., extras}} for batch_results, or None when there is no galaxy info."""
        has_info = self._info_cols or any(str(v.get("D", "")).strip() for v in self._info.values())
        if not has_info:
            return None
        out = {}
        for f in files:
            info = self._info.get(info_key(f), {})
            row = {"D": info.get("D", "")}
            row.update({c: info.get(c, "") for c in self._info_cols})
            out[f] = row
        return out

    def _on_dir_changed(self):
        """New directory: outputs follow it while they still point to the old default place."""
        d = self.txt_dir.text().strip() or "."
        old = self._last_dir
        if old != d:
            if self.txt_csv.text() == os.path.join(old, "pylight_props.csv"):
                self.txt_csv.setText(os.path.join(d, "pylight_props.csv"))
            if self.txt_fig_dir.text() == os.path.join(old, "figures"):
                self.txt_fig_dir.setText(os.path.join(d, "figures"))
        self._last_dir = d
        self._refresh_files()

    def _browse_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Directory with the .out files", self.txt_dir.text())
        if d:
            self.txt_dir.setText(self._rel(d))
            self._on_dir_changed()

    def _browse_csv(self):
        f, _ = QFileDialog.getSaveFileName(self, "Save PyLight table", self.txt_csv.text(),
                                           "CSV Table (*.csv);;TXT Table (*.txt);;All Files (*)")
        if f:
            self.txt_csv.setText(self._rel(f))

    def _browse_fig_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Directory for the figures", self.txt_fig_dir.text())
        if d:
            self.txt_fig_dir.setText(self._rel(d))

    @staticmethod
    def _rel(path):
        """Relative to the working folder when inside it (as the other path fields)."""
        rel = os.path.relpath(path)
        return path if rel.startswith("..") else rel

    # ------------------------------------------------------------------ config
    def _open_config(self):
        if hasattr(self.main, '_sync_pylight_zs'):
            self.main._sync_pylight_zs()
        dlg = PylightConfigDialog(self, self.main.pylight_config)
        if dlg.exec_() == QDialog.Accepted:
            self.main.pylight_config = dlg.config
            if getattr(self.main, 'parsed_output', None) is not None:
                self.main._plot_results()  # keep the Results tab in sync
            self.txt_log.append("PyLight configuration updated.")

    # ------------------------------------------------------------------ run
    def _on_stop(self):
        self._stop = True
        self.btn_stop.setEnabled(False)
        self.txt_log.append("Stopping after the current file...")

    def _on_run(self):
        files = self._files()
        if not files:
            QMessageBox.warning(self, "Batch Files", "No .out file matches the pattern in this directory.")
            return
        csv_path = self.txt_csv.text().strip()
        if not csv_path:
            QMessageBox.warning(self, "Batch Files", "Choose the table (.csv) file.")
            return
        fig_dir = self.txt_fig_dir.text().strip() if self.chk_figs.isChecked() else None
        if self.chk_figs.isChecked() and not fig_dir:
            QMessageBox.warning(self, "Batch Files", "Choose the figures directory.")
            return
        if os.path.exists(csv_path):
            r = QMessageBox.question(self, "Batch Files", f"{csv_path} exists. Overwrite it?",
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
            if r != QMessageBox.Yes:
                return

        if hasattr(self.main, '_sync_pylight_zs'):
            self.main._sync_pylight_zs()  # metallicities of the Step 3 Base File
        config = dict(self.main.pylight_config)
        root = self.txt_dir.text().strip() or "."

        self._running, self._stop = True, False
        self.btn_run.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.progress.setMaximum(len(files))
        self.progress.setValue(0)
        self.txt_log.append(f"Processing {len(files)} fit(s) from {root} ({self.txt_pattern.text()})...")
        per_file = self._per_file(files)
        if per_file is not None:
            own = sum(parse_distance(v.get("D")) is not None for v in per_file.values())
            self.txt_log.append(f"Galaxy info: {own} fit(s) with their own D, {len(files) - own} with the "
                                f"default D = {self.sb_dist.value():g} Mpc")

        def progress(i, n, path, err):
            self.progress.setValue(i)
            name = os.path.relpath(path, root)
            self.txt_log.append(f"  [{i}/{n}] {name}: " + (f"skipped — {err}" if err else "ok"))
            QApplication.processEvents()

        try:
            res = batch_results(files, config, gal_dist=self.sb_dist.value(), csv_path=csv_path,
                                fig_dir=fig_dir, fig_format=self.combo_fmt.currentText(),
                                dpi=self.spin_dpi.value(), root=root,
                                progress=progress, should_stop=lambda: self._stop,
                                per_file=per_file)
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "Batch Files", f"Batch failed:\n{e}")
            res = None
        finally:
            self._running = False
            self.btn_stop.setEnabled(False)
            self._refresh_files()

        if res is None:
            return
        msg = []
        if res['table']:
            msg.append(f"Table ({len(res['rows'])} fit(s)): {res['table']}")
        else:
            msg.append("No fit could be read: no table written.")
        if fig_dir:
            msg.append(f"{len(res['figures'])} figure(s) in {fig_dir}")
        if res['errors']:
            msg.append(f"{len(res['errors'])} file(s) skipped (see the log)")
        if res['stopped']:
            msg.append("Stopped before the end.")
        for m in msg:
            self.txt_log.append("✔ " + m)
        if hasattr(self.main, 'statusBar'):
            self.main.statusBar().showMessage("Batch Files: " + "; ".join(msg))
        QMessageBox.information(self, "Batch Files", "\n".join(msg))
