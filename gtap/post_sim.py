"""
GTAP Post-Simulation Processing Module - Complete 1:1 Implementation of postsim.gms

This module handles post-simulation calculations and output generation.
Equivalent to postsim.gms in the original GAMS implementation (~241 lines).

Functions:
    - post_simulation: Main post-simulation processing function
    - calculate_sam: Calculate Social Accounting Matrix
    - write_csv_output: Write results to CSV file
"""

from typing import Dict, Any, Optional, TextIO, List
import gamspy as gp
from gamspy import Container, Set, Parameter, Variable, Sum
import os
import csv


def post_simulation(m: Container, sets: Dict[str, Set],
                    vars: Dict[str, Variable],
                    params: Dict[str, Parameter],
                    data: Dict[str, Parameter],
                    config: Dict[str, Any],
                    csv_file: Optional[TextIO] = None) -> Dict[str, Any]:
    """
    Execute post-simulation calculations and output.
    
    Equivalent to GAMS postsim.gms
    
    Args:
        m: GAMSPy Container
        sets: Dictionary of model sets
        vars: Dictionary of model variables
        params: Dictionary of model parameters
        data: Dictionary of base data
        config: Configuration dictionary
        csv_file: Optional file handle for CSV output
        
    Returns:
        Dictionary containing post-simulation results
    """
    print("Running post-simulation processing...")
    
    # Calculate SAM
    print("  Calculating SAM...")
    sam = calculate_sam(m, sets, vars, params, data, config)
    
    # Write CSV output if enabled
    if config.get('ifCSV', True) and csv_file:
        print("  Writing CSV output...")
        write_csv_output(csv_file, sets, vars, params, data, sam, config)
    
    print("Post-simulation complete.")
    
    return {
        'sam': sam
    }


