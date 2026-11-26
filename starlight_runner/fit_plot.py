"""
fit_plot.py — the Step 4 figure of a STARLIGHT fit (observed × synthetic spectrum,
residuals and population vectors), drawn on any matplotlib Figure.

Used by the GUI (Results tab) and by the batch export of many .out files.
"""
import os

import numpy as np

from .pylight_reader import agn_fc_exponent, agn_bb_temperature
from .montecarlo import mean_and_std


def draw_fit(fig, data, config):
    """
    Draw the fit ``data`` (dict from ``batch.read_fit`` / the Results tab: pars,
    ParList, pop, popComps, spec, filename, version, optional 'mc' set) on the
    matplotlib Figure ``fig`` (cleared first), using the PyLight ``config``.
    Returns False if there is nothing to draw.
    """
    fig.clear()
    if data is None:
        return False
    spec = data['spec']
    pop = data['pop']
    filename = data['filename']
    if len(spec) == 0:
        return False

    # Monte Carlo sets: every plotted quantity is computed per realization and
    # shown as the mean with the std of the N fits as error bar; single fits have no bars.
    mc = data.get('mc')
    err_kw = dict(ecolor='#334155', elinewidth=1.0, capsize=2)

    def _norm(v):
        return v * (100.0 / np.sum(v)) if np.sum(v) > 0 else v

    runs = [(_norm(p[:, 0]), _norm(p[:, 2])) for p in (mc['pop'] if mc else [pop])]

    def agg(fn):
        """fn(x_j, mu_j) of each run -> (mean, error or None)."""
        vals = np.array([fn(x, m) for x, m in runs], dtype=float)
        if not mc:
            return vals[0], None
        mean, std, _ = mean_and_std(vals, axis=0)
        return mean, std

    # Determine number of bottom subplots based on AGN flags
    plot_fc = config.get("IsAGNComp", False) or config.get("OnlyFC", False)
    plot_hd = config.get("IsAGNComp", False) and not config.get("OnlyFC", False)
    
    n_cols = 3 + (1 if plot_fc else 0) + (1 if plot_hd else 0)
    gs = fig.add_gridspec(3, n_cols, height_ratios=[2.5, 1.0, 2.0], hspace=0.3, wspace=0.15)
        
    ax_top = fig.add_subplot(gs[0, :])
    ax_res = fig.add_subplot(gs[1, :], sharex=ax_top)
    
    ax_pop_all = fig.add_subplot(gs[2, 0])
    ax_pop_z = fig.add_subplot(gs[2, 1], sharey=ax_pop_all)
    ax_pop_bin = fig.add_subplot(gs[2, 2], sharey=ax_pop_all)
    
    ax_agn_fc = None
    ax_agn_hd = None
    curr_col = 3
    
    if plot_fc:
        ax_agn_fc = fig.add_subplot(gs[2, curr_col], sharey=ax_pop_all)
        curr_col += 1
        
    if plot_hd:
        ax_agn_hd = fig.add_subplot(gs[2, curr_col], sharey=ax_pop_all)

    # Common styling for plots
    axes_to_style = [ax_top, ax_res, ax_pop_all, ax_pop_z, ax_pop_bin]
    if ax_agn_fc: axes_to_style.append(ax_agn_fc)
    if ax_agn_hd: axes_to_style.append(ax_agn_hd)
    
    for ax in axes_to_style:
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.grid(True, linestyle=":", alpha=0.6)

    # Columns for StSyntesis: 0:l_obs, 1:f_obs, 2:f_syn, 3:wei
    l_obs = spec[:, 0]
    wei = spec[:, 3]
    if mc:
        specs = np.array(mc['spec'], dtype=float)
        f_obs = np.nanmean(specs[:, :, 1], axis=0)
        f_syn, e_syn, _ = mean_and_std(specs[:, :, 2], axis=0)
        residual = np.nanmean(specs[:, :, 1] - specs[:, :, 2], axis=0)
    else:
        f_obs = spec[:, 1]
        f_syn = spec[:, 2]
        residual = f_obs - f_syn

    # Top Plot: Observed vs Synthetic
    if mc:
        ax_top.plot(l_obs, f_obs, color="#0F172A", lw=1.1, label=f"Observed (mean of {mc['n']})")
        ax_top.fill_between(l_obs, f_syn - e_syn, f_syn + e_syn, color="#DC2626", alpha=0.3, lw=0)
        ax_top.plot(l_obs, f_syn, color="#DC2626", lw=1.3, label="Synthetic (mean ± std)")
    else:
        ax_top.plot(l_obs, f_obs, color="#0F172A", lw=1.1, label="Observed")
        ax_top.plot(l_obs, f_syn, color="#DC2626", lw=1.3, label="Synthetic")

    # Flag masked points with continuous lines
    mask_regions = np.where(wei <= 0.0)[0]
    segments = []
    if len(mask_regions) > 0:
        segments = np.split(mask_regions, np.where(np.diff(mask_regions) != 1)[0] + 1)
    if config.get("pltmask", False):
        mask_regions = np.where(wei <= 0.0)[0]
        if len(mask_regions) > 0:
            segments = np.split(mask_regions, np.where(np.diff(mask_regions) != 1)[0] + 1)
            for idx, seg in enumerate(segments):
                lbl = "Masked" if idx == 0 else None
                ax_top.plot(l_obs[seg], f_obs[seg], color="cyan", lw=1.5, label=lbl, zorder=3)

    ax_top.set_ylabel("Normalized Flux", fontsize=11, fontweight='normal')
    
    chi2 = 0; adev = 0; av = 0; snr = 0
    for i, p in enumerate(data['ParList']):
        if 'chi2/Nl_eff' in p or 'chi2]' in p: chi2 = data['pars'][i]
        if 'adev' in p: adev = data['pars'][i]
        if 'AV_min' in p: av = data['pars'][i]
        if 'S/N' in p: snr = data['pars'][i]
        
    if mc:
        title = (f"{os.path.splitext(filename)[0]} — Monte Carlo: mean of N = {mc['n']} fits "
                 "(errors: std)")
    else:
        title = filename
    ax_top.set_title(title, fontsize=12, fontweight="bold", pad=10)
    ax_top.legend(loc="upper right", frameon=True, facecolor='white', edgecolor='#E2E8F0', fancybox=True)

    # Residuals Plot
    ax_res.plot(l_obs, residual, color="#1E293B", lw=1.0)
    
    # Plot mask on residuals too
    if config.get("pltmask", False):
        if len(mask_regions) > 0:
            for seg in segments:
                ax_res.plot(l_obs[seg], residual[seg], color="cyan", lw=1.5, zorder=3)
                
    ax_res.axhline(0, color="#3B82F6", linestyle="--", lw=1.2)
    ax_res.set_xlabel(r"Wavelength ($\AA$)", fontsize=11, fontweight='normal')
    ax_res.set_ylabel("Residual", fontsize=10, fontweight='normal')

    if len(pop) > 0:
        age_yr = pop[:, 3]
        Z_j = pop[:, 4]

        # Plot 1: ax_pop_all (Sum of all metallicities)
        ax_pop_all.set_xlim(5, 10.5)
        ax_pop_all.set_ylim(0, 100)
        ax_pop_all.set_xlabel('log Age (yr)', fontsize=10)
        ax_pop_all.set_ylabel('Fraction (%)', fontsize=10)
        
        unique_ages = np.unique(age_yr)
        sum_x, e_sum_x = agg(lambda x, m: [np.sum(x[age_yr == a]) for a in unique_ages])
        sum_m, e_sum_m = agg(lambda x, m: [np.sum(m[age_yr == a]) for a in unique_ages])
        log_ages = np.log10(np.where(unique_ages > 0, unique_ages, 1))
        
        ax_pop_all.bar(log_ages, sum_x, width=0.4, align='center', color='#3B82F6', alpha=0.35, edgecolor='#1D4ED8', lw=1.2, label=r'$\Sigma x_j$ (Light)',
                       yerr=e_sum_x, error_kw=err_kw)
        ax_pop_all.bar(log_ages, sum_m, width=0.2, align='center', color='None', edgecolor='#991B1B', lw=1.5, ls='dotted', label=r'$\Sigma \mu_j$ (Mass)',
                       yerr=e_sum_m, error_kw=dict(err_kw, ecolor='#991B1B'))
        ax_pop_all.legend(loc='upper right', frameon=True, facecolor='white', edgecolor='#E2E8F0', fontsize=9)
        ax_pop_all.set_title("Summed Populations", fontsize=11, fontweight="bold", pad=8)

        # Plot 2: ax_pop_z (Fractions by Metallicity)
        ax_pop_z.set_xlim(5, 10.5)
        ax_pop_z.set_ylim(0, 100)
        ax_pop_z.set_xlabel('log Age (yr)', fontsize=10)
        ax_pop_z.set_yticks([])
        ax_pop_z.spines['left'].set_visible(False)
        
        # metallicities of the base (Step 3 Base File); if they do not
        # match this fit's components, use the ones in the .out itself
        zs = np.asarray(config.get('Zs') or [], dtype=float)
        zs = zs[zs > 0]  # Z = 0 is always AGN, never a stellar metallicity
        matches = zs.size and np.isclose(Z_j[:, None], zs[None, :], rtol=1e-4, atol=0).any()
        if not matches:
            zs = np.unique(Z_j[Z_j > 0])
        zscolor = ['#EF4444', '#D946EF', '#3B82F6', '#0F172A', '#06B6D4', '#10B981', '#F59E0B']
        zswidth = [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]
        zsun = config.get('zsun', 0.0152)
        
        c = 0
        p_y = 100
        for z in zs:
            mask = np.isclose(Z_j, z, rtol=1e-4, atol=0)
            if not np.any(mask): continue
            color = zscolor[c % len(zscolor)]
            width = zswidth[c % len(zswidth)]
            
            a_z = age_yr[mask]
            log_a_z = np.log10(np.where(a_z > 0, a_z, 1))
            z_x, e_z_x = agg(lambda x, m: x[mask])
            z_m, e_z_m = agg(lambda x, m: m[mask])
            ax_pop_z.bar(log_a_z, z_x, width=width, align='center', color=color, alpha=0.35, edgecolor=color, lw=1.2,
                         yerr=e_z_x, error_kw=dict(err_kw, ecolor=color))
            ax_pop_z.bar(log_a_z, z_m, width=width/2.0, align='center', color='None', edgecolor=color, lw=1.5, ls='dotted',
                         yerr=e_z_m, error_kw=dict(err_kw, ecolor=color))
            
            p_y -= 12
            if p_y > 27:
                ax_pop_z.text(5.2, p_y, f"{z/zsun:.2f} Z_sun", fontsize=9, color=color, fontweight='normal')
            c += 1
        
        ax_pop_z.set_title("Fractions by Metallicity", fontsize=11, fontweight="bold", pad=8)

        # Plot 3: ax_pop_bin (Binned vectors)
        ax_pop_bin.set_xlim(5, 10.5)
        ax_pop_bin.set_ylim(0, 100)
        ax_pop_bin.set_xlabel('log Age (yr)', fontsize=10)
        ax_pop_bin.set_yticks([])
        ax_pop_bin.spines['left'].set_visible(False)
        
        bin_pop_vec = config.get('BinPopVec', {})
        bin_labels = config.get('BinPopVecLab', list(bin_pop_vec.keys()))
        
        macolor = ['#3B82F6', '#D946EF', '#EF4444', '#0F172A', '#06B6D4', '#10B981', '#F59E0B']
        c = 0
        p_y = 100
        for label in bin_labels:
            if label not in bin_pop_vec: continue
            bounds = bin_pop_vec[label]
            mask = (age_yr > bounds[0]) & (age_yr <= bounds[1])
            b_x, e_b_x = agg(lambda x, m: np.sum(x[mask]))
            b_m, e_b_m = agg(lambda x, m: np.sum(m[mask]))
            b_center = (np.log10(max(bounds[0], 1)) + np.log10(bounds[1])) / 2.0
            
            color = macolor[c % len(macolor)]
            ax_pop_bin.bar(b_center, b_x, width=0.4, align='center', color=color, alpha=0.35, edgecolor=color, lw=1.2,
                           yerr=e_b_x, error_kw=dict(err_kw, ecolor=color))
            ax_pop_bin.bar(b_center, b_m, width=0.2, align='center', color='None', edgecolor=color, lw=1.5, ls='dotted',
                           yerr=e_b_m, error_kw=dict(err_kw, ecolor=color))
            
            p_y -= 12
            if p_y > 27:
                ax_pop_bin.text(5.2, p_y, label, fontsize=9, color=color, fontweight='normal')
            c += 1
        
        ax_pop_bin.set_title("Binned Vectors", fontsize=11, fontweight="bold", pad=8)

        if plot_fc or plot_hd:
            nu, fc_idx = [], []
            bb, bb_idx = [], []
            popComps = data.get('popComps', [])
            
            # agn_fc_<alpha> / agn_bb_<T> (same rules as pylight_reader / urutau)
            for i, comp in enumerate(popComps):
                alpha = agn_fc_exponent(comp)
                temp = agn_bb_temperature(comp)
                if alpha is not None:
                    nu.append(alpha)
                    fc_idx.append(i)
                elif temp is not None:
                    bb.append(temp)
                    bb_idx.append(i)
                    
            if ax_agn_fc:
                ax_agn_fc.spines['left'].set_visible(False)
                ax_agn_fc.set_yticks([])
                if len(nu) > 0:
                    fc_x, e_fc_x = agg(lambda x, m: x[fc_idx])
                    ax_agn_fc.bar(nu, fc_x, width=0.1, align='center', color='#8B5CF6', alpha=0.5, edgecolor='#6D28D9',
                                  yerr=e_fc_x, error_kw=dict(err_kw, ecolor='#6D28D9'))
                ax_agn_fc.set_title('FC', fontsize=11, fontweight="bold", pad=8)
                ax_agn_fc.set_xlabel(r'Index $\alpha$', fontsize=10)
                
            if ax_agn_hd:
                ax_agn_hd.spines['left'].set_visible(False)
                ax_agn_hd.set_yticks([])
                if len(bb) > 0:
                    bb_x, e_bb_x = agg(lambda x, m: x[bb_idx])
                    ax_agn_hd.bar(bb, bb_x, width=50, align='center', color='#F59E0B', alpha=0.5, edgecolor='#B45309',
                                  yerr=e_bb_x, error_kw=dict(err_kw, ecolor='#B45309'))
                ax_agn_hd.set_title('Hot Dust', fontsize=11, fontweight="bold", pad=8)
                ax_agn_hd.set_xlabel('T (K)', fontsize=10)
    return True