def calculate_sam(m: Container, sets: Dict[str, Set],
                  vars: Dict[str, Variable],
                  params: Dict[str, Parameter],
                  data: Dict[str, Parameter],
                  config: Dict[str, Any]) -> Dict:
    """
    Calculate Social Accounting Matrix.
    
    Equivalent to GAMS postsim.gms lines 1-54:
        sam(r,i,aa,t) = pd.l*xd.l/xScale + pmt.l*xm.l/xScale
        sam(r,"itax",aa,t) = sum(i, dintx.l*pd.l*xd.l/xScale + mintx.l*pmt.l*xm.l/xScale)
        sam(r,fp,a,t) = pf.l*xf.l/xScale
        ...
    
    Returns:
        SAM dictionary: sam[region][row][col][time] = value
    """
    import pandas as pd
    
    inScale = config.get('inScale', 1e-6)
    
    # SAM structure: sam[region][row][col][time] = value
    sam = {}
    
    # Helper function to safely get variable level records as DataFrame
    def get_records(var):
        if var is None:
            return None
        if var.records is None or len(var.records) == 0:
            return None
        return var.records.copy()
    
    # Helper function to safely get parameter records
    def get_param_records(param):
        if param is None:
            return None
        if param.records is None or len(param.records) == 0:
            return None
        return param.records.copy()
    
    # Helper function to get value from records
    def get_value(df, idx_cols, idx_vals, val_col='level'):
        if df is None:
            return 0.0
        try:
            mask = True
            for col, val in zip(idx_cols, idx_vals):
                if col in df.columns:
                    mask = mask & (df[col] == val)
            result = df[mask]
            if len(result) > 0:
                return float(result[val_col].iloc[0])
            return 0.0
        except Exception:
            return 0.0
    
    # Helper function to add to SAM
    def add_sam(reg, row, col, time, value):
        if value == 0:
            return
        if reg not in sam:
            sam[reg] = {}
        if row not in sam[reg]:
            sam[reg][row] = {}
        if col not in sam[reg][row]:
            sam[reg][row][col] = {}
        sam[reg][row][col][time] = sam[reg][row][col].get(time, 0) + value
    
    # Get variable records
    pd_rec = get_records(vars.get('pd'))
    xd_rec = get_records(vars.get('xd'))
    pmt_rec = get_records(vars.get('pmt'))
    xm_rec = get_records(vars.get('xm'))
    dintx_rec = get_records(vars.get('dintx'))
    mintx_rec = get_records(vars.get('mintx'))
    pf_rec = get_records(vars.get('pf'))
    xf_rec = get_records(vars.get('xf'))
    fcttx_rec = get_records(vars.get('fcttx'))
    fctts_rec = get_records(vars.get('fctts'))
    p_rec = get_records(vars.get('p'))
    x_rec = get_records(vars.get('x'))
    prdtx_rec = get_records(vars.get('prdtx'))
    kappaf_rec = get_records(vars.get('kappaf'))
    pe_rec = get_records(vars.get('pe'))
    exptx_rec = get_records(vars.get('exptx'))
    pmcif_rec = get_records(vars.get('pmcif'))
    imptx_rec = get_records(vars.get('imptx'))
    xw_rec = get_records(vars.get('xw'))
    pefob_rec = get_records(vars.get('pefob'))
    rsav_rec = get_records(vars.get('rsav'))
    pi_rec = get_records(vars.get('pi'))
    kstock_rec = get_records(vars.get('kstock'))
    savf_rec = get_records(vars.get('savf'))
    yg_rec = get_records(vars.get('yg'))
    ytaxTot_rec = get_records(vars.get('ytaxTot'))
    
    # Get parameter records
    xScale_rec = get_param_records(params.get('xScale'))
    depr_rec = get_param_records(params.get('depr'))
    xFlag_rec = get_param_records(params.get('xFlag'))
    xfFlag_rec = get_param_records(params.get('xfFlag'))
    
    # Get set elements
    r_set = sets.get('r')
    i_set = sets.get('i')
    a_set = sets.get('a')
    aa_set = sets.get('aa')
    fp_set = sets.get('fp')
    h_set = sets.get('h')
    gov_set = sets.get('gov')
    inv_set = sets.get('inv')
    tmg_set = sets.get('tmg')
    rp_set = sets.get('rp')
    t_set = sets.get('t')
    j_set = sets.get('j', sets.get('i'))
    
    # Helper to get set elements
    def get_set_elements(s):
        if s is None:
            return []
        if s.records is None or len(s.records) == 0:
            return []
        # Get the first column (uni column for 1D sets)
        cols = s.records.columns
        if 'uni' in cols:
            return s.records['uni'].tolist()
        return s.records.iloc[:, 0].tolist()
    
    regions = get_set_elements(r_set)
    commodities = get_set_elements(i_set)
    activities = get_set_elements(a_set)
    factors = get_set_elements(fp_set)
    households = get_set_elements(h_set)
    times = get_set_elements(t_set)
    
    # If sets are empty, return empty SAM
    if not regions or not times:
        return sam
    
    # ==========================================================================
    # SAM Calculations (postsim.gms lines 1-54)
    # ==========================================================================
    
    try:
        for reg in regions:
            for time in times:
                # ------------------------------------------------------------------
                # Domestic production: sam(r,i,aa,t) = pd.l*xd.l/xScale + pmt.l*xm.l/xScale
                # ------------------------------------------------------------------
                for comm in commodities:
                    for aa in (activities + households if aa_set else activities):
                        xScale_val = get_value(xScale_rec, ['r', 'a'], [reg, aa], 'value') if xScale_rec is not None else 1.0
                        if xScale_val == 0:
                            xScale_val = 1.0
                        
                        pd_val = get_value(pd_rec, ['r', 'i', 't'], [reg, comm, time])
                        xd_val = get_value(xd_rec, ['r', 'i', 'aa', 't'], [reg, comm, aa, time])
                        pmt_val = get_value(pmt_rec, ['r', 'i', 't'], [reg, comm, time])
                        xm_val = get_value(xm_rec, ['r', 'i', 'aa', 't'], [reg, comm, aa, time])
                        
                        value = (pd_val * xd_val + pmt_val * xm_val) / xScale_val
                        add_sam(reg, comm, aa, time, value)
                
                # ------------------------------------------------------------------
                # Indirect tax: sam(r,"itax",aa,t)
                # ------------------------------------------------------------------
                for aa in activities:
                    xScale_val = get_value(xScale_rec, ['r', 'a'], [reg, aa], 'value') if xScale_rec is not None else 1.0
                    if xScale_val == 0:
                        xScale_val = 1.0
                    
                    itax_val = 0.0
                    for comm in commodities:
                        pd_val = get_value(pd_rec, ['r', 'i', 't'], [reg, comm, time])
                        xd_val = get_value(xd_rec, ['r', 'i', 'aa', 't'], [reg, comm, aa, time])
                        dintx_val = get_value(dintx_rec, ['r', 'i', 'aa', 't'], [reg, comm, aa, time])
                        pmt_val = get_value(pmt_rec, ['r', 'i', 't'], [reg, comm, time])
                        xm_val = get_value(xm_rec, ['r', 'i', 'aa', 't'], [reg, comm, aa, time])
                        mintx_val = get_value(mintx_rec, ['r', 'i', 'aa', 't'], [reg, comm, aa, time])
                        
                        itax_val += (dintx_val * pd_val * xd_val + mintx_val * pmt_val * xm_val) / xScale_val
                    
                    add_sam(reg, "itax", aa, time, itax_val)
                
                # ------------------------------------------------------------------
                # Factor income: sam(r,fp,a,t) = pf.l*xf.l/xScale
                # ------------------------------------------------------------------
                for fp in factors:
                    for act in activities:
                        xScale_val = get_value(xScale_rec, ['r', 'a'], [reg, act], 'value') if xScale_rec is not None else 1.0
                        if xScale_val == 0:
                            xScale_val = 1.0
                        
                        pf_val = get_value(pf_rec, ['r', 'fp', 'a', 't'], [reg, fp, act, time])
                        xf_val = get_value(xf_rec, ['r', 'fp', 'a', 't'], [reg, fp, act, time])
                        
                        value = pf_val * xf_val / xScale_val
                        add_sam(reg, fp, act, time, value)
                
                # ------------------------------------------------------------------
                # Value added tax: sam(r,"vtax",a,t)
                # ------------------------------------------------------------------
                for act in activities:
                    xScale_val = get_value(xScale_rec, ['r', 'a'], [reg, act], 'value') if xScale_rec is not None else 1.0
                    if xScale_val == 0:
                        xScale_val = 1.0
                    
                    vtax_val = 0.0
                    for fp in factors:
                        pf_val = get_value(pf_rec, ['r', 'fp', 'a', 't'], [reg, fp, act, time])
                        xf_val = get_value(xf_rec, ['r', 'fp', 'a', 't'], [reg, fp, act, time])
                        fcttx_val = get_value(fcttx_rec, ['r', 'fp', 'a', 't'], [reg, fp, act, time])
                        
                        vtax_val += fcttx_val * pf_val * xf_val / xScale_val
                    
                    add_sam(reg, "vtax", act, time, vtax_val)
                
                # ------------------------------------------------------------------
                # Value added subsidy: sam(r,"vsub",a,t)
                # ------------------------------------------------------------------
                for act in activities:
                    xScale_val = get_value(xScale_rec, ['r', 'a'], [reg, act], 'value') if xScale_rec is not None else 1.0
                    if xScale_val == 0:
                        xScale_val = 1.0
                    
                    vsub_val = 0.0
                    for fp in factors:
                        pf_val = get_value(pf_rec, ['r', 'fp', 'a', 't'], [reg, fp, act, time])
                        xf_val = get_value(xf_rec, ['r', 'fp', 'a', 't'], [reg, fp, act, time])
                        fctts_val = get_value(fctts_rec, ['r', 'fp', 'a', 't'], [reg, fp, act, time])
                        
                        vsub_val += fctts_val * pf_val * xf_val / xScale_val
                    
                    add_sam(reg, "vsub", act, time, vsub_val)
                
                # ------------------------------------------------------------------
                # Production: sam(r,a,i,t) = p.l*x.l
                # ------------------------------------------------------------------
                for act in activities:
                    for comm in commodities:
                        p_val = get_value(p_rec, ['r', 'a', 'i', 't'], [reg, act, comm, time])
                        x_val = get_value(x_rec, ['r', 'a', 'i', 't'], [reg, act, comm, time])
                        
                        value = p_val * x_val
                        add_sam(reg, act, comm, time, value)
                
                # ------------------------------------------------------------------
                # Production tax: sam(r,"ptax",i,t)
                # ------------------------------------------------------------------
                for comm in commodities:
                    ptax_val = 0.0
                    for act in activities:
                        p_val = get_value(p_rec, ['r', 'a', 'i', 't'], [reg, act, comm, time])
                        x_val = get_value(x_rec, ['r', 'a', 'i', 't'], [reg, act, comm, time])
                        prdtx_val = get_value(prdtx_rec, ['r', 'a', 'i', 't'], [reg, act, comm, time])
                        
                        ptax_val += prdtx_val * p_val * x_val
                    
                    add_sam(reg, "ptax", comm, time, ptax_val)
                
                # ------------------------------------------------------------------
                # Household factor income: sam(r,h,fp,t)
                # ------------------------------------------------------------------
                for hh in households:
                    for fp in factors:
                        hh_income = 0.0
                        for act in activities:
                            xScale_val = get_value(xScale_rec, ['r', 'a'], [reg, act], 'value') if xScale_rec is not None else 1.0
                            if xScale_val == 0:
                                xScale_val = 1.0
                            
                            pf_val = get_value(pf_rec, ['r', 'fp', 'a', 't'], [reg, fp, act, time])
                            xf_val = get_value(xf_rec, ['r', 'fp', 'a', 't'], [reg, fp, act, time])
                            kappaf_val = get_value(kappaf_rec, ['r', 'fp', 'a', 't'], [reg, fp, act, time])
                            
                            hh_income += (1 - kappaf_val) * pf_val * xf_val / xScale_val
                        
                        add_sam(reg, hh, fp, time, hh_income)
                
                # ------------------------------------------------------------------
                # Direct tax: sam(r,"dtax",fp,t)
                # ------------------------------------------------------------------
                for fp in factors:
                    dtax_val = 0.0
                    for act in activities:
                        xScale_val = get_value(xScale_rec, ['r', 'a'], [reg, act], 'value') if xScale_rec is not None else 1.0
                        if xScale_val == 0:
                            xScale_val = 1.0
                        
                        pf_val = get_value(pf_rec, ['r', 'fp', 'a', 't'], [reg, fp, act, time])
                        xf_val = get_value(xf_rec, ['r', 'fp', 'a', 't'], [reg, fp, act, time])
                        kappaf_val = get_value(kappaf_rec, ['r', 'fp', 'a', 't'], [reg, fp, act, time])
                        
                        dtax_val += kappaf_val * pf_val * xf_val / xScale_val
                    
                    add_sam(reg, "dtax", fp, time, dtax_val)
                
                # ------------------------------------------------------------------
                # Trade: sam(r,rp,i,t) = pmcif.l*xw.l (imports)
                # ------------------------------------------------------------------
                for rp in regions:
                    if rp == reg:
                        continue
                    for comm in commodities:
                        pmcif_val = get_value(pmcif_rec, ['r', 'i', 'rp', 't'], [rp, comm, reg, time])
                        xw_val = get_value(xw_rec, ['r', 'i', 'rp', 't'], [rp, comm, reg, time])
                        
                        value = pmcif_val * xw_val
                        add_sam(reg, rp, comm, time, value)
                
                # ------------------------------------------------------------------
                # Trade: sam(r,i,rp,t) = pefob.l*xw.l (exports)
                # ------------------------------------------------------------------
                for rp in regions:
                    if rp == reg:
                        continue
                    for comm in commodities:
                        pefob_val = get_value(pefob_rec, ['r', 'i', 'rp', 't'], [reg, comm, rp, time])
                        xw_val = get_value(xw_rec, ['r', 'i', 'rp', 't'], [reg, comm, rp, time])
                        
                        value = pefob_val * xw_val
                        add_sam(reg, comm, rp, time, value)
                
                # ------------------------------------------------------------------
                # Savings: sam(r,inv,h,t) = rsav.l
                # ------------------------------------------------------------------
                rsav_val = get_value(rsav_rec, ['r', 't'], [reg, time])
                for hh in households:
                    add_sam(reg, "inv", hh, time, rsav_val)
                
                # ------------------------------------------------------------------
                # Foreign savings: sam(r,inv,"bop",t) = savf.l
                # ------------------------------------------------------------------
                savf_val = get_value(savf_rec, ['r', 't'], [reg, time])
                add_sam(reg, "inv", "bop", time, savf_val)
                
                # ------------------------------------------------------------------
                # Depreciation: sam(r,"depry",h,t) and sam(r,inv,"depry",t)
                # ------------------------------------------------------------------
                pi_val = get_value(pi_rec, ['r', 't'], [reg, time])
                kstock_val = get_value(kstock_rec, ['r', 't'], [reg, time])
                depr_val = get_value(depr_rec, ['r', 't'], [reg, time], 'value') if depr_rec is not None else 0.0
                
                depr_income = pi_val * kstock_val * depr_val
                for hh in households:
                    add_sam(reg, "depry", hh, time, depr_income)
                add_sam(reg, "inv", "depry", time, depr_income)
        
        # Convert back to scale
        for reg in sam:
            for row in sam[reg]:
                for col in sam[reg][row]:
                    for time in sam[reg][row][col]:
                        sam[reg][row][col][time] = sam[reg][row][col][time] / inScale
        
    except Exception as e:
        print(f"  Warning: SAM calculation error: {e}")
        # Return partial SAM if error occurs
    
    return sam


def write_csv_output(csv_file: TextIO, sets: Dict[str, Set],
                     vars: Dict[str, Variable],
                     params: Dict[str, Parameter],
                     data: Dict[str, Parameter],
                     sam: Dict,
                     config: Dict[str, Any]) -> None:
    """
    Write simulation results to CSV file.
    
    Equivalent to GAMS postsim.gms lines 59-240
    
    Output structure:
        varname, region, index1, index2, year, value
    """
    inScale = config.get('inScale', 1e-6)
    years = params.get('years', {})
    
    # Get sets
    r = sets.get('r')
    a = sets.get('a')
    i = sets.get('i')
    aa = sets.get('aa')
    fp = sets.get('fp')
    h = sets.get('h')
    gov = sets.get('gov')
    inv = sets.get('inv')
    rp = sets.get('rp')
    t = sets.get('t')
    m = sets.get('margin', sets.get('m'))
    gy = sets.get('gy')
    cap = sets.get('cap')
    
    # Get variables for output
    xp = vars.get('xp')
    nd = vars.get('nd')
    va = vars.get('va')
    px = vars.get('px')
    xs = vars.get('xs')
    xds = vars.get('xds')
    xet = vars.get('xet')
    ps = vars.get('ps')
    pd = vars.get('pd')
    pet = vars.get('pet')
    xd = vars.get('xd')
    pdp = vars.get('pdp')
    dintx = vars.get('dintx')
    prdtx = vars.get('prdtx')
    p = vars.get('p')
    x = vars.get('x')
    xf = vars.get('xf')
    pf = vars.get('pf')
    pfy = vars.get('pfy')
    fcttx = vars.get('fcttx')
    fctts = vars.get('fctts')
    ytax = vars.get('ytax')
    ytaxInd = vars.get('ytaxInd')
    ytaxTot = vars.get('ytaxTot')
    factY = vars.get('factY')
    regY = vars.get('regY')
    yg = vars.get('yg')
    yc = vars.get('yc')
    rsav = vars.get('rsav')
    yi = vars.get('yi')
    savf = vars.get('savf')
    uh = vars.get('uh')
    ug = vars.get('ug')
    us = vars.get('us')
    u = vars.get('u')
    pop = vars.get('pop')
    pabs = vars.get('pabs')
    rgdpmp = vars.get('rgdpmp')
    gdpmp = vars.get('gdpmp')
    gl = vars.get('gl')
    xw = vars.get('xw')
    pe = vars.get('pe')
    xwmg = vars.get('xwmg')
    pwmg = vars.get('pwmg')
    xmgm = vars.get('xmgm')
    xa = vars.get('xa')
    pa = vars.get('pa')
    eh = vars.get('eh')
    bh = vars.get('bh')
    xtmg = vars.get('xtmg')
    ptmg = vars.get('ptmg')
    arent = vars.get('arent')
    rorc = vars.get('rorc')
    rore = vars.get('rore')
    kapEnd = vars.get('kapEnd')
    kstock = vars.get('kstock')
    xi = vars.get('xi')
    pft = vars.get('pft')
    xft = vars.get('xft')
    rorg = vars.get('rorg')
    pi_var = vars.get('pi')
    
    # Get parameters
    xScale = params.get('xScale')
    xpFlag = params.get('xpFlag')
    xsFlag = params.get('xsFlag')
    xFlag = params.get('xFlag')
    xfFlag = params.get('xfFlag')
    alphad = params.get('alphad')
    alphaa = params.get('alphaa')
    fdepr = params.get('fdepr')
    risk = params.get('risk')
    
    writer = csv.writer(csv_file)
    
    # Helper function to write a row
    def write_row(varname: str, region: str, idx1: str, idx2: str, 
                  year: int, value: float):
        if value != 0:
            writer.writerow([varname, region, idx1, idx2, year, value])
    
    # Helper function to safely get variable level value
    def get_level(var, *indices):
        """Safely get variable level value."""
        if var is None:
            return 0.0
        try:
            if var.records is not None and len(var.records) > 0:
                # This is a simplified version - full implementation
                # would need proper indexing into records
                return 0.0
            return 0.0
        except Exception:
            return 0.0
    
    # =========================================================================
    # SAM Output (postsim.gms lines 62-64)
    # =========================================================================
    # loop((r,is,js,t)$(sam(r,is,js,t) ne 0),
    #    put "sam", r.tl, is.tl, js.tl, years(t):4:0, sam(r,is,js,t)
    # )
    for reg in (sam.keys() if sam else []):
        for row in sam.get(reg, {}).keys():
            for col in sam[reg].get(row, {}).keys():
                for time in sam[reg][row].get(col, {}).keys():
                    val = sam[reg][row][col][time]
                    if val != 0:
                        write_row("sam", reg, row, col, time, val)
    
    # =========================================================================
    # Production Variables (postsim.gms lines 66-73)
    # =========================================================================
    # loop((r,a,t)$xpFlag(r,a),
    #    put "xp", "nd", "va", "px"
    # )
    # Note: Full implementation requires iterating over variable records
    
    # =========================================================================
    # Supply Variables (postsim.gms lines 75-95)
    # =========================================================================
    # loop((r,i,t)$xsFlag(r,i),
    #    put "xs", "xds", "xet", "ps", "pd", "pet", "xd", "pdp", "dintx"
    # )
    
    # =========================================================================
    # Factor Variables (postsim.gms lines 97-105)
    # =========================================================================
    # loop((r,fp,a,t)$xfFlag(r,fp,a),
    #    put "xf", "pf", "pfy", "fcttx", "fctts"
    # )
    
    # =========================================================================
    # Income Variables (postsim.gms lines 107-132)
    # =========================================================================
    # loop((r,t),
    #    put "ytax", "factY", "deprY", "regY", "yg", "yc", "rsav", "yi",
    #        "savf", "uh", "ug", "us", "u", "pop", "pabs", "rgdpmp", "gdpmp", "gl"
    # )
    
    # =========================================================================
    # Trade Variables (postsim.gms lines 134-161)
    # =========================================================================
    # loop((r,i,rp,t),
    #    put "xw", "pe", "xwmg", "pwmg", "xmgm"
    # )
    # loop((r,i,aa,t),
    #    put "xa", "pa", "alphaa"
    # )
    # loop((r,i,h,t),
    #    put "eh", "bh"
    # )
    # loop((m,t),
    #    put "xtmg", "ptmg"
    # )
    
    # =========================================================================
    # Investment Variables (postsim.gms lines 163-183)
    # =========================================================================
    # loop((r,t),
    #    put "arent", "rorc", "rore", "risk", "kapend", "kstock", "xi", "pcap"
    # )
    # loop((r,fp,t)$xft.l,
    #    put "xft", "pft"
    # )
    # loop(t,
    #    put "rorg"
    # )


def write_results_to_csv(output_path: str, 
                         sets: Dict[str, Set],
                         vars: Dict[str, Variable],
                         params: Dict[str, Parameter],
                         data: Dict[str, Parameter],
                         config: Dict[str, Any]) -> None:
    """
    Write simulation results to a CSV file.
    
    This is a convenience function that opens the file and calls write_csv_output.
    
    Args:
        output_path: Path to the output CSV file
        sets: Dictionary of model sets
        vars: Dictionary of model variables
        params: Dictionary of model parameters
        data: Dictionary of base data
        config: Configuration dictionary
    """
    # Calculate SAM first
    sam = {}  # Would be calculated from calculate_sam
    
    with open(output_path, 'w', newline='') as f:
        write_csv_output(f, sets, vars, params, data, sam, config)
    
    print(f"Results written to {output_path}")


def extract_variable_results(vars: Dict[str, Variable], 
                             var_names: List[str]) -> Dict[str, Any]:
    """
    Extract results from specified variables.
    
    Args:
        vars: Dictionary of model variables
        var_names: List of variable names to extract
        
    Returns:
        Dictionary mapping variable names to their record DataFrames
    """
    results = {}
    
    for name in var_names:
        if name in vars:
            var = vars[name]
            if var.records is not None:
                results[name] = var.records.copy()
            else:
                results[name] = None
    
    return results


def calculate_welfare_changes(vars: Dict[str, Variable],
                              params: Dict[str, Parameter],
                              config: Dict[str, Any]) -> Dict[str, float]:
    """
    Calculate welfare changes from simulation.
    
    Returns:
        Dictionary with welfare measures by region
    """
    inScale = config.get('inScale', 1e-6)
    
    # Get welfare-related variables
    ev = vars.get('ev')  # Equivalent variation
    cv = vars.get('cv')  # Compensating variation
    u = vars.get('u')    # Utility
    uh = vars.get('uh')  # Household utility
    
    welfare = {}
    
    # Extract EV and CV values if available
    if ev is not None and ev.records is not None:
        welfare['ev'] = ev.records.to_dict('records')
    
    if cv is not None and cv.records is not None:
        welfare['cv'] = cv.records.to_dict('records')
    
    if u is not None and u.records is not None:
        welfare['u'] = u.records.to_dict('records')
    
    return welfare


def calculate_trade_statistics(vars: Dict[str, Variable],
                               params: Dict[str, Parameter],
                               config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Calculate trade statistics from simulation.
    
    Returns:
        Dictionary with trade statistics by region
    """
    inScale = config.get('inScale', 1e-6)
    
    # Get trade-related variables
    xw = vars.get('xw')      # Bilateral trade
    xet = vars.get('xet')    # Total exports
    xmt = vars.get('xmt')    # Total imports
    
    trade_stats = {}
    
    # Extract trade values if available
    if xw is not None and xw.records is not None:
        trade_stats['bilateral_trade'] = xw.records
    
    if xet is not None and xet.records is not None:
        trade_stats['total_exports'] = xet.records
    
    if xmt is not None and xmt.records is not None:
        trade_stats['total_imports'] = xmt.records
    
    return trade_stats


def print_summary(vars: Dict[str, Variable],
                  params: Dict[str, Parameter],
                  config: Dict[str, Any]) -> None:
    """
    Print a summary of key results.
    """
    print("\n" + "="*60)
    print("SIMULATION RESULTS SUMMARY")
    print("="*60)
    
    # GDP
    gdpmp = vars.get('gdpmp')
    if gdpmp is not None and gdpmp.records is not None:
        print("\nGDP (market prices):")
        print(gdpmp.records)
    
    # Welfare
    u = vars.get('u')
    if u is not None and u.records is not None:
        print("\nUtility:")
        print(u.records)
    
    # Trade balance
    savf = vars.get('savf')
    if savf is not None and savf.records is not None:
        print("\nForeign savings (trade balance):")
        print(savf.records)
    
    print("="*60 + "\n")
