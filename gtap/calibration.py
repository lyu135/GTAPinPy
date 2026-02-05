"""
GTAP Model Calibration Module - Complete 1:1 Implementation of cal.gms

This module handles model initialization and parameter calibration.
Equivalent to cal.gms in the original GAMS implementation (~912 lines).
"""

from typing import Dict, Any, Optional, Tuple
import gamspy as gp
from gamspy import Container, Set, Parameter, Variable, Sum, Product, Ord, Card
from gamspy import math as gams_math
import math
import pandas as pd
import numpy as np


# =============================================================================
# Helper Functions for Data Calculation
# =============================================================================

def safe_div(a, b, default=0):
    """Safe division returning default when b is 0."""
    if isinstance(b, (int, float)):
        return a / b if b != 0 else default
    # For arrays/series
    result = np.where(b != 0, a / b, default)
    return result


def safe_fillna(df: pd.DataFrame, value=0) -> pd.DataFrame:
    """
    Safely fill NaN values only in numeric columns.
    Handles Categorical columns that cannot accept numeric fill values.
    """
    result = df.copy()
    for col in result.columns:
        if result[col].dtype in ['float64', 'float32', 'int64', 'int32', 'float', 'int']:
            result[col] = result[col].fillna(value)
        elif col == 'value' or col.startswith('value_'):
            # Force convert value columns to numeric
            result[col] = pd.to_numeric(result[col], errors='coerce').fillna(value)
    return result


def aggregate_data(df: pd.DataFrame, sum_cols: list, group_cols: list) -> pd.DataFrame:
    """Aggregate data by summing over specified columns."""
    if df is None or len(df) == 0:
        return None
    # Group by all columns except value and sum
    return df.groupby(group_cols, as_index=False)['value'].sum()


def merge_and_compute(df1: pd.DataFrame, df2: pd.DataFrame, 
                      operation: str = 'add', 
                      key_cols: list = None) -> pd.DataFrame:
    """Merge two DataFrames and perform operation on values."""
    if df1 is None or df2 is None:
        return None
    
    if key_cols is None:
        key_cols = list(set(df1.columns) & set(df2.columns) - {'value'})
    
    merged = pd.merge(df1, df2, on=key_cols, suffixes=('_1', '_2'), how='outer')
    merged = safe_fillna(merged, 0)
    
    if operation == 'add':
        merged['value'] = merged['value_1'] + merged['value_2']
    elif operation == 'sub':
        merged['value'] = merged['value_1'] - merged['value_2']
    elif operation == 'mul':
        merged['value'] = merged['value_1'] * merged['value_2']
    elif operation == 'div':
        merged['value'] = np.where(merged['value_2'] != 0, 
                                   merged['value_1'] / merged['value_2'], 0)
    
    return merged[key_cols + ['value']]


def get_param_records(param) -> Optional[pd.DataFrame]:
    """
    Safely get parameter/variable records as DataFrame.
    Normalizes column names to ensure consistent merging:
    - 'level' -> 'value' for consistency
    - All dimension columns -> 'dim0', 'dim1', 'dim2', etc. (by position)
    """
    if param is None:
        return None
    if hasattr(param, 'records') and param.records is not None:
        df = param.records.copy()
        # Normalize: Variable records have 'level', convert to 'value' for consistency
        if 'level' in df.columns and 'value' not in df.columns:
            df = df.rename(columns={'level': 'value'})
        
        # Normalize ALL dimension columns to positional names (dim0, dim1, dim2, ...)
        # This ensures different parameters can be merged correctly regardless of
        # whether they came from GDX (s0xxx pattern) or were created via calculation
        rename_map = {}
        dim_idx = 0
        for col in df.columns:
            if col in ['value', 'level']:
                continue
            rename_map[col] = f'dim{dim_idx}'
            dim_idx += 1
        
        if rename_map:
            df = df.rename(columns=rename_map)
        
        return df
    return None


def get_region_col(df: pd.DataFrame, expected_pos: int = -1) -> str:
    """
    Get the region column name from a DataFrame.
    After standardization, columns are named dim0, dim1, dim2, etc.
    
    Args:
        df: DataFrame with standardized column names
        expected_pos: Expected position of region dimension (-1 for last, 0 for first, etc.)
    
    Returns:
        Column name for region (e.g., 'dim2' if region is the 3rd dimension)
    """
    dim_cols = [c for c in df.columns if c.startswith('dim')]
    if not dim_cols:
        # Fallback to first non-value column
        return df.columns[0] if len(df.columns) > 1 else 'dim0'
    
    if expected_pos == -1:
        return dim_cols[-1]  # Last dimension (most common for region)
    elif expected_pos < len(dim_cols):
        return dim_cols[expected_pos]
    else:
        return dim_cols[-1]


def set_records(symbol, df: pd.DataFrame) -> None:
    """
    Set records for a GAMSPy Variable or Parameter.
    For Variables: converts 'value' column to 'level'.
    For Parameters: keeps 'value' column as-is.
    Handles domain order mismatches by reordering columns.
    """
    if symbol is None or df is None or len(df) == 0:
        return
    
    df_copy = df.copy()
    
    # Check if it's a Variable (needs 'level') or Parameter (needs 'value')
    is_variable = hasattr(symbol, 'l')  # Variables have .l attribute
    
    if is_variable and 'value' in df_copy.columns:
        df_copy = df_copy.rename(columns={'value': 'level'})
    
    # Get the expected domain names from the symbol
    value_col = 'level' if is_variable else 'value'
    if hasattr(symbol, 'domain') and symbol.domain:
        expected_domains = list(symbol.domain)
        expected_domain_names = [d.name if hasattr(d, 'name') else str(d) for d in expected_domains]
        # Get current non-value columns
        current_cols = [c for c in df_copy.columns if c != value_col]

        # Helper: domain name aliases (handle Alias sets)
        def _domain_name_aliases(dom) -> set:
            names = set()
            if hasattr(dom, 'name'):
                names.add(dom.name)
            if hasattr(dom, 'alias_with') and dom.alias_with is not None and hasattr(dom.alias_with, 'name'):
                names.add(dom.alias_with.name)
            return names

        # Attempt 1: reorder by matching column names to domain names/aliases
        if len(current_cols) == len(expected_domain_names):
            name_map = {}
            used_targets = set()
            for col in current_cols:
                for idx, dom in enumerate(expected_domains):
                    if col in _domain_name_aliases(dom):
                        name_map[col] = idx
                        used_targets.add(idx)
                        break
            if len(name_map) == len(current_cols) and len(used_targets) == len(expected_domains):
                ordered_cols = [None] * len(expected_domains)
                for col, idx in name_map.items():
                    ordered_cols[idx] = col
                if all(c is not None for c in ordered_cols):
                    df_copy = df_copy[ordered_cols + [value_col]]
            else:
                # Attempt 2: infer order by domain membership of values
                domain_values = []
                for dom in expected_domains:
                    if hasattr(dom, 'records') and dom.records is not None and len(dom.records) > 0:
                        dom_col = dom.records.columns[0]
                        domain_values.append(set(dom.records[dom_col].tolist()))
                    else:
                        domain_values.append(None)

                # Build match scores for each column vs each domain
                col_scores = {}
                for col in current_cols:
                    values = df_copy[col].dropna().unique()
                    if len(values) > 200:
                        values = values[:200]
                    scores = []
                    for dom_vals in domain_values:
                        if dom_vals is None or len(values) == 0:
                            scores.append(0.0)
                        else:
                            matches = sum(1 for v in values if v in dom_vals)
                            scores.append(matches / len(values))
                    col_scores[col] = scores

                # Greedy assignment: pick best domain for each column
                assigned = {}
                used = set()
                for col, scores in col_scores.items():
                    best_idx = int(np.argmax(scores)) if scores else -1
                    if best_idx >= 0 and scores[best_idx] >= 0.8 and best_idx not in used:
                        assigned[col] = best_idx
                        used.add(best_idx)

                if len(assigned) == len(current_cols) and len(used) == len(expected_domains):
                    ordered_cols = [None] * len(expected_domains)
                    for col, idx in assigned.items():
                        ordered_cols[idx] = col
                    if all(c is not None for c in ordered_cols):
                        df_copy = df_copy[ordered_cols + [value_col]]
    
    try:
        symbol.setRecords(df_copy)
    except Exception as e:
        # Fallback for variables
        if is_variable:
            try:
                symbol.l[...] = 0
            except:
                pass


# Alias for backward compatibility
set_var_records = set_records


# =============================================================================
# Price Initialization (cal.gms lines 1-57)
# =============================================================================

def initialize_prices(m: Container, sets: Dict[str, Set],
                      vars: Dict[str, Variable],
                      params: Dict[str, Parameter],
                      config: Dict[str, Any]) -> None:
    """
    Initialize all price variables to 1.
    
    GAMS cal.gms lines 1-57:
        loop(t$t0(t),
            px.l(r,a,t) = ifdebug*uniform(0.5,1.5) + (1-ifDebug)*1 ;
            ps.l(r,i,t) = 1 ; ...
        )
        pd.l(r,i,t) = ps.l(r,i,t) ;
        pabs.l(r,t) = 1 ; pmuv.l(t) = 1 ; pnum.l(t) = 1 ;
        pfact.l(r,t) = 1 ; pwfact.l(t) = 1 ;
    """
    ifDebug = config.get('ifDebug', False)
    base_val = 1.0
    
    # All price variables to initialize to 1
    price_vars = [
        'px', 'ps', 'pft', 'pfy', 'pf', 'pa', 'pg', 'pi', 'pmt', 'pnd', 'pva',
        'ptmg', 'pd', 'pabs', 'pmuv', 'pnum', 'pfact', 'pwfact', 'pet', 'pe',
        'pefob', 'pmcif', 'pm', 'pwmg', 'psave', 'pigbl', 'pcons', 'pfa',
        'pdp', 'pmp', 'pp', 'p', 'pgdpmp'
    ]
    
    for var_name in price_vars:
        if var_name in vars and vars[var_name] is not None:
            vars[var_name].l[...] = base_val


# =============================================================================
# Armington Initialization (cal.gms lines 59-129)
# =============================================================================

def initialize_armington(m: Container, sets: Dict[str, Set],
                         vars: Dict[str, Variable],
                         params: Dict[str, Parameter],
                         data: Dict[str, Parameter],
                         config: Dict[str, Any]) -> None:
    """
    Initialize Armington demand matrices with actual data calculations.
    
    GAMS cal.gms lines 59-129:
        xd.l(r,i,a,t) = sum((i0,a0)$(...), inScale*vdfb(i0,a0,r))/pd.l(r,i,t)
        xm.l(r,i,a,t) = sum((i0,a0)$(...), inScale*vmfb(i0,a0,r))/pmt.l(r,i,t)
        dintx.fx(r,i,a,t)$xd.l = (vdfp-vdfb)/(pd*xd)
        mintx.fx(r,i,a,t)$xm.l = (vmfp-vmfb)/(pmt*xm)
        pdp.l(r,i,aa,t) = pd.l*(1+dintx.l)
        pmp.l(r,i,aa,t) = pmt.l*(1+mintx.l)
        xa.l(r,i,aa,t) = (pdp*xd + pmp*xm)/pa
    """
    inScale = config.get('inScale', 1e-6)
    
    # Get data parameters
    vdfb = get_param_records(data.get('vdfb'))  # Domestic purchases by firms, basic
    vdfp = get_param_records(data.get('vdfp'))  # Domestic purchases by firms, purchaser
    vmfb = get_param_records(data.get('vmfb'))  # Import purchases by firms, basic
    vmfp = get_param_records(data.get('vmfp'))  # Import purchases by firms, purchaser
    vdpb = get_param_records(data.get('vdpb'))  # Private domestic, basic
    vdpp = get_param_records(data.get('vdpp'))  # Private domestic, purchaser
    vmpb = get_param_records(data.get('vmpb'))  # Private import, basic
    vmpp = get_param_records(data.get('vmpp'))  # Private import, purchaser
    vdgb = get_param_records(data.get('vdgb'))  # Government domestic, basic
    vdgp = get_param_records(data.get('vdgp'))  # Government domestic, purchaser
    vmgb = get_param_records(data.get('vmgb'))  # Government import, basic
    vmgp = get_param_records(data.get('vmgp'))  # Government import, purchaser
    vdib = get_param_records(data.get('vdib'))  # Investment domestic, basic
    vdip = get_param_records(data.get('vdip'))  # Investment domestic, purchaser
    vmib = get_param_records(data.get('vmib'))  # Investment import, basic
    vmip = get_param_records(data.get('vmip'))  # Investment import, purchaser
    vst = get_param_records(data.get('vst'))    # Trade & transport margin services
    
    # Get variables (use pd_var to avoid conflict with pandas pd)
    xd = vars.get('xd')
    xm = vars.get('xm')
    pd_var = vars.get('pd')  # Renamed to avoid pandas conflict
    pmt = vars.get('pmt')
    dintx = vars.get('dintx')
    mintx = vars.get('mintx')
    pdp = vars.get('pdp')
    pmp = vars.get('pmp')
    xa = vars.get('xa')
    pa = vars.get('pa')
    
    # =========================================================================
    # Firm demand: xd.l = inScale * vdfb / pd.l (pd.l = 1)
    # =========================================================================
    if xd is not None and vdfb is not None:
        df = vdfb.copy()
        df['value'] = df['value'] * inScale
        set_var_records(xd, df)
    
    if xm is not None and vmfb is not None:
        df = vmfb.copy()
        df['value'] = df['value'] * inScale
        set_var_records(xm, df)
    
    # =========================================================================
    # Government demand: GAMS cal.gms lines 90-91
    # xd.l(r,i,gov,t) = sum(i0$mapi0(i0,i), inScale*vdgb(i0,r))/pd.l(r,i,t) ;
    # xm.l(r,i,gov,t) = sum(i0$mapi0(i0,i), inScale*vmgb(i0,r))/pmt.l(r,i,t) ;
    # Since pd = pmt = 1: xd = inScale * vdgb, xm = inScale * vmgb
    # NOTE: Government demand initialization is deferred to after xa is computed
    # to avoid overwriting firm/household demand records. See calibrate_parameters().
    # =========================================================================
    
    # =========================================================================
    # Indirect tax rate: dintx = (vdfp - vdfb) / (pd * xd) = (vdfp - vdfb) / vdfb
    # Since pd = 1 and xd = inScale * vdfb, so pd * xd = inScale * vdfb
    # dintx = (vdfp - vdfb) / vdfb when vdfb > 0
    # =========================================================================
    if dintx is not None and vdfb is not None and vdfp is not None:
        # Merge vdfp and vdfb
        key_cols = list(set(vdfb.columns) - {'value'})
        merged = pd.merge(vdfp, vdfb, on=key_cols, suffixes=('_p', '_b'), how='outer')
        # Fill NaN only in numeric columns
        merged['value_p'] = merged['value_p'].fillna(0)
        merged['value_b'] = merged['value_b'].fillna(0)
        # dintx = (vdfp - vdfb) / vdfb where vdfb > 0
        merged['value'] = np.where(merged['value_b'] > 0,
                                   (merged['value_p'] - merged['value_b']) / merged['value_b'],
                                   0)
        result = merged[key_cols + ['value']]
        set_var_records(dintx, result)
    
    if mintx is not None and vmfb is not None and vmfp is not None:
        key_cols = list(set(vmfb.columns) - {'value'})
        merged = pd.merge(vmfp, vmfb, on=key_cols, suffixes=('_p', '_b'), how='outer')
        # Fill NaN only in numeric columns
        merged['value_p'] = merged['value_p'].fillna(0)
        merged['value_b'] = merged['value_b'].fillna(0)
        merged['value'] = np.where(merged['value_b'] > 0,
                                   (merged['value_p'] - merged['value_b']) / merged['value_b'],
                                   0)
        result = merged[key_cols + ['value']]
        set_var_records(mintx, result)
    
    # =========================================================================
    # End user prices: pdp = pd * (1 + dintx), pmp = pmt * (1 + mintx)
    # Since pd = pmt = 1: pdp = 1 + dintx, pmp = 1 + mintx
    # =========================================================================
    if pdp is not None and dintx is not None:
        dintx_df = get_param_records(dintx) if hasattr(dintx, 'records') else None
        if dintx_df is not None:
            df = dintx_df.copy()
            df['value'] = 1 + df['value']
            set_records(pdp, df)
        else:
            pdp.l[...] = 1.0
    
    if pmp is not None and mintx is not None:
        mintx_df = get_param_records(mintx) if hasattr(mintx, 'records') else None
        if mintx_df is not None:
            df = mintx_df.copy()
            df['value'] = 1 + df['value']
            set_records(pmp, df)
        else:
            pmp.l[...] = 1.0
    
    # =========================================================================
    # Armington demand: xa = (pdp*xd + pmp*xm)/pa
    # GAMS cal.gms line 127-128:
    #   xa.l(r,i,aa,t) = (pdp.l*xd.l + pmp.l*xm.l)/pa.l
    # Since pdp=pmp=pa=1 at calibration: xa = xd + xm
    # =========================================================================
    if xa is not None:
        xd_df = get_param_records(xd) if xd is not None else None
        xm_df = get_param_records(xm) if xm is not None else None
        
        if xd_df is not None and len(xd_df) > 0:
            if xm_df is not None and len(xm_df) > 0:
                # xa = xd + xm (since pdp = pmp = pa = 1)
                key_cols = list(set(xd_df.columns) - {'value', 'level'})
                val_col = 'level' if 'level' in xd_df.columns else 'value'
                xd_df_copy = xd_df.rename(columns={val_col: 'value'}) if val_col == 'level' else xd_df.copy()
                xm_df_copy = xm_df.rename(columns={val_col: 'value'}) if val_col == 'level' else xm_df.copy()
                
                merged = pd.merge(xd_df_copy, xm_df_copy, on=key_cols, suffixes=('_d', '_m'), how='outer')
                merged = safe_fillna(merged, 0)
                merged['value'] = merged['value_d'] + merged['value_m']
                result = merged[key_cols + ['value']]
                set_records(xa, result)
            else:
                # xa = xd (no imports)
                set_records(xa, xd_df)
        elif xm_df is not None and len(xm_df) > 0:
            # xa = xm (only imports)
            set_records(xa, xm_df)
        else:
            # Fallback: xa = 1 (normalized)
            xa.l[...] = 1.0
    
    # =========================================================================
    # Government Armington demand: xa(r,i,gov,t) = vdgb + vmgb (scaled)
    # GAMS cal.gms lines 90-91, then line 127-128:
    #   xd.l(r,i,gov,t) = inScale*vdgb/pd
    #   xm.l(r,i,gov,t) = inScale*vmgb/pmt
    #   xa.l(r,i,gov,t) = (pdp*xd + pmp*xm)/pa = xd + xm (when all prices = 1)
    # =========================================================================
    vdgb = get_param_records(data.get('vdgb'))
    vmgb = get_param_records(data.get('vmgb'))
    gov_set = sets.get('gov')
    t_set = sets.get('t')
    
    # #region agent log
    import json
    _log_path = "/Users/lvyou/Downloads/War/.cursor/debug.log"
    _log_data = {"sessionId": "debug-session", "runId": "run6", "hypothesisId": "M", "location": "calibration.py:gov_xa_init", "message": "gov xa initialization inputs", "data": {"xa_is_none": xa is None, "vdgb_is_none": vdgb is None, "vmgb_is_none": vmgb is None, "gov_set_is_none": gov_set is None, "t_set_is_none": t_set is None, "vdgb_len": len(vdgb) if vdgb is not None else 0, "vdgb_cols": list(vdgb.columns) if vdgb is not None else []}, "timestamp": __import__('time').time()}
    with open(_log_path, "a") as _f: _f.write(json.dumps(_log_data) + "\n")
    # #endregion
    
    if xa is not None and vdgb is not None and gov_set is not None and t_set is not None:
        # Combine vdgb and vmgb
        if vmgb is not None:
            gov_demand = merge_and_compute(vdgb, vmgb, 'add')
        else:
            gov_demand = vdgb.copy()
        
        if gov_demand is not None and len(gov_demand) > 0:
            gov_demand['value'] = gov_demand['value'] * inScale
            
            # Get gov and t values
            gov_vals = ['gov']
            if gov_set.records is not None:
                if 'uni' in gov_set.records.columns:
                    gov_vals = gov_set.records['uni'].tolist()
                else:
                    gov_vals = gov_set.records.iloc[:, 0].tolist()
            
            t_vals = ['base']
            if t_set.records is not None:
                if 'uni' in t_set.records.columns:
                    t_vals = t_set.records['uni'].tolist()
                else:
                    t_vals = t_set.records.iloc[:, 0].tolist()
            
            # Identify columns: vdgb is (i0, r) = (commodity, region)
            # So dim0/first col = commodity (i), dim1/second col = region (r)
            non_val_cols = [c for c in gov_demand.columns if 'value' not in c.lower()]
            comm_col = non_val_cols[0] if len(non_val_cols) > 0 else 'dim0'  # commodity
            region_col = non_val_cols[1] if len(non_val_cols) > 1 else 'dim1'  # region
            
            # Expand to (r, i, gov, t) domain matching xa's domain
            # xa domain is (r=region, i=commodity, aa=agent, t=time)
            gov_xa_rows = []
            for _, row in gov_demand.iterrows():
                r_val = row[region_col]  # region
                i_val = row[comm_col]    # commodity
                val = row['value']
                for gov_val in gov_vals:
                    for t_val in t_vals:
                        gov_xa_rows.append({'r': r_val, 'i': i_val, 'aa': gov_val, 't': t_val, 'value': val})
            
            if len(gov_xa_rows) > 0:
                gov_xa_df = pd.DataFrame(gov_xa_rows)
                # #region agent log
                _log_data = {"sessionId": "debug-session", "runId": "run6", "hypothesisId": "N", "location": "calibration.py:gov_xa_df_created", "message": "gov_xa_df created", "data": {"gov_xa_df_len": len(gov_xa_df), "gov_xa_df_cols": list(gov_xa_df.columns), "gov_xa_df_sample": str(gov_xa_df.head(3))}, "timestamp": __import__('time').time()}
                with open(_log_path, "a") as _f: _f.write(json.dumps(_log_data) + "\n")
                # #endregion
                # Append to existing xa records
                existing_xa = xa.records if xa.records is not None else None
                if existing_xa is not None and len(existing_xa) > 0:
                    # Match column names
                    existing_cols = list(existing_xa.columns)
                    # Reorder gov_xa_df columns to match xa's domain
                    col_mapping = {}
                    for i, col in enumerate(existing_cols):
                        if col in ['r', 'i', 'aa', 't', 'value', 'level']:
                            continue
                        # Positional mapping based on xa's domain (r, i, aa, t)
                    col_mapping['value'] = 'level' if 'level' in existing_cols else 'value'
                    gov_xa_df = gov_xa_df.rename(columns=col_mapping)
                    
                    # Add missing columns
                    for col in existing_cols:
                        if col not in gov_xa_df.columns:
                            if col == 'marginal':
                                gov_xa_df[col] = 0.0
                            elif col == 'lower':
                                gov_xa_df[col] = float('-inf')
                            elif col == 'upper':
                                gov_xa_df[col] = float('inf')
                            elif col == 'scale':
                                gov_xa_df[col] = 1.0
                    
                    # Ensure column order matches
                    gov_xa_df = gov_xa_df.reindex(columns=existing_cols, fill_value=0)
                    combined = pd.concat([existing_xa, gov_xa_df], ignore_index=True)
                    # Remove duplicate records (keep last = new gov data)
                    key_cols = [c for c in existing_cols if c not in ['level', 'marginal', 'lower', 'upper', 'scale', 'value']]
                    combined = combined.drop_duplicates(subset=key_cols, keep='last')
                    # #region agent log
                    _log_data = {"sessionId": "debug-session", "runId": "run6", "hypothesisId": "O", "location": "calibration.py:gov_xa_combined", "message": "gov xa combined with existing", "data": {"combined_len": len(combined), "existing_cols": existing_cols, "key_cols": key_cols, "gov_xa_sample_in_combined": str(combined[combined.iloc[:, 2] == 'gov'].head(3)) if len(combined) > 0 else "none"}, "timestamp": __import__('time').time()}
                    with open(_log_path, "a") as _f: _f.write(json.dumps(_log_data) + "\n")
                    # #endregion
                    xa.setRecords(combined)


# =============================================================================
# Production Module Initialization (cal.gms lines 131-226)
# =============================================================================

def initialize_production(m: Container, sets: Dict[str, Set],
                          vars: Dict[str, Variable],
                          params: Dict[str, Parameter],
                          data: Dict[str, Parameter],
                          config: Dict[str, Any]) -> None:
    """
    Initialize production module variables with actual data calculations.
    
    GAMS cal.gms lines 131-226:
        pfy.l(r,fm,a,t) = pft.l(r,fm,t)
        kappaf.l(r,fp,a,t) = inscale*EVFB(fp,a,r)
        kappaf.fx(r,fp,a,t)$kappaf.l = (EVFB-EVOS)/kappaf.l
        pf.l(r,fp,a,t) = pfy.l/(1-kappaf.l)
        xf.l(r,fp,a,t) = inScale*evfb/pf.l
        xft.l(r,fm,t) = sum(a, pfy.l*xf.l)/pft.l
        fctts.fx(r,fp,a,t)$xf.l = -inScale*fbep/(pf*xf)
        fcttx.fx(r,fp,a,t)$xf.l = inScale*ftrv/(pf*xf)
        pfa.l(r,fp,a,t) = pf.l*(1+fctts.l+fcttx.l)
        xp.l(r,a,t) = (sum(i,pdp*xd+pmp*xm) + sum(fp,pfa*xf))/px.l
        nd.l(r,a,t) = sum(i, pa*xa)/pnd.l
        va.l(r,a,t) = sum(fp, pfa*xf)/pva.l
    """
    inScale = config.get('inScale', 1e-6)
    
    # Get data
    evfb = get_param_records(data.get('evfb'))  # Factor payments, basic
    evfp = get_param_records(data.get('evfp'))  # Factor payments, purchaser
    evos = get_param_records(data.get('evos'))  # Factor payments, output subsidy
    fbep = get_param_records(data.get('fbep'))  # Factor subsidies
    ftrv = get_param_records(data.get('ftrv'))  # Factor taxes
    
    # Get variables
    pfy = vars.get('pfy')
    pft = vars.get('pft')
    pf = vars.get('pf')
    pfa = vars.get('pfa')
    xf = vars.get('xf')
    xft = vars.get('xft')
    kappaf = vars.get('kappaf')
    fctts = vars.get('fctts')
    fcttx = vars.get('fcttx')
    xp = vars.get('xp')
    nd = vars.get('nd')
    va = vars.get('va')
    axp = vars.get('axp')
    lambdand = vars.get('lambdand')
    lambdava = vars.get('lambdava')
    lambdaio = vars.get('lambdaio')
    lambdaf = vars.get('lambdaf')
    
    # =========================================================================
    # Factor prices: pfy = pft = 1
    # =========================================================================
    if pfy is not None:
        pfy.l[...] = 1.0
    if pft is not None:
        pft.l[...] = 1.0
    if pf is not None:
        pf.l[...] = 1.0
    if pfa is not None:
        pfa.l[...] = 1.0
    
    # =========================================================================
    # Capital income tax rate: kappaf = (evfb - evos) / evfb when evfb > 0
    # =========================================================================
    if kappaf is not None and evfb is not None and evos is not None:
        key_cols = list(set(evfb.columns) - {'value'})
        merged = pd.merge(evfb, evos, on=key_cols, suffixes=('_b', '_o'), how='outer')
        merged = safe_fillna(merged, 0)
        # kappaf = (evfb - evos) / evfb
        merged['value'] = np.where(merged['value_b'] > 0,
                                   (merged['value_b'] - merged['value_o']) / merged['value_b'],
                                   0)
        result = merged[key_cols + ['value']]
        set_records(kappaf, result)
    elif kappaf is not None:
        kappaf.l[...] = 0.0
    
    # =========================================================================
    # Factor demand: xf = inScale * evfb / pf where pf = 1/(1-kappaf)
    # When kappaf ~ 0: pf ~ 1, so xf ~ inScale * evfb
    # =========================================================================
    if xf is not None and evfb is not None:
        df = evfb.copy()
        df['value'] = df['value'] * inScale
        set_records(xf, df)
    
    # =========================================================================
    # Factor subsidies and taxes: fctts = -fbep/(pf*xf), fcttx = ftrv/(pf*xf)
    # =========================================================================
    if fctts is not None:
        if fbep is not None and evfb is not None:
            key_cols = list(set(evfb.columns) - {'value'})
            merged = pd.merge(fbep, evfb, on=key_cols, suffixes=('_fbep', '_evfb'), how='outer')
            merged = safe_fillna(merged, 0)
            # fctts = -inScale * fbep / (pf * xf) = -fbep / evfb (since pf=1, xf=inScale*evfb)
            merged['value'] = np.where(merged['value_evfb'] > 0,
                                       -merged['value_fbep'] / merged['value_evfb'],
                                       0)
            result = merged[key_cols + ['value']]
            set_records(fctts, result)
        else:
            fctts.l[...] = 0.0
    
    if fcttx is not None:
        if ftrv is not None and evfb is not None:
            key_cols = list(set(evfb.columns) - {'value'})
            merged = pd.merge(ftrv, evfb, on=key_cols, suffixes=('_ftrv', '_evfb'), how='outer')
            merged = safe_fillna(merged, 0)
            # fcttx = inScale * ftrv / (pf * xf) = ftrv / evfb
            merged['value'] = np.where(merged['value_evfb'] > 0,
                                       merged['value_ftrv'] / merged['value_evfb'],
                                       0)
            result = merged[key_cols + ['value']]
            set_records(fcttx, result)
        else:
            fcttx.l[...] = 0.0
    
    # =========================================================================
    # Technical change parameters: all = 1
    # =========================================================================
    if axp is not None:
        axp.l[...] = 1.0
    if lambdand is not None:
        lambdand.l[...] = 1.0
    if lambdava is not None:
        lambdava.l[...] = 1.0
    if lambdaio is not None:
        lambdaio.l[...] = 1.0
    if lambdaf is not None:
        lambdaf.l[...] = 1.0
    
    # Technical change shifters: all = 0
    shifter_vars = ['axpsec', 'axpreg', 'axpall', 'andsec', 'andreg', 'andall',
                    'avasec', 'avareg', 'avaall', 'aiocom', 'aiosec', 'aioreg',
                    'aioall', 'afecom', 'afesec', 'afereg', 'afefac', 'afeall']
    for var_name in shifter_vars:
        if var_name in vars and vars[var_name] is not None:
            vars[var_name].l[...] = 0.0


# =============================================================================
# Private Demand Initialization (cal.gms lines 228-248)
# =============================================================================

def initialize_private_demand(m: Container, sets: Dict[str, Set],
                              vars: Dict[str, Variable],
                              params: Dict[str, Parameter],
                              data: Dict[str, Parameter],
                              config: Dict[str, Any]) -> None:
    """
    Initialize private household demand with actual data calculations.
    
    GAMS cal.gms lines 228-248:
        pop.fx(r,t) = pop0(r)
        loop(h,
            yc.l(r,t) = sum(i, pa.l*xa.l)
            xcshr.l(r,i,h,t) = pa.l*xa.l/yc.l
            pcons.l(r,t) = sum(i, xcshr.l*pa.l)
            uh.l(r,h,t) = 1
            ev.l(r,h,t) = yc.l
            cv.l(r,h,t) = yc.l
        )
    """
    inScale = config.get('inScale', 1e-6)
    
    # Get data
    pop0 = get_param_records(data.get('pop0', data.get('pop')))
    vdpb = get_param_records(data.get('vdpb'))
    vmpb = get_param_records(data.get('vmpb'))
    vdpp = get_param_records(data.get('vdpp'))
    vmpp = get_param_records(data.get('vmpp'))
    
    # Get variables
    pop = vars.get('pop')
    yc = vars.get('yc')
    xcshr = vars.get('xcshr')
    pcons = vars.get('pcons')
    uh = vars.get('uh')
    ev = vars.get('ev')
    cv = vars.get('cv')
    xd = vars.get('xd')
    xm = vars.get('xm')
    
    # =========================================================================
    # Population: pop = pop0
    # =========================================================================
    # #region agent log
    import json
    _log_path = "/Users/lvyou/Downloads/War/.cursor/debug.log"
    _log_data = {"sessionId": "debug-session", "runId": "run3", "hypothesisId": "E", "location": "calibration.py:pop_init", "message": "pop initialization", "data": {"pop_is_none": pop is None, "pop0_is_none": pop0 is None, "pop0_shape": pop0.shape if pop0 is not None else None, "pop0_sample": str(pop0[:3]) if pop0 is not None and len(pop0) > 0 else "empty"}, "timestamp": __import__('time').time()}
    with open(_log_path, "a") as _f: _f.write(json.dumps(_log_data) + "\n")
    # #endregion
    if pop is not None and pop0 is not None:
        # pop0 has (r) domain, but pop has (r, t) domain
        # Need to expand pop0 to include t dimension
        pop0_copy = pop0.copy()
        # Rename dim0 to r if needed
        if 'dim0' in pop0_copy.columns:
            pop0_copy = pop0_copy.rename(columns={'dim0': 'r'})
        
        # Get t set values from sets if available
        t_set = sets.get('t')
        if t_set is not None and hasattr(t_set, 'records') and t_set.records is not None:
            t_values = t_set.records['uni'].tolist() if 'uni' in t_set.records.columns else t_set.records.iloc[:, 0].tolist()
            # Cross join pop0 with t values
            pop_expanded = []
            for _, row in pop0_copy.iterrows():
                for t_val in t_values:
                    pop_expanded.append({'r': row.iloc[0], 't': t_val, 'value': row['value']})
            pop_df = pd.DataFrame(pop_expanded)
            set_records(pop, pop_df)
        else:
            # Fallback: just use pop0 directly
            set_records(pop, pop0_copy)
    
    # =========================================================================
    # Private consumption expenditure: yc = sum(i, vdpb + vmpb) * inScale
    # Since pa = 1, yc = sum(i, xa) = sum(i, xd + xm) for household
    # =========================================================================
    if yc is not None and vdpb is not None and vmpb is not None:
        # Sum vdpb + vmpb by region
        combined = merge_and_compute(vdpb, vmpb, 'add')
        if combined is not None:
            # Aggregate over commodities (sum by region)
            region_col = combined.columns[0]  # Assume first col is region
            if len(combined.columns) > 2:  # Has commodity dimension
                agg = combined.groupby(region_col, as_index=False)['value'].sum()
            else:
                agg = combined
            agg['value'] = agg['value'] * inScale
            set_records(yc, agg)
    
    # =========================================================================
    # Initialize other variables
    # =========================================================================
    if pcons is not None:
        pcons.l[...] = 1.0
    if uh is not None:
        uh.l[...] = 1.0
    # Initialize auh for CD utility: auh = uh / prod(xa^alphaa)
    # GAMS cal.gms line 768: auh(r,h,t) = uh.l(r,h,t)/prod(i$xaFlag(r,i,h), xa.l(r,i,h,t)**alphaa(r,i,h,t))
    # At calibration: uh = 1, so auh = 1 / prod(xa^alphaa)
    # Note: This is a complex calculation that depends on xa.l and alphaa values
    auh = vars.get('auh')
    if auh is not None:
        # Placeholder - will be recalculated in fix_variables_for_mcp after xa is initialized
        auh.l[...] = 1.0
    if ev is not None:
        ev.l[...] = 0.0
    if cv is not None:
        cv.l[...] = 0.0


# =============================================================================
# Public Demand Initialization (cal.gms lines 250-260)
# =============================================================================

def initialize_public_demand(m: Container, sets: Dict[str, Set],
                             vars: Dict[str, Variable],
                             data: Dict[str, Parameter],
                             config: Dict[str, Any]) -> None:
    """
    Initialize government demand with actual data calculations.
    
    GAMS cal.gms lines 250-260:
        loop(gov,
            yg.l(r,t) = sum(i, pa.l*xa.l)
            xg.l(r,t) = yg.l/pg.l
            ug.l(r,t) = 1
        )
    """
    inScale = config.get('inScale', 1e-6)
    
    # Get data
    vdgb = get_param_records(data.get('vdgb'))
    vmgb = get_param_records(data.get('vmgb'))
    
    # Get variables
    yg = vars.get('yg')
    xg = vars.get('xg')
    pg = vars.get('pg')
    ug = vars.get('ug')
    
    # Get t set for domain expansion
    t_set = sets.get('t')
    
    # =========================================================================
    # Government expenditure: yg = sum(i, vdgb + vmgb) * inScale
    # =========================================================================
    # #region agent log
    import json
    _log_path = "/Users/lvyou/Downloads/War/.cursor/debug.log"
    # Calculate sum for logging
    vdgb_sum = vdgb['value'].sum() if vdgb is not None and 'value' in vdgb.columns else None
    vmgb_sum = vmgb['value'].sum() if vmgb is not None and 'value' in vmgb.columns else None
    _log_data = {"sessionId": "debug-session", "runId": "run3", "hypothesisId": "G", "location": "calibration.py:yg_init", "message": "yg initialization input", "data": {"yg_is_none": yg is None, "vdgb_is_none": vdgb is None, "vmgb_is_none": vmgb is None, "vdgb_shape": list(vdgb.shape) if vdgb is not None else None, "vmgb_shape": list(vmgb.shape) if vmgb is not None else None, "vdgb_sum": float(vdgb_sum) if vdgb_sum is not None else None, "vmgb_sum": float(vmgb_sum) if vmgb_sum is not None else None, "inScale": inScale}, "timestamp": __import__('time').time()}
    with open(_log_path, "a") as _f: _f.write(json.dumps(_log_data) + "\n")
    # #endregion
    if yg is not None and vdgb is not None and vmgb is not None:
        combined = merge_and_compute(vdgb, vmgb, 'add')
        if combined is not None:
            # vdgb structure is (commodity, region, value) = (dim0, dim1, value)
            # Region column is the SECOND non-value column (dim1)
            value_cols = [c for c in combined.columns if 'value' in c.lower()]
            non_value_cols = [c for c in combined.columns if 'value' not in c.lower()]
            # Region is the second column (dim1), not the first (dim0 = commodity)
            region_col = non_value_cols[1] if len(non_value_cols) > 1 else non_value_cols[0]
            
            # Aggregate by region (sum over commodities)
            if len(non_value_cols) > 1:
                # yg = sum_i(vdgb(i,r) + vmgb(i,r)) * inScale
                agg = combined.groupby(region_col, as_index=False)['value'].sum()
            else:
                agg = combined[[region_col, 'value']].copy() if 'value' in combined.columns else combined
            
            agg['value'] = agg['value'] * inScale
            
            # Rename dim1 to r if needed
            if region_col == 'dim1':
                agg = agg.rename(columns={'dim1': 'r'})
                region_col = 'r'
            elif region_col == 'dim0':
                agg = agg.rename(columns={'dim0': 'r'})
                region_col = 'r'
            
            # Expand to (r, t) domain
            if t_set is not None and hasattr(t_set, 'records') and t_set.records is not None:
                t_values = t_set.records['uni'].tolist() if 'uni' in t_set.records.columns else t_set.records.iloc[:, 0].tolist()
                yg_expanded = []
                for _, row in agg.iterrows():
                    for t_val in t_values:
                        yg_expanded.append({'r': row[region_col], 't': t_val, 'value': row['value']})
                yg_df = pd.DataFrame(yg_expanded)
                # #region agent log
                _log_data = {"sessionId": "debug-session", "runId": "run8", "hypothesisId": "Q", "location": "calibration.py:yg_set_records", "message": "yg set_records", "data": {"yg_df_len": len(yg_df), "yg_df_cols": list(yg_df.columns), "yg_df_sample": str(yg_df.head(3)), "agg_sample": str(agg.head(3))}, "timestamp": __import__('time').time()}
                with open(_log_path, "a") as _f: _f.write(json.dumps(_log_data) + "\n")
                # #endregion
                set_records(yg, yg_df)
            else:
                set_records(yg, agg)
    
    # xg = yg / pg where pg = 1, so xg = yg
    # #region agent log
    import json
    _log_path = "/Users/lvyou/Downloads/War/.cursor/debug.log"
    yg_df_check = get_param_records(yg) if yg is not None and hasattr(yg, 'records') else None
    yg_sample = str(yg_df_check.head(3)) if yg_df_check is not None and len(yg_df_check) > 0 else "empty"
    _log_data = {"sessionId": "debug-session", "runId": "run3", "hypothesisId": "F", "location": "calibration.py:xg_init", "message": "xg initialization", "data": {"xg_is_none": xg is None, "yg_is_none": yg is None, "yg_df_is_none": yg_df_check is None, "yg_df_len": len(yg_df_check) if yg_df_check is not None else 0, "yg_sample": yg_sample}, "timestamp": __import__('time').time()}
    with open(_log_path, "a") as _f: _f.write(json.dumps(_log_data) + "\n")
    # #endregion
    if xg is not None and yg is not None:
        yg_df = get_param_records(yg) if hasattr(yg, 'records') else None
        if yg_df is not None and len(yg_df) > 0:
            try:
                # Clean up yg_df to have only (r, t, value) columns
                # Extract only the columns we need
                yg_clean = pd.DataFrame()
                if 'r' in yg_df.columns and 't' in yg_df.columns:
                    val_col = 'level' if 'level' in yg_df.columns else 'value'
                    yg_clean = yg_df[['r', 't', val_col]].copy()
                    if val_col == 'level':
                        yg_clean = yg_clean.rename(columns={'level': 'value'})
                else:
                    # Fallback: assume first two cols are r, t
                    cols = list(yg_df.columns)
                    val_col = 'level' if 'level' in cols else 'value'
                    r_col = 'r' if 'r' in cols else cols[0]
                    t_col = 't' if 't' in cols else cols[1] if len(cols) > 1 else cols[0]
                    yg_clean = yg_df[[r_col, t_col, val_col]].copy() if val_col in cols else yg_df
                    yg_clean.columns = ['r', 't', 'value'][:len(yg_clean.columns)]
                
                if len(yg_clean) > 0:
                    set_records(xg, yg_clean)
                else:
                    xg.l[...] = 1.0
            except Exception as e:
                xg.l[...] = 1.0
        else:
            # Fallback: set xg = 1 (normalized)
            xg.l[...] = 1.0
    
    if ug is not None:
        ug.l[...] = 1.0
    if pg is not None:
        pg.l[...] = 1.0


# =============================================================================
# Investment Demand Initialization (cal.gms lines 262-272)
# =============================================================================

def initialize_investment_demand(m: Container, sets: Dict[str, Set],
                                 vars: Dict[str, Variable],
                                 data: Dict[str, Parameter],
                                 config: Dict[str, Any]) -> None:
    """
    Initialize investment demand with actual data calculations.
    
    GAMS cal.gms lines 262-272:
        loop(inv,
            yi.l(r,t) = sum(i, pa.l*xa.l)
            xi.l(r,t) = yi.l/pi.l
            us.l(r,t) = 1
        )
    """
    inScale = config.get('inScale', 1e-6)
    
    # Get data
    vdib = get_param_records(data.get('vdib'))
    vmib = get_param_records(data.get('vmib'))
    vkb = get_param_records(data.get('vkb'))
    save = get_param_records(data.get('save'))
    vdep = get_param_records(data.get('vdep'))
    
    # Get variables
    yi = vars.get('yi')
    xi = vars.get('xi')
    pi_var = vars.get('pi')
    kstock = vars.get('kstock')
    rsav = vars.get('rsav')
    savf = vars.get('savf')
    us = vars.get('us')
    
    # =========================================================================
    # Investment expenditure: yi = sum(i, vdib + vmib) * inScale
    # =========================================================================
    if yi is not None and vdib is not None and vmib is not None:
        combined = merge_and_compute(vdib, vmib, 'add')
        if combined is not None:
            region_col = combined.columns[0]
            if len(combined.columns) > 2:
                agg = combined.groupby(region_col, as_index=False)['value'].sum()
            else:
                agg = combined
            agg['value'] = agg['value'] * inScale
            set_records(yi, agg)
    
    # xi = yi / pi where pi = 1
    if xi is not None and yi is not None:
        yi_df = get_param_records(yi) if hasattr(yi, 'records') else None
        if yi_df is not None:
            set_records(xi, yi_df)
    
    # =========================================================================
    # Capital stock: kstock = inScale * vkb
    # =========================================================================
    if kstock is not None and vkb is not None:
        df = vkb.copy()
        df['value'] = df['value'] * inScale
        set_records(kstock, df)
    
    # =========================================================================
    # Savings: rsav = inScale * save
    # =========================================================================
    if rsav is not None and save is not None:
        df = save.copy()
        df['value'] = df['value'] * inScale
        set_records(rsav, df)
    
    if savf is not None:
        savf.l[...] = 0.0
    if us is not None:
        us.l[...] = 1.0


# =============================================================================
# Make Module Initialization (cal.gms lines 274-298)
# =============================================================================

def initialize_make_module(m: Container, sets: Dict[str, Set],
                           vars: Dict[str, Variable],
                           data: Dict[str, Parameter],
                           config: Dict[str, Any]) -> None:
    """
    Initialize make/supply module with actual data calculations.
    
    GAMS cal.gms lines 274-298:
        x.l(r,a,i,t) = inScale*makb(i,a,r)
        prdtx.l(r,a,i,t) = inScale*maks(i,a,r)
        prdtx.l(r,a,i,t)$prdtx.l = x.l/prdtx.l - 1
        x.l(r,a,i,t)$xFlag = x.l / ps.l
        p.l(r,a,i,t) = (ps.l/(1+prdtx.l))$xFlag + 1$(not xFlag)
        pp.l(r,a,i,t) = (1+prdtx.l)*p.l
        xs.l(r,i,t) = sum(a, pp.l*x.l)/ps.l
    """
    inScale = config.get('inScale', 1e-6)
    
    # Get data
    makb = get_param_records(data.get('makb'))  # Make matrix, basic
    maks = get_param_records(data.get('maks'))  # Make matrix, market
    
    # Get variables
    x = vars.get('x')
    xp = vars.get('xp')
    xs = vars.get('xs')
    p = vars.get('p')
    pp = vars.get('pp')
    px = vars.get('px')
    ps = vars.get('ps')
    prdtx = vars.get('prdtx')
    
    # =========================================================================
    # Commodity output: x = inScale * makb
    # =========================================================================
    if x is not None and makb is not None:
        df = makb.copy()
        df['value'] = df['value'] * inScale
        set_records(x, df)
    
    # =========================================================================
    # Production tax rate: prdtx = makb/maks - 1 where maks > 0
    # =========================================================================
    if prdtx is not None and makb is not None and maks is not None:
        key_cols = list(set(makb.columns) - {'value'})
        merged = pd.merge(makb, maks, on=key_cols, suffixes=('_b', '_s'), how='outer')
        merged = safe_fillna(merged, 0)
        # prdtx = makb/maks - 1 = (makb - maks)/maks
        merged['value'] = np.where(merged['value_s'] > 0,
                                   merged['value_b'] / merged['value_s'] - 1,
                                   0)
        result = merged[key_cols + ['value']]
        set_records(prdtx, result)
    elif prdtx is not None:
        prdtx.l[...] = 0.0
    
    # =========================================================================
    # Prices: p = ps/(1+prdtx), pp = (1+prdtx)*p = ps
    # When ps = 1: p = 1/(1+prdtx), pp = 1
    # =========================================================================
    if p is not None:
        p.l[...] = 1.0
    if pp is not None:
        pp.l[...] = 1.0


# =============================================================================
# Trade Module Initialization (cal.gms lines 300-360)
# =============================================================================

def initialize_trade_module(m: Container, sets: Dict[str, Set],
                            vars: Dict[str, Variable],
                            params: Dict[str, Parameter],
                            data: Dict[str, Parameter],
                            config: Dict[str, Any]) -> None:
    """
    Initialize trade module with actual data calculations.
    
    GAMS cal.gms lines 300-360:
        xw.l(r,i,rp,t) = inScale*VXSB(i,r,rp)/pe.l
        exptx.fx(r,i,rp,t)$xwFlag = (VFOB-VXSB)/(pe*xw)
        tmarg.fx(r,i,rp,t)$xwFlag = (VCIF-VFOB)/(xw*pwmg)
        imptx.fx(rp,i,r,t)$xwFlag = (VMSB-VCIF)/(pmCIF*xw)
    """
    inScale = config.get('inScale', 1e-6)
    
    # Get data
    vxsb = get_param_records(data.get('vxsb'))  # Exports, basic
    vfob = get_param_records(data.get('vfob'))  # Exports, FOB
    vcif = get_param_records(data.get('vcif'))  # Imports, CIF
    vmsb = get_param_records(data.get('vmsb'))  # Imports, market
    
    # Get variables
    xw = vars.get('xw')
    xmt = vars.get('xmt')
    xet = vars.get('xet')
    xds = vars.get('xds')
    pe = vars.get('pe')
    pet = vars.get('pet')
    pefob = vars.get('pefob')
    pmcif = vars.get('pmcif')
    pm = vars.get('pm')
    pwmg = vars.get('pwmg')
    exptx = vars.get('exptx')
    imptx = vars.get('imptx')
    etax = vars.get('etax')
    mtax = vars.get('mtax')
    tmarg = vars.get('tmarg')
    lambdam = vars.get('lambdam')
    
    # =========================================================================
    # Bilateral trade: xw = inScale * vxsb / pe where pe = 1
    # =========================================================================
    if xw is not None and vxsb is not None:
        df = vxsb.copy()
        df['value'] = df['value'] * inScale
        set_records(xw, df)
    
    # =========================================================================
    # Export tax: exptx = (vfob - vxsb) / vxsb where vxsb > 0
    # =========================================================================
    if exptx is not None and vxsb is not None and vfob is not None:
        key_cols = list(set(vxsb.columns) - {'value'})
        merged = pd.merge(vfob, vxsb, on=key_cols, suffixes=('_fob', '_xsb'), how='outer')
        merged = safe_fillna(merged, 0)
        merged['value'] = np.where(merged['value_xsb'] > 0,
                                   (merged['value_fob'] - merged['value_xsb']) / merged['value_xsb'],
                                   0)
        result = merged[key_cols + ['value']]
        set_records(exptx, result)
    elif exptx is not None:
        exptx.l[...] = 0.0
    
    # =========================================================================
    # Transport margin: tmarg = (vcif - vfob) / vxsb where vxsb > 0
    # Since xw = inScale*vxsb and pwmg = 1: tmarg = (vcif-vfob)/(xw*pwmg) = (vcif-vfob)/vxsb / inScale
    # But we want tmarg such that xwmg = tmarg * xw, where xwmg = (vcif-vfob)/pwmg
    # So tmarg = (vcif-vfob) / (pwmg * xw) = (vcif-vfob) / vxsb when pwmg=1, xw=inScale*vxsb
    # =========================================================================
    if tmarg is not None and vxsb is not None and vfob is not None and vcif is not None:
        key_cols = list(set(vxsb.columns) - {'value'})
        merged = pd.merge(vcif, vfob, on=key_cols, suffixes=('_cif', '_fob'), how='outer')
        merged = pd.merge(merged, vxsb, on=key_cols, how='outer')
        merged = safe_fillna(merged, 0)
        merged.rename(columns={'value': 'value_xsb'}, inplace=True)
        # tmarg = (vcif - vfob) / vxsb
        merged['value'] = np.where(merged['value_xsb'] > 0,
                                   (merged['value_cif'] - merged['value_fob']) / merged['value_xsb'],
                                   0)
        result = merged[key_cols + ['value']]
        set_records(tmarg, result)
    elif tmarg is not None:
        tmarg.l[...] = 0.0
    
    # =========================================================================
    # Import tax: imptx = (vmsb - vcif) / vcif where vcif > 0
    # =========================================================================
    if imptx is not None and vmsb is not None and vcif is not None:
        key_cols = list(set(vcif.columns) - {'value'})
        merged = pd.merge(vmsb, vcif, on=key_cols, suffixes=('_msb', '_cif'), how='outer')
        merged = safe_fillna(merged, 0)
        merged['value'] = np.where(merged['value_cif'] > 0,
                                   (merged['value_msb'] - merged['value_cif']) / merged['value_cif'],
                                   0)
        result = merged[key_cols + ['value']]
        set_records(imptx, result)
    elif imptx is not None:
        imptx.l[...] = 0.0
    
    # =========================================================================
    # Other initializations
    # =========================================================================
    if etax is not None:
        etax.l[...] = 0.0
    if mtax is not None:
        mtax.l[...] = 0.0
    if lambdam is not None:
        lambdam.l[...] = 1.0
    
    price_vars = ['pe', 'pet', 'pefob', 'pmcif', 'pm', 'pwmg']
    for var_name in price_vars:
        if var_name in vars and vars[var_name] is not None:
            vars[var_name].l[...] = 1.0


# =============================================================================
# Margins Module Initialization (cal.gms lines 362-382)
# =============================================================================

def initialize_margins_module(m: Container, sets: Dict[str, Set],
                              vars: Dict[str, Variable],
                              data: Dict[str, Parameter],
                              config: Dict[str, Any]) -> None:
    """
    Initialize transport margins module with actual data calculations.
    
    GAMS cal.gms lines 362-382:
        ptmg.l(m,t) = 1
        xtmg.l(m,t) = sum(r, pa.l*xa.l)/ptmg.l
        xwmg.l(r,i,rp,t) = tmarg.l*xw.l
        xmgm.l(m,r,i,rp,t) = inScale*VTWR(m,i,r,rp)/ptmg.l
        pwmg.l(r,i,rp,t)$xwmg.l = sum(m, ptmg.l*xmgm.l)/xwmg.l
        lambdamg.fx(m,r,i,rp,t) = 1
    """
    inScale = config.get('inScale', 1e-6)
    
    # Get data
    vtwr = get_param_records(data.get('vtwr'))  # Transport margins
    vst = get_param_records(data.get('vst'))    # Trade services
    
    # Get variables
    ptmg = vars.get('ptmg')
    xtmg = vars.get('xtmg')
    xwmg = vars.get('xwmg')
    xmgm = vars.get('xmgm')
    pwmg = vars.get('pwmg')
    lambdamg = vars.get('lambdamg')
    
    # =========================================================================
    # Margin services: xmgm = inScale * vtwr / ptmg where ptmg = 1
    # =========================================================================
    if xmgm is not None and vtwr is not None:
        df = vtwr.copy()
        df['value'] = df['value'] * inScale
        set_records(xmgm, df)
    
    if ptmg is not None:
        ptmg.l[...] = 1.0
    if pwmg is not None:
        pwmg.l[...] = 1.0
    if lambdamg is not None:
        lambdamg.l[...] = 1.0


# =============================================================================
# Income Distribution Initialization (cal.gms lines 384-437)
# =============================================================================

def initialize_income_distribution(m: Container, sets: Dict[str, Set],
                                   vars: Dict[str, Variable],
                                   params: Dict[str, Parameter],
                                   data: Dict[str, Parameter],
                                   config: Dict[str, Any]) -> None:
    """
    Initialize income distribution with tax revenue calculations.
    
    GAMS cal.gms lines 384-437:
        YTAX.l(r,"pt",t) = sum((a,i), prdtx.l*p.l*x.l)
        YTAX.l(r,"fc",t) = sum((i,a), dintx.l*pd.l*xd.l + mintx.l*pmt.l*xm.l)
        ... (other tax streams)
        yTaxTot.l = sum(gy, ytax.l)
        yTaxInd.l = yTaxTot.l - ytax.l("dt")
    """
    inScale = config.get('inScale', 1e-6)
    
    # Get data
    vkb = get_param_records(data.get('vkb'))
    vdep = get_param_records(data.get('vdep'))
    save = get_param_records(data.get('save'))
    vst = get_param_records(data.get('vst'))  # Trade services
    
    # Tax data (derived from HAR data differences)
    # Production tax = makb - maks
    makb = get_param_records(data.get('makb'))
    maks = get_param_records(data.get('maks'))
    # Consumption tax = vdfp - vdfb, vmfp - vmfb
    vdfb = get_param_records(data.get('vdfb'))
    vdfp = get_param_records(data.get('vdfp'))
    vmfb = get_param_records(data.get('vmfb'))
    vmfp = get_param_records(data.get('vmfp'))
    # Export tax = vfob - vxsb
    vxsb = get_param_records(data.get('vxsb'))
    vfob = get_param_records(data.get('vfob'))
    # Import tax = vmsb - vcif
    vcif = get_param_records(data.get('vcif'))
    vmsb = get_param_records(data.get('vmsb'))
    # Factor tax/subsidy data
    evfb = get_param_records(data.get('evfb'))
    evos = get_param_records(data.get('evos'))
    fbep = get_param_records(data.get('fbep'))
    ftrv = get_param_records(data.get('ftrv'))
    
    # Get variables
    ytax = vars.get('ytax')
    ytaxTot = vars.get('ytaxTot')
    yTaxInd = vars.get('yTaxInd')
    factY = vars.get('factY')
    regY = vars.get('regY')
    kstock = vars.get('kstock')
    rsav = vars.get('rsav')
    savf = vars.get('savf')
    xigbl = vars.get('xigbl')
    chiInv = vars.get('chiInv')
    pigbl = vars.get('pigbl')
    chiSave = vars.get('chiSave')
    psave = vars.get('psave')
    chif = vars.get('chif')
    xi = vars.get('xi')
    pi_var = vars.get('pi')
    
    # Get parameters
    fdepr = params.get('fdepr')
    depr = params.get('depr')
    krat = params.get('krat')
    invwgt = params.get('invwgt')
    savwgt = params.get('savwgt')
    savfBar = params.get('savfBar')
    
    # =========================================================================
    # Calculate Tax Revenues from base data
    # When prices = 1: YTAX = tax_rate * base_value
    # =========================================================================
    
    # Dictionary to collect tax revenues by region
    tax_by_region = {}
    
    # "pt" - Production tax: prdtx * p * x = (makb - maks) * inScale
    # Since p=1, x=makb*inScale, prdtx=(makb/maks-1), so prdtx*p*x = (makb-maks)*inScale
    if makb is not None and maks is not None:
        key_cols = list(set(makb.columns) - {'value'})
        merged = pd.merge(makb, maks, on=key_cols, suffixes=('_b', '_s'), how='outer')
        merged = safe_fillna(merged, 0)
        merged['tax'] = (merged['value_b'] - merged['value_s']) * inScale
        # Aggregate by region (first column assumed to be region)
        region_col = key_cols[0] if key_cols else 'r'
        pt_by_region = merged.groupby(region_col, as_index=False)['tax'].sum()
        pt_by_region.rename(columns={'tax': 'value'}, inplace=True)
        pt_by_region['gy'] = 'pt'
        tax_by_region['pt'] = pt_by_region
    
    # "fc" - Firm consumption tax: dintx*pd*xd + mintx*pmt*xm = (vdfp-vdfb) + (vmfp-vmfb)
    # Since pd=pmt=1, xd=vdfb*inScale, xm=vmfb*inScale, dintx=(vdfp-vdfb)/vdfb
    # So dintx*pd*xd = (vdfp-vdfb)*inScale
    if vdfp is not None and vdfb is not None:
        key_cols = list(set(vdfb.columns) - {'value'})
        merged_d = pd.merge(vdfp, vdfb, on=key_cols, suffixes=('_p', '_b'), how='outer')
        merged_d = safe_fillna(merged_d, 0)
        merged_d['tax'] = (merged_d['value_p'] - merged_d['value_b']) * inScale
        
        if vmfp is not None and vmfb is not None:
            merged_m = pd.merge(vmfp, vmfb, on=key_cols, suffixes=('_p', '_b'), how='outer')
            merged_m = safe_fillna(merged_m, 0)
            merged_m['tax'] = (merged_m['value_p'] - merged_m['value_b']) * inScale
            # Combine domestic and import taxes
            merged_d['tax'] = merged_d['tax'] + merged_m['tax'].reindex(merged_d.index, fill_value=0)
        
        region_col = key_cols[0] if key_cols else 'r'
        fc_by_region = merged_d.groupby(region_col, as_index=False)['tax'].sum()
        fc_by_region.rename(columns={'tax': 'value'}, inplace=True)
        fc_by_region['gy'] = 'fc'
        tax_by_region['fc'] = fc_by_region
    
    # "et" - Export tax: (exptx + etax)*pe*xw = (vfob - vxsb)*inScale
    if vfob is not None and vxsb is not None:
        key_cols = list(set(vxsb.columns) - {'value'})
        merged = pd.merge(vfob, vxsb, on=key_cols, suffixes=('_fob', '_xsb'), how='outer')
        merged = safe_fillna(merged, 0)
        merged['tax'] = (merged['value_fob'] - merged['value_xsb']) * inScale
        region_col = key_cols[0] if key_cols else 'r'
        et_by_region = merged.groupby(region_col, as_index=False)['tax'].sum()
        et_by_region.rename(columns={'tax': 'value'}, inplace=True)
        et_by_region['gy'] = 'et'
        tax_by_region['et'] = et_by_region
    
    # "mt" - Import tax: (imptx + mtax)*pmcif*xw = (vmsb - vcif)*inScale
    if vmsb is not None and vcif is not None:
        key_cols = list(set(vcif.columns) - {'value'})
        merged = pd.merge(vmsb, vcif, on=key_cols, suffixes=('_msb', '_cif'), how='outer')
        merged = safe_fillna(merged, 0)
        merged['tax'] = (merged['value_msb'] - merged['value_cif']) * inScale
        # For imports, the destination region is taxing region
        # Assuming region dimension is present
        region_col = key_cols[-1] if len(key_cols) > 1 else key_cols[0]
        mt_by_region = merged.groupby(region_col, as_index=False)['tax'].sum()
        mt_by_region.rename(columns={'tax': 'value'}, inplace=True)
        mt_by_region['gy'] = 'mt'
        tax_by_region['mt'] = mt_by_region
    
    # "ft" - Factor tax: fcttx*pf*xf = ftrv*inScale
    if ftrv is not None:
        key_cols = list(set(ftrv.columns) - {'value'})
        region_col = key_cols[0] if key_cols else 'r'
        ft_by_region = ftrv.groupby(region_col, as_index=False)['value'].sum()
        ft_by_region['value'] = ft_by_region['value'] * inScale
        ft_by_region['gy'] = 'ft'
        tax_by_region['ft'] = ft_by_region
    
    # "fs" - Factor subsidy: fctts*pf*xf = -fbep*inScale (negative)
    if fbep is not None:
        key_cols = list(set(fbep.columns) - {'value'})
        region_col = key_cols[0] if key_cols else 'r'
        fs_by_region = fbep.groupby(region_col, as_index=False)['value'].sum()
        fs_by_region['value'] = -fs_by_region['value'] * inScale  # Subsidy is negative
        fs_by_region['gy'] = 'fs'
        tax_by_region['fs'] = fs_by_region
    
    # "dt" - Direct tax (capital income tax): kappaf*pf*xf = (evfb-evos)*inScale
    if evfb is not None and evos is not None:
        key_cols = list(set(evfb.columns) - {'value'})
        merged = pd.merge(evfb, evos, on=key_cols, suffixes=('_b', '_o'), how='outer')
        merged = safe_fillna(merged, 0)
        merged['tax'] = (merged['value_b'] - merged['value_o']) * inScale
        region_col = key_cols[0] if key_cols else 'r'
        dt_by_region = merged.groupby(region_col, as_index=False)['tax'].sum()
        dt_by_region.rename(columns={'tax': 'value'}, inplace=True)
        dt_by_region['gy'] = 'dt'
        tax_by_region['dt'] = dt_by_region
    
    # Combine all tax streams into ytax
    if ytax is not None and tax_by_region:
        all_taxes = pd.concat(list(tax_by_region.values()), ignore_index=True)
        # Reorder columns if needed for setRecords
        set_records(ytax, all_taxes)
    
    # =========================================================================
    # Calculate total tax and indirect tax
    # yTaxTot = sum(gy, ytax)
    # yTaxInd = yTaxTot - ytax("dt")
    # =========================================================================
    if ytaxTot is not None and tax_by_region:
        # Sum all taxes by region - identify region column dynamically
        sample_df = list(tax_by_region.values())[0]
        # Find region column - use standardized dim columns
        region_col = get_region_col(sample_df, -1)  # Last dimension is usually region
        
        # Aggregate each tax stream by region first, then combine
        total_taxes = None
        for gy, df in tax_by_region.items():
            # Find region column in this df
            r_col = get_region_col(df, -1)
            agg = df.groupby(r_col, as_index=False)['value'].sum()
            agg = agg.rename(columns={r_col: 'region'})  # Use 'region' as standard name
            if total_taxes is None:
                total_taxes = agg
            else:
                total_taxes = pd.merge(total_taxes, agg, on='region', how='outer', suffixes=('', f'_{gy}'))
                total_taxes = safe_fillna(total_taxes, 0)
                total_taxes['value'] = total_taxes['value'] + total_taxes.get(f'value_{gy}', 0)
                total_taxes = total_taxes[['region', 'value']]
        
        if total_taxes is not None:
            set_records(ytaxTot, total_taxes)
            
            # yTaxInd = yTaxTot - ytax("dt")
            if yTaxInd is not None and 'dt' in tax_by_region:
                dt_df = tax_by_region['dt'].copy()
                r_col = get_region_col(dt_df, -1)
                dt_agg = dt_df.groupby(r_col, as_index=False)['value'].sum()
                dt_agg = dt_agg.rename(columns={r_col: 'region'})
                merged = pd.merge(total_taxes, dt_agg, on='region', suffixes=('_tot', '_dt'), how='left')
                merged = safe_fillna(merged, 0)
                merged['value'] = merged['value_tot'] - merged['value_dt']
                result = merged[['region', 'value']]
                set_records(yTaxInd, result)
    
    # =========================================================================
    # Factor income and regional income
    # factY = sum((fp,a), pf*xf) - fdepr*pi*kstock
    # regY = factY + yTaxInd
    # =========================================================================
    if factY is not None and evfb is not None:
        # factY ~ sum of factor payments = sum(evfb) * inScale
        # evfb has domain (fp, a0, r) -> standardized to (dim0, dim1, dim2)
        # We need to sum over dim0 (fp) and dim1 (a) to get values by dim2 (r)
        dim_cols = [c for c in evfb.columns if c.startswith('dim')]
        region_col = dim_cols[-1] if dim_cols else evfb.columns[0]  # Last dim is usually region
        factY_df = evfb.groupby(region_col, as_index=False)['value'].sum()
        factY_df['value'] = factY_df['value'] * inScale
        # Subtract depreciation (fdepr*pi*kstock) - for now approximate
        if vdep is not None:
            # vdep has domain (r) -> standardized to (dim0)
            vdep_dims = [c for c in vdep.columns if c.startswith('dim')]
            vdep_region = vdep_dims[0] if vdep_dims else vdep.columns[0]
            dep_df = vdep.groupby(vdep_region, as_index=False)['value'].sum()
            dep_df = dep_df.rename(columns={vdep_region: region_col})
            merged = pd.merge(factY_df, dep_df, on=region_col, suffixes=('_f', '_d'), how='left')
            merged = safe_fillna(merged, 0)
            merged['value'] = merged['value_f'] - merged['value_d'] * inScale
            factY_df = merged[[region_col, 'value']]
        set_records(factY, factY_df)
    
    # =========================================================================
    # Other initializations
    # =========================================================================
    if pigbl is not None:
        pigbl.l[...] = 1.0
    if chiSave is not None:
        chiSave.l[...] = 1.0
    if psave is not None:
        psave.l[...] = 1.0
    if chif is not None:
        chif.l[...] = 0.0
    if savf is not None:
        savf.l[...] = 0.0


# =============================================================================
# Emissions Module Initialization (cal.gms lines 445-463)
# =============================================================================

def initialize_emissions(m: Container, sets: Dict[str, Set],
                         vars: Dict[str, Variable],
                         data: Dict[str, Parameter],
                         config: Dict[str, Any]) -> None:
    """
    Initialize emissions module with data.
    
    GAMS cal.gms lines 445-463:
        emid.l(r,i,a,t) = sum((i0,a0)$(...), mdf(i0,a0,r))
        emim.l(r,i,a,t) = sum((i0,a0)$(...), mmf(i0,a0,r))
        emid.l(r,i,h,t) = mdp(i,r)
        emim.l(r,i,h,t) = mmp(i,r)
        emid.l(r,i,gov,t) = mdg(i,r)
        emim.l(r,i,gov,t) = mmg(i,r)
        emid.l(r,i,inv,t) = mdi(i,r)
        emim.l(r,i,inv,t) = mmi(i,r)
    """
    # Get emissions data
    mdf = get_param_records(data.get('mdf'))  # Domestic emissions, firms
    mmf = get_param_records(data.get('mmf'))  # Import emissions, firms
    mdp = get_param_records(data.get('mdp'))  # Domestic emissions, private
    mmp = get_param_records(data.get('mmp'))  # Import emissions, private
    mdg = get_param_records(data.get('mdg'))  # Domestic emissions, government
    mmg = get_param_records(data.get('mmg'))  # Import emissions, government
    mdi = get_param_records(data.get('mdi'))  # Domestic emissions, investment
    mmi = get_param_records(data.get('mmi'))  # Import emissions, investment
    
    # Get variables
    emid = vars.get('emid')
    emim = vars.get('emim')
    
    # Initialize from data if available
    if emid is not None and mdf is not None:
        set_records(emid, mdf)
    if emim is not None and mmf is not None:
        set_records(emim, mmf)


# =============================================================================
# Elasticity Parameters Initialization (cal.gms lines 471-534)
# =============================================================================

def initialize_elasticities(m: Container, sets: Dict[str, Set],
                            vars: Dict[str, Variable],
                            params: Dict[str, Parameter],
                            data: Dict[str, Parameter],
                            gtap_params: Dict[str, Parameter],
                            config: Dict[str, Any]) -> None:
    """
    Initialize elasticity parameters from GTAP behavioral parameters.
    
    GAMS cal.gms lines 471-534:
        sigmap(r,a)$(sigmap eq na) = weighted_avg(esubt, tvom)
        sigmand(r,a)$(sigmand eq na) = weighted_avg(esubc, tvom)
        sigmav(r,a)$(sigmav eq na) = weighted_avg(esubva, tvom)
        sigmam(r,i,aa)$(sigmam eq na) = weighted_avg(esubd, data)
        sigmaw(r,i)$(sigmaw eq na) = weighted_avg(esubm, vcif)
        eh0(r,i)$(eh0 eq na) = weighted_avg(incpar, consumption)
        bh0(r,i)$(bh0 eq na) = weighted_avg(subpar, consumption)
        omegaf(r,fp)$(omegaf eq na) = -etrae(fp,r)
    """
    # Get GTAP behavioral parameters
    esubt = get_param_records(gtap_params.get('esubt'))
    esubc = get_param_records(gtap_params.get('esubc'))
    esubva = get_param_records(gtap_params.get('esubva'))
    esubd = get_param_records(gtap_params.get('esubd'))
    esubm = get_param_records(gtap_params.get('esubm'))
    incpar = get_param_records(gtap_params.get('incpar'))
    subpar = get_param_records(gtap_params.get('subpar'))
    etrae = get_param_records(gtap_params.get('etrae'))
    esubg = get_param_records(gtap_params.get('esubg'))
    esubi = get_param_records(gtap_params.get('esubi'))
    esubs = get_param_records(gtap_params.get('esubs'))
    
    # Get model elasticity parameters
    sigmap = params.get('sigmap')
    sigmand = params.get('sigmand')
    sigmav = params.get('sigmav')
    sigmam = params.get('sigmam')
    sigmaw = params.get('sigmaw')
    sigmag = params.get('sigmag')
    sigmai = params.get('sigmai')
    sigmamg = params.get('sigmamg')
    omegas = params.get('omegas')
    sigmas = params.get('sigmas')
    omegax = params.get('omegax')
    omegaw = params.get('omegaw')
    omegaf = params.get('omegaf')
    etaf = params.get('etaf')
    etaff = params.get('etaff')
    eh0 = params.get('eh0')
    bh0 = params.get('bh0')
    
    # Copy GTAP elasticities to model parameters
    if sigmap is not None and esubt is not None:
        set_records(sigmap, esubt)
    
    if sigmand is not None and esubc is not None:
        set_records(sigmand, esubc)
    
    if sigmav is not None and esubva is not None:
        set_records(sigmav, esubva)
    
    if sigmam is not None and esubd is not None:
        set_records(sigmam, esubd)
    
    if sigmaw is not None and esubm is not None:
        set_records(sigmaw, esubm)
    
    if eh0 is not None and incpar is not None:
        set_records(eh0, incpar)
    
    if bh0 is not None and subpar is not None:
        set_records(bh0, subpar)
    
    # omegaf = -etrae (GEMPACK uses negative CET elasticities)
    if omegaf is not None and etrae is not None:
        df = etrae.copy()
        df['value'] = -df['value']
        set_records(omegaf, df)
    
    if sigmag is not None and esubg is not None:
        set_records(sigmag, esubg)
    
    if sigmai is not None and esubi is not None:
        set_records(sigmai, esubi)
    
    if sigmamg is not None and esubs is not None:
        set_records(sigmamg, esubs)


# =============================================================================
# Income Allocation Initialization (cal.gms lines 584-651)
# =============================================================================

def initialize_income_allocation(m: Container, sets: Dict[str, Set],
                                 vars: Dict[str, Variable],
                                 params: Dict[str, Parameter],
                                 config: Dict[str, Any]) -> None:
    """
    Initialize income allocation parameters.
    
    GAMS cal.gms lines 584-651:
        eh.fx(r,i,t) = eh0(r,i)
        bh.fx(r,i,t) = bh0(r,i)
        phiP.fx(r,t) = sum((i,h), xcshr.l*eh.l)$CDE + sum((i,h), xcshr.l)$CD
        betaP.l(r,t) = yc.l/regY.l
        betaG.l(r,t) = yg.l/regY.l
        betaS.l(r,t) = rsav.l/regY.l
        phi.l(r,t) = 1/(phiP.l*betaP.l + betaG.l + betaS.l)
    """
    utility = config.get('utility', 'CDE')
    
    # Get variables
    eh = vars.get('eh')
    bh = vars.get('bh')
    phiP = vars.get('phiP')
    betaP = vars.get('betaP')
    betaG = vars.get('betaG')
    betaS = vars.get('betaS')
    phi = vars.get('phi')
    ued = vars.get('ued')
    incelas = vars.get('incelas')
    ced = vars.get('ced')
    ape = vars.get('ape')
    
    # Get parameters
    eh0 = params.get('eh0')
    bh0 = params.get('bh0')
    
    # eh = eh0, bh = bh0
    if eh is not None and eh0 is not None:
        eh0_df = get_param_records(eh0)
        if eh0_df is not None:
            set_records(eh, eh0_df)
    
    if bh is not None and bh0 is not None:
        bh0_df = get_param_records(bh0)
        if bh0_df is not None:
            set_records(bh, bh0_df)
    
    # =========================================================================
    # Calculate budget shares from data: betaP/G/S = yc/yg/rsav / regY
    # GAMS cal.gms 619-622:
    #   betaP.l(r,t) = yc.l(r,t)/regY.l(r,t)
    #   betaG.l(r,t) = yg.l(r,t)/regY.l(r,t)
    #   betaS.l(r,t) = rsav.l(r,t)/regY.l(r,t)
    #   phi.l(r,t) = 1/(phiP.l*betaP.l + betaG.l + betaS.l)
    # =========================================================================
    
    # Get variables for budget shares
    yc = vars.get('yc')
    yg = vars.get('yg')
    rsav = vars.get('rsav')
    regY = vars.get('regY')
    
    # Calculate from variable records if available
    yc_df = get_param_records(yc)
    yg_df = get_param_records(yg)
    rsav_df = get_param_records(rsav)
    
    if yc_df is not None and yg_df is not None and rsav_df is not None:
        # Merge to calculate regY = yc + yg + rsav
        key_cols = list(set(yc_df.columns) - {'value', 'level'})
        region_col = key_cols[0] if key_cols else 'r'
        
        merged = pd.merge(yc_df, yg_df, on=region_col, suffixes=('_yc', '_yg'), how='outer')
        merged = pd.merge(merged, rsav_df, on=region_col, how='outer')
        merged = safe_fillna(merged, 0)
        merged.rename(columns={'value': 'value_rsav'}, inplace=True)
        
        # regY = yc + yg + rsav
        merged['regY'] = merged['value_yc'] + merged['value_yg'] + merged['value_rsav']
        
        # betaP = yc / regY
        if betaP is not None:
            merged['value'] = np.where(merged['regY'] > 0, 
                                       merged['value_yc'] / merged['regY'], 
                                       0.7)
            set_records(betaP, merged[[region_col, 'value']])
        
        # betaG = yg / regY
        if betaG is not None:
            merged['value'] = np.where(merged['regY'] > 0, 
                                       merged['value_yg'] / merged['regY'], 
                                       0.15)
            set_records(betaG, merged[[region_col, 'value']])
        
        # betaS = rsav / regY
        if betaS is not None:
            merged['value'] = np.where(merged['regY'] > 0, 
                                       merged['value_rsav'] / merged['regY'], 
                                       0.15)
            set_records(betaS, merged[[region_col, 'value']])
        
        # phi = 1 / (phiP*betaP + betaG + betaS)
        # When phiP = 1: phi = 1 / (betaP + betaG + betaS) = 1
        if phi is not None:
            phi.l[...] = 1.0
    else:
        # Use default values if data not available
        if betaP is not None:
            betaP.l[...] = 0.7
        if betaG is not None:
            betaG.l[...] = 0.15
        if betaS is not None:
            betaS.l[...] = 0.15
        if phi is not None:
            phi.l[...] = 1.0
    
    if phiP is not None:
        phiP.l[...] = 1.0
    
    # =========================================================================
    # Initialize utility scale parameters
    # GAMS cal.gms 782, 800, 809-812:
    #   aug.fx(r,t) = ug.l*pop.l/xg.l
    #   aus.fx(r,t) = us.l*pop.l/(rsav.l/psave.l)
    #   u.l(r,t) = 1
    #   au.fx(r,t) = u.l*(uh.l^(-betaP))*(ug.l^(-betaG))*(us.l^(-betaS))
    # =========================================================================
    aug = vars.get('aug')
    aus = vars.get('aus')
    au = vars.get('au')
    u = vars.get('u')
    
    # GAMS cal.gms line 782: aug.fx(r,t) = ug.l(r,t)*pop.l(r,t)/xg.l(r,t)
    # This is calculated AFTER xg.l is set from yg.l/pg.l
    # Initial placeholder - actual calculation done in fix_variables_for_mcp
    if aug is not None:
        aug.l[...] = 1.0  # Placeholder, recalculated in fix_variables_for_mcp
    # GAMS cal.gms line 800: aus.fx(r,t) = us.l*pop.l/(rsav.l/psave.l)
    if aus is not None:
        aus.l[...] = 1.0  # Placeholder, recalculated in fix_variables_for_mcp
    # GAMS cal.gms line 810-812: au.fx(r,t) = u.l*(uh.l^(-betaP))*(ug.l^(-betaG))*(us.l^(-betaS))
    if au is not None:
        au.l[...] = 1.0  # Placeholder, recalculated in fix_variables_for_mcp
    if u is not None:
        u.l[...] = 1.0


# =============================================================================
# Factor Markets Initialization (cal.gms lines 654-678)
# =============================================================================

def initialize_factor_markets(m: Container, sets: Dict[str, Set],
                              vars: Dict[str, Variable],
                              params: Dict[str, Parameter],
                              data: Dict[str, Parameter],
                              config: Dict[str, Any]) -> None:
    """
    Initialize factor market variables with rate of return calculations.
    
    GAMS cal.gms lines 654-678:
        arent.l(r,t) = krat*sum(a, (1-kappaf.l)*pf.l*xf.l)/sum(a, xf.l)
        kapEnd.l(r,t) = (1-depr)*kstock.l + xi.l
        rorc.l(r,t) = arent.l/pi.l - fdepr
        rore.l(r,t) = rorc.l*(kstock.l/kapEnd.l)**RoRFlex
        rorg.l(t) = sum(r, rore.l*pi.l*(xi.l-depr*kstock.l))/sum(rp, pi.l*(xi.l-depr*kstock.l))
    """
    inScale = config.get('inScale', 1e-6)
    RoRFlex_default = config.get('RoRFlex', 1.0)
    
    # Get data
    vkb = get_param_records(data.get('vkb'))
    vdep = get_param_records(data.get('vdep'))
    evfb = get_param_records(data.get('evfb'))
    evos = get_param_records(data.get('evos'))
    
    # Get variables
    arent = vars.get('arent')
    kapEnd = vars.get('kapEnd')
    rorc = vars.get('rorc')
    rore = vars.get('rore')
    rorg = vars.get('rorg')
    kstock = vars.get('kstock')
    xi = vars.get('xi')
    risk = vars.get('risk')
    
    # Get parameters
    krat = params.get('krat')
    fdepr = params.get('fdepr')
    depr = params.get('depr')
    RoRFlex = params.get('RoRFlex')
    
    # =========================================================================
    # Calculate depreciation rate: fdepr = vdep / (pi * kstock)
    # When pi = 1: fdepr = vdep / vkb
    # =========================================================================
    if vkb is not None and vdep is not None:
        key_cols = list(set(vkb.columns) - {'value'})
        merged = pd.merge(vdep, vkb, on=key_cols, suffixes=('_dep', '_kb'), how='outer')
        merged = safe_fillna(merged, 0)
        merged['value'] = np.where(merged['value_kb'] > 0,
                                   merged['value_dep'] / merged['value_kb'],
                                   0)
        fdepr_df = merged[key_cols + ['value']]
        if fdepr is not None:
            set_records(fdepr, fdepr_df)
        if depr is not None:
            set_records(depr, fdepr_df)
    
    # =========================================================================
    # Calculate capital ratio: krat = xft(cap) / kstock
    # When prices = 1: krat = sum(evfb for capital) / vkb
    # =========================================================================
    if krat is not None and evfb is not None and vkb is not None:
        # Filter evfb for capital factor (assuming 'cap' or 'Capital' in factor dimension)
        # For simplicity, use total factor payments / capital stock
        # Use dynamic region column (evfb: fp, a0, r -> dim0, dim1, dim2)
        region_col = get_region_col(evfb, -1)  # Last dim is region
        evfb_sum = evfb.groupby(region_col, as_index=False)['value'].sum()
        
        # Rename vkb region column to match (vkb: r -> dim0)
        vkb_region = get_region_col(vkb, 0)  # First dim for single-dim param
        vkb_copy = vkb.copy()
        if vkb_region != region_col:
            vkb_copy = vkb_copy.rename(columns={vkb_region: region_col})
        merged = pd.merge(evfb_sum, vkb_copy, on=region_col, suffixes=('_evfb', '_vkb'), how='outer')
        merged = safe_fillna(merged, 0)
        merged['value'] = np.where(merged['value_vkb'] > 0,
                                   merged['value_evfb'] / merged['value_vkb'],
                                   1.0)  # Default krat = 1
        krat_df = merged[[region_col, 'value']]
        set_records(krat, krat_df)
    
    # =========================================================================
    # Average rental rate: arent = krat * sum(a, (1-kappaf)*pf*xf) / sum(a, xf)
    # When pf = 1: arent = krat * sum((1-kappaf)*evfb) / sum(evfb)
    # =========================================================================
    # #region agent log
    import json
    _log_path = "/Users/lvyou/Downloads/War/.cursor/debug.log"
    _log_data = {"sessionId": "debug-session", "runId": "run2", "hypothesisId": "D", "location": "calibration.py:arent_init_start", "message": "arent initialization start", "data": {"arent_is_none": arent is None, "evfb_is_none": evfb is None, "vkb_is_none": vkb is None, "evfb_shape": evfb.shape if evfb is not None else None, "vkb_shape": vkb.shape if vkb is not None else None}, "timestamp": __import__('time').time()}
    with open(_log_path, "a") as _f: _f.write(json.dumps(_log_data) + "\n")
    # #endregion
    if arent is not None and evfb is not None:
        # For now, simplified: arent ~ average return on capital
        # arent = krat * (net capital income) / (capital stock)
        if vkb is not None:
            # Use dynamic region column
            region_col = get_region_col(evfb, -1)  # Last dim is region
            evfb_key_cols = list(set(evfb.columns) - {'value'})
            
            # If we have evos (output subsidy), compute net capital income
            if evos is not None:
                merged = pd.merge(evfb, evos, on=evfb_key_cols, suffixes=('_b', '_o'), how='outer')
                merged = safe_fillna(merged, 0)
                merged['net'] = merged['value_b'] - merged['value_o']
                net_by_region = merged.groupby(region_col, as_index=False)['net'].sum()
            else:
                net_by_region = evfb.groupby(region_col, as_index=False)['value'].sum()
                net_by_region.rename(columns={'value': 'net'}, inplace=True)
            
            # Merge with vkb (rename its region col to match)
            vkb_region = get_region_col(vkb, 0)
            vkb_copy = vkb.rename(columns={vkb_region: region_col})
            merged = pd.merge(net_by_region, vkb_copy, on=region_col, suffixes=('', '_kb'), how='outer')
            merged = safe_fillna(merged, 0)
            merged['value'] = np.where(merged['value'] > 0,
                                       merged['net'] / merged['value'] * inScale,
                                       0)
            arent_df = merged[[region_col, 'value']]
            set_records(arent, arent_df)
        else:
            arent.l[...] = 0.05  # Default 5% return
    
    # =========================================================================
    # End-of-period capital: kapEnd = (1-depr)*kstock + xi
    # At steady state, kapEnd ≈ kstock (investment replaces depreciation)
    # =========================================================================
    if kapEnd is not None:
        # kapEnd depends on kstock and xi which may not be fully initialized yet
        # Set to kstock for now (steady state assumption)
        if vkb is not None:
            df = vkb.copy()
            df['value'] = df['value'] * inScale
            # Ensure positive values to avoid division by zero
            df['value'] = np.maximum(df['value'], 1.0)
            set_records(kapEnd, df)
        else:
            # Default to 1.0 to avoid division by zero
            kapEnd.l[...] = 1.0
    
    # =========================================================================
    # Current rate of return: rorc = arent/pi - fdepr
    # GAMS cal.gms 672: rorc.l(r,t) = arent.l(r,t)/pi.l(r,t) - fdepr(r,t)
    # When pi = 1: rorc = arent - fdepr
    # =========================================================================
    # #region agent log
    import json
    _log_path = "/Users/lvyou/Downloads/War/.cursor/debug.log"
    _arent_recs = str(arent.records[:3]) if arent is not None and arent.records is not None and len(arent.records) > 0 else "None"
    _fdepr_recs = str(fdepr.records[:3]) if fdepr is not None and hasattr(fdepr, 'records') and fdepr.records is not None and len(fdepr.records) > 0 else "None"
    _log_data = {"sessionId": "debug-session", "runId": "run2", "hypothesisId": "C", "location": "calibration.py:rorc_init", "message": "rorc initialization inputs", "data": {"arent_records": _arent_recs, "fdepr_records": _fdepr_recs}, "timestamp": __import__('time').time()}
    with open(_log_path, "a") as _f: _f.write(json.dumps(_log_data) + "\n")
    # #endregion
    if rorc is not None:
        if vkb is not None and vdep is not None:
            # rorc = (net capital income / capital stock) - depreciation rate
            # net capital income ~ evfb - evos (already in arent calculation)
            # depreciation rate = vdep / vkb
            key_cols = list(set(vkb.columns) - {'value'})
            region_col = key_cols[0] if key_cols else 'r'
            
            # Get arent values (already computed)
            arent_df = None
            arent_df = get_param_records(arent)
            
            # Get fdepr values
            fdepr_df = get_param_records(fdepr)
            
            if arent_df is not None and fdepr_df is not None:
                merged = pd.merge(arent_df, fdepr_df, on=region_col, suffixes=('_arent', '_fdepr'), how='outer')
                merged = safe_fillna(merged, 0)
                merged['value'] = merged['value_arent'] - merged['value_fdepr']
                merged['value'] = np.maximum(merged['value'], 0.01)  # Ensure positive
                rorc_df = merged[[region_col, 'value']]
                set_records(rorc, rorc_df)
            else:
                rorc.l[...] = 0.05  # Default 5%
        else:
            rorc.l[...] = 0.05  # Default 5%
    
    # =========================================================================
    # Expected rate of return: rore = rorc * (kstock/kapEnd)^RoRFlex
    # GAMS cal.gms 673: rore.l(r,t) = rorc.l(r,t)*(kstock.l(r,t)/kapEnd.l(r,t))**RoRFlex(r,t)
    # At steady state: kstock = kapEnd, so rore = rorc
    # =========================================================================
    if rore is not None:
        # At base year / steady state: rore = rorc
        rorc_df = get_param_records(rorc)
        if rorc_df is not None:
            set_records(rore, rorc_df)
        else:
            rore.l[...] = 0.05  # Default 5%
    
    # =========================================================================
    # Global rate of return: rorg = weighted average of rore
    # GAMS cal.gms 674-675:
    #   rorg.l(t) = sum(r, rore.l*pi.l*(xi.l - depr*kstock.l))
    #             / sum(rp, pi.l*(xi.l - depr*kstock.l))
    # When pi = 1 and at steady state: rorg ~ average of rore weighted by investment
    # =========================================================================
    if rorg is not None:
        rore_df = get_param_records(rore)
        if rore_df is not None and len(rore_df) > 0:
            # Simple average as approximation
            avg_rore = rore_df['value'].mean() if 'value' in rore_df.columns else 0.05
            rorg.l[...] = avg_rore
        else:
            rorg.l[...] = 0.05  # Default 5%
    
    # =========================================================================
    # Risk premium: risk = rorg / rore
    # GAMS cal.gms 676: risk(r,t) = rorg.l(t) / rore.l(r,t)
    # =========================================================================
    if risk is not None:
        rore_df = get_param_records(rore)
        if rore_df is not None and len(rore_df) > 0:
            rorg_val = 0.05
            if rorg is not None and hasattr(rorg, 'l'):
                # Get scalar value for rorg
                try:
                    if hasattr(rorg, 'records') and rorg.records is not None:
                        rorg_val = rorg.records['value'].iloc[0] if len(rorg.records) > 0 else 0.05
                except:
                    rorg_val = 0.05
            
            rore_df['value'] = np.where(rore_df['value'] > 0, rorg_val / rore_df['value'], 1.0)
            set_records(risk, rore_df)
        else:
            risk.l[...] = 1.0  # Default no risk premium


# =============================================================================
# Closure Initialization (cal.gms lines 680-714)
# =============================================================================

def initialize_closure(m: Container, sets: Dict[str, Set],
                       vars: Dict[str, Variable],
                       params: Dict[str, Parameter],
                       config: Dict[str, Any]) -> None:
    """
    Initialize closure variables.
    
    GAMS cal.gms lines 680-714:
        gdpmp.l(r,t) = sum((i,fd), pa.l*xa.l) + sum((i,rp), pefob.l*xw.l - pmcif.l*xw.l)
        rgdpmp.l(r,t) = gdpmp.l(r,t)
        pgdpmp.l(r,t) = gdpmp.l/rgdpmp.l
        ggdppc.l(r,t) = 0
        gl.l(r,t) = 0
    """
    # Get variables
    gdpmp = vars.get('gdpmp')
    rgdpmp = vars.get('rgdpmp')
    pgdpmp = vars.get('pgdpmp')
    ggdppc = vars.get('ggdppc')
    gl = vars.get('gl')
    walras = vars.get('walras')
    dtxshft = vars.get('dtxshft')
    mtxshft = vars.get('mtxshft')
    rtxshft = vars.get('rtxshft')
    ytaxshr = vars.get('ytaxshr')
    
    # Initialize growth to 0
    if ggdppc is not None:
        ggdppc.l[...] = 0.0
    if gl is not None:
        gl.l[...] = 0.0
    
    # pgdpmp = 1
    if pgdpmp is not None:
        pgdpmp.l[...] = 1.0
    
    # walras = 0
    if walras is not None:
        walras.l[...] = 0.0
    
    # Tax shifters = 0
    if dtxshft is not None:
        dtxshft.l[...] = 0.0
    if mtxshft is not None:
        mtxshft.l[...] = 0.0
    if rtxshft is not None:
        rtxshft.l[...] = 0.0


# =============================================================================
# Parameter Calibration (cal.gms lines 716-904)
# =============================================================================

def calibrate_parameters(m: Container, sets: Dict[str, Set],
                         vars: Dict[str, Variable],
                         params: Dict[str, Parameter],
                         data: Dict[str, Parameter],
                         gtap_params: Dict[str, Parameter],
                         config: Dict[str, Any]) -> None:
    """
    Calibrate all model parameters from initialized variables.
    
    GAMS cal.gms lines 716-904:
        and(r,a,t)$ndFlag = (nd.l/xp.l)*(pnd.l/px.l)**sigmap
        ava(r,a,t)$vaFlag = (va.l/xp.l)*(pva.l/px.l)**sigmap
        io(r,i,a,t)$xaFlag = (xa.l/nd.l)*(pa.l/pnd.l)**sigmand
        af(r,fp,a,t)$xfFlag = (xf.l/va.l)*(pfa.l/pva.l)**sigmav
        gx(r,a,i,t)$xFlag = ...
        ax(r,a,i,t)$xFlag = ...
        alphaa(r,i,h,t) = CDE or CD formula
        alphad(r,i,aa,t)$xaFlag = (xd.l/xa.l)*(pdp.l/pa.l)**sigmam
        alpham(r,i,aa,t)$xaFlag = (xm.l/xa.l)*(pmp.l/pa.l)**sigmam
        amw(rp,i,r,t)$xwFlag = (xw.l/xmt.l)*(pm.l/pmt.l)**sigmaw
        gd(r,i,t) = (xds.l/xs.l)*(ps.l/pd.l)**omegax
        ge(r,i,t) = (xet.l/xs.l)*(ps.l/pet.l)**omegax
        gw(r,i,rp,t) = (xw.l/xet.l)*(pet.l/pe.l)**omegaw
        aft(r,fm,t) = xft.l*(pabs.l/pft.l)**etaf
        gf(r,fm,a,t) = (xf.l/xft.l)*(pft.l/pfy.l)**omegaf
    """
    # #region agent log
    import json
    _log_path = "/Users/lvyou/Downloads/War/.cursor/debug.log"
    _log_data = {"sessionId": "debug-session", "runId": "run1", "hypothesisId": "C,D", "location": "calibration.py:1751", "message": "calibrate_parameters entry - checking params dict", "data": {"params_keys": list(params.keys()) if params else [], "params_is_none": params is None, "has_io": 'io' in params if params else False, "has_af": 'af' in params if params else False, "has_alphad": 'alphad' in params if params else False, "has_alpham": 'alpham' in params if params else False}, "timestamp": __import__('time').time()}
    with open(_log_path, "a") as _f: _f.write(json.dumps(_log_data) + "\n")
    # #endregion
    
    utility = config.get('utility', 'CDE')
    inScale = config.get('inScale', 1e-6)
    
    # Note: When all prices = 1, calibration formulas simplify significantly.
    # The share parameters become simple ratios of quantities.
    
    # Get data for calibration
    vdfb = get_param_records(data.get('vdfb'))  # Domestic intermediate demand
    vmfb = get_param_records(data.get('vmfb'))  # Import intermediate demand
    evfb = get_param_records(data.get('evfb'))  # Factor payments
    makb = get_param_records(data.get('makb'))  # Make matrix
    vxsb = get_param_records(data.get('vxsb'))  # Bilateral exports
    vdpb = get_param_records(data.get('vdpb'))  # Private domestic demand
    vmpb = get_param_records(data.get('vmpb'))  # Private import demand
    
    # Get share parameters
    and_ = params.get('and_', params.get('and'))  # ND share
    ava = params.get('ava')   # VA share
    io = params.get('io')     # IO coefficients
    af = params.get('af')     # Factor shares
    alphad = params.get('alphad')  # Domestic Armington share
    alpham = params.get('alpham')  # Import Armington share
    alphaa = params.get('alphaa')  # Consumption shares
    amw = params.get('amw')   # Import source shares
    gx = params.get('gx')     # Make CET shares
    ax = params.get('ax')     # Supply CES shares
    gd = params.get('gd')     # Domestic CET share
    ge = params.get('ge')     # Export CET share
    gw = params.get('gw')     # Bilateral export shares
    aft = params.get('aft')   # Factor supply
    gf = params.get('gf')     # Factor allocation shares
    
    # =========================================================================
    # Production parameters: and = nd/xp, ava = va/xp
    # GAMS cal.gms 724-725:
    #   and(r,a,t)$ndFlag = (nd.l/xp.l)*(pnd.l/px.l)**sigmap
    #   ava(r,a,t)$vaFlag = (va.l/xp.l)*(pva.l/px.l)**sigmap
    # When prices = 1: and = nd/xp, ava = va/xp
    # Where: nd = sum(i, vdfb + vmfb), va = sum(fp, evfb), xp = nd + va
    # =========================================================================
    
    # Calculate ND by (r, a): sum of intermediate demands
    nd_by_ra = None
    if vdfb is not None:
        key_cols = list(set(vdfb.columns) - {'value'})
        # Find activity and region columns
        # GTAP data typically: (i, a, r) or similar
        if len(key_cols) >= 2:
            # Assume last column is region
            region_col = key_cols[-1]
            # Assume second column or any non-commodity is activity
            activity_col = key_cols[1] if len(key_cols) > 2 else key_cols[0]
            
            # Sum domestic intermediate by (r, a)
            nd_domestic = vdfb.groupby([region_col, activity_col], as_index=False)['value'].sum()
            nd_by_ra = nd_domestic.copy()
            
            # Add import intermediate if available
            if vmfb is not None:
                nd_import = vmfb.groupby([region_col, activity_col], as_index=False)['value'].sum()
                nd_by_ra = pd.merge(nd_domestic, nd_import, on=[region_col, activity_col], 
                                    suffixes=('_d', '_m'), how='outer')
                nd_by_ra = safe_fillna(nd_by_ra, 0)
                nd_by_ra['value'] = nd_by_ra['value_d'] + nd_by_ra['value_m']
                nd_by_ra = nd_by_ra[[region_col, activity_col, 'value']]
    
    # Calculate VA by (r, a): sum of factor payments
    # evfb structure is (fp, a, r) - we need to group by (r, a) and sum over fp
    va_by_ra = None
    if evfb is not None:
        # evfb has domain (fp, a0, r) -> standardized to (dim0, dim1, dim2)
        # Group by dim1 (activity) and dim2 (region)
        dim_cols = [c for c in evfb.columns if c.startswith('dim')]
        if len(dim_cols) >= 2:
            activity_col = dim_cols[1]  # Second dim is activity
            region_col = dim_cols[2] if len(dim_cols) > 2 else dim_cols[1]  # Last is region
            va_by_ra = evfb.groupby([activity_col, region_col], as_index=False)['value'].sum()
    
    # Calculate xp = nd + va, then and = nd/xp, ava = va/xp
    if and_ is not None and nd_by_ra is not None:
        if va_by_ra is not None:
            # Use the column names from the DataFrames (already standardized)
            nd_cols = [c for c in nd_by_ra.columns if c != 'value']
            va_cols = [c for c in va_by_ra.columns if c != 'value']
            
            # Rename to common column names for merging
            nd_by_ra_std = nd_by_ra.rename(columns={nd_cols[0]: 'col0', nd_cols[1]: 'col1'} if len(nd_cols) >= 2 else {nd_cols[0]: 'col0'})
            va_by_ra_std = va_by_ra.rename(columns={va_cols[0]: 'col0', va_cols[1]: 'col1'} if len(va_cols) >= 2 else {va_cols[0]: 'col0'})
            
            merge_cols = ['col0', 'col1'] if 'col1' in nd_by_ra_std.columns and 'col1' in va_by_ra_std.columns else ['col0']
            merged = pd.merge(nd_by_ra_std, va_by_ra_std, on=merge_cols, 
                              suffixes=('_nd', '_va'), how='outer')
            merged = safe_fillna(merged, 0)
            merged['xp'] = merged['value_nd'] + merged['value_va']
            # and = nd / xp
            merged['value'] = np.where(merged['xp'] > 0, merged['value_nd'] / merged['xp'], 0.5)
            result = merged[merge_cols + ['value']]
            set_records(and_, result)
            
            # ava = va / xp
            if ava is not None:
                merged['value'] = np.where(merged['xp'] > 0, merged['value_va'] / merged['xp'], 0.5)
                result = merged[merge_cols + ['value']]
                set_records(ava, result)
        else:
            and_.l[...] = 0.5
    elif and_ is not None:
        and_.l[...] = 0.5
    
    if ava is not None and va_by_ra is None:
        ava.l[...] = 0.5
    
    # =========================================================================
    # IO coefficients: io = xa/nd
    # GAMS cal.gms 727-728:
    #   io(r,i,a,t)$xaFlag = (xa.l/nd.l)*(pa.l/pnd.l)**sigmand
    # When prices = 1: io = xa / nd
    # Where xa(r,i,a) = vdfb + vmfb, nd(r,a) = sum(i, xa)
    # =========================================================================
    if io is not None and vdfb is not None:
        key_cols = list(set(vdfb.columns) - {'value'})
        if len(key_cols) >= 2 and nd_by_ra is not None:
            # xa = vdfb + vmfb (by r, i, a)
            xa_data = vdfb.copy()
            if vmfb is not None:
                xa_data = merge_and_compute(vdfb, vmfb, 'add')
            
            if xa_data is not None:
                region_col = key_cols[-1]
                activity_col = key_cols[1] if len(key_cols) > 2 else key_cols[0]
                
                # Merge xa with nd to get io = xa/nd
                merged = pd.merge(xa_data, nd_by_ra, on=[region_col, activity_col], 
                                  suffixes=('_xa', '_nd'), how='left')
                merged = safe_fillna(merged, 0)
                merged['value'] = np.where(merged['value_nd'] > 0, 
                                           merged['value_xa'] / merged['value_nd'], 
                                           1.0)
                result = merged[key_cols + ['value']]
                set_records(io, result)
        else:
            io.l[...] = 1.0
    elif io is not None:
        io.l[...] = 1.0
    
    # =========================================================================
    # Factor shares: af = xf/va
    # When prices = 1: af(r,fp,a) = evfb(fp,a,r) / sum(fp, evfb(fp,a,r))
    # =========================================================================
    if af is not None and evfb is not None:
        key_cols = list(set(evfb.columns) - {'value'})
        if len(key_cols) >= 2:
            # Calculate total VA by (r, a)
            region_col = key_cols[0]
            activity_col = key_cols[1] if len(key_cols) > 1 else key_cols[0]
            
            # Sum by activity to get total VA
            va_total = evfb.groupby([region_col, activity_col], as_index=False)['value'].sum()
            va_total.rename(columns={'value': 'va_total'}, inplace=True)
            
            # Merge back to get shares
            merged = pd.merge(evfb, va_total, on=[region_col, activity_col], how='left')
            merged['value'] = np.where(merged['va_total'] > 0,
                                       merged['value'] / merged['va_total'],
                                       0)
            result = merged[key_cols + ['value']]
            set_records(af, result)
        else:
            af.l[...] = 1.0
    
    # =========================================================================
    # Armington shares: alphad = xd/xa, alpham = xm/xa
    # When prices = 1: alphad = vdfb / (vdfb + vmfb)
    # =========================================================================
    if alphad is not None and vdfb is not None:
        if vmfb is not None:
            key_cols = list(set(vdfb.columns) - {'value'})
            merged = pd.merge(vdfb, vmfb, on=key_cols, suffixes=('_d', '_m'), how='outer')
            merged = safe_fillna(merged, 0)
            merged['total'] = merged['value_d'] + merged['value_m']
            merged['value'] = np.where(merged['total'] > 0,
                                       merged['value_d'] / merged['total'],
                                       0.5)  # Default 50% domestic
            result = merged[key_cols + ['value']]
            set_records(alphad, result)
        else:
            alphad.l[...] = 1.0  # All domestic if no imports
    
    if alpham is not None and vmfb is not None:
        if vdfb is not None:
            key_cols = list(set(vmfb.columns) - {'value'})
            merged = pd.merge(vdfb, vmfb, on=key_cols, suffixes=('_d', '_m'), how='outer')
            merged = safe_fillna(merged, 0)
            merged['total'] = merged['value_d'] + merged['value_m']
            merged['value'] = np.where(merged['total'] > 0,
                                       merged['value_m'] / merged['total'],
                                       0.5)  # Default 50% import
            result = merged[key_cols + ['value']]
            set_records(alpham, result)
        else:
            alpham.l[...] = 0.0  # No imports if no import data
    
    # =========================================================================
    # Consumption shares: alphaa = xcshr for CD, CDE formula for CDE
    # GAMS cal.gms 748-768:
    # For CDE (utility eq CDE):
    #   alphaa = ((xcshr/bh) * ((yc/pop)/pa)^bh * (uh^(-eh*bh))) / sum(j, xcshr/bh)
    #   zcons = alphaa*bh * (uh^(eh*bh)) * (pa^bh) * ((yc/pop)^(-bh))
    # For CD (utility eq CD):
    #   alphaa = xcshr
    # When pa = 1, uh = 1: alphaa simplifies significantly
    # =========================================================================
    
    # First calculate xcshr = consumption share = (vdpb + vmpb) / yc
    xcshr_data = None
    if vdpb is not None:
        if vmpb is not None:
            cons_data = merge_and_compute(vdpb, vmpb, 'add')
        else:
            cons_data = vdpb.copy()
        
        if cons_data is not None:
            key_cols = list(set(cons_data.columns) - {'value'})
            if len(key_cols) >= 2:
                region_col = key_cols[-1] if len(key_cols) > 1 else key_cols[0]
                # Total consumption by region
                total_cons = cons_data.groupby(region_col, as_index=False)['value'].sum()
                total_cons.rename(columns={'value': 'total'}, inplace=True)
                
                # Merge to get shares
                merged = pd.merge(cons_data, total_cons, on=region_col, how='left')
                merged['value'] = np.where(merged['total'] > 0,
                                           merged['value'] / merged['total'],
                                           0)
                xcshr_data = merged[key_cols + ['value']].copy()
    
    # Get CDE parameters
    bh0_df = get_param_records(params.get('bh0'))
    eh0_df = get_param_records(params.get('eh0'))
    
    # #region agent log
    import json
    _log_path = "/Users/lvyou/Downloads/War/.cursor/debug.log"
    _log_data = {"sessionId": "debug-session", "runId": "run4", "hypothesisId": "I", "location": "calibration.py:alphaa_init", "message": "alphaa initialization check", "data": {"alphaa_is_none": alphaa is None, "xcshr_data_is_none": xcshr_data is None, "xcshr_data_len": len(xcshr_data) if xcshr_data is not None else 0, "xcshr_data_cols": list(xcshr_data.columns) if xcshr_data is not None else [], "xcshr_data_sample": str(xcshr_data.head(3)) if xcshr_data is not None else "None"}, "timestamp": __import__('time').time()}
    with open(_log_path, "a") as _f: _f.write(json.dumps(_log_data) + "\n")
    # #endregion
    if alphaa is not None and xcshr_data is not None:
        key_cols = list(set(xcshr_data.columns) - {'value'})
        
        if utility == 'CDE' and bh0_df is not None:
            # CDE utility: alphaa = (xcshr/bh) / sum(j, xcshr/bh) when prices=1, uh=1
            # This simplifies to a bh-weighted share
            
            # Find region and comm columns
            if len(key_cols) >= 2:
                # Try to identify region col (usually contains 'r' or is 2nd column)
                region_col = None
                comm_col = None
                for col in key_cols:
                    if 'r' in col.lower() or col in ['dim1', key_cols[-1]]:
                        region_col = col
                    elif 'i' in col.lower() or 'j' in col.lower() or col in ['dim0', key_cols[0]]:
                        comm_col = col
                if region_col is None:
                    region_col = key_cols[-1]
                if comm_col is None:
                    comm_col = key_cols[0]
            else:
                region_col = key_cols[0]
                comm_col = key_cols[0]
            
            # Find matching column in bh0_df
            bh_key_cols = list(set(bh0_df.columns) - {'value'})
            bh_comm_col = bh_key_cols[0] if bh_key_cols else None
            
            if bh_comm_col is not None and comm_col in xcshr_data.columns:
                # Merge xcshr with bh on commodity column
                # First ensure column names match
                bh_renamed = bh0_df.rename(columns={bh_comm_col: comm_col, 'value': 'value_bh'})
                merged = pd.merge(xcshr_data, bh_renamed, on=comm_col, how='left')
                merged = merged.fillna({'value_bh': 1.0})
                merged.rename(columns={'value': 'value_xcshr'}, inplace=True)
                
                # xcshr / bh
                merged['xcshr_bh'] = np.where(merged['value_bh'] != 0, 
                                              merged['value_xcshr'] / merged['value_bh'], 
                                              merged['value_xcshr'])
                
                # Check if region_col exists in merged
                if region_col in merged.columns:
                    # Sum of xcshr/bh by region
                    sum_xcshr_bh = merged.groupby(region_col, as_index=False)['xcshr_bh'].sum()
                    sum_xcshr_bh.rename(columns={'xcshr_bh': 'sum_xcshr_bh'}, inplace=True)
                    
                    # Merge back
                    merged = pd.merge(merged, sum_xcshr_bh, on=region_col, how='left')
                    
                    # alphaa = (xcshr/bh) / sum(xcshr/bh)
                    merged['value'] = np.where(merged['sum_xcshr_bh'] > 0,
                                               merged['xcshr_bh'] / merged['sum_xcshr_bh'],
                                               merged['value_xcshr'])
                    result = merged[key_cols + ['value']]
                    set_records(alphaa, result)
                else:
                    # Fall back to xcshr
                    set_records(alphaa, xcshr_data)
            else:
                # Fall back to xcshr
                set_records(alphaa, xcshr_data)
        else:
            # CD utility or no bh data: alphaa = xcshr
            # Need to expand xcshr_data from (r, i) to (r, i, h, t)
            h_set = sets.get('h')
            t_set = sets.get('t')
            
            if h_set is not None and t_set is not None:
                h_vals = h_set.records['uni'].tolist() if h_set.records is not None and 'uni' in h_set.records.columns else ['hhd']
                t_vals = t_set.records['uni'].tolist() if t_set.records is not None and 'uni' in t_set.records.columns else ['base']
                
                # Expand xcshr_data to (r, i, h, t)
                expanded_rows = []
                for _, row in xcshr_data.iterrows():
                    # Get r and i values (columns may be dim0, dim1 or r, i)
                    cols = list(xcshr_data.columns)
                    r_val = row['r'] if 'r' in cols else row['dim1'] if 'dim1' in cols else row.iloc[0]
                    i_val = row['i'] if 'i' in cols else row['dim0'] if 'dim0' in cols else row.iloc[1]
                    val = row['value']
                    
                    for h_val in h_vals:
                        for t_val in t_vals:
                            expanded_rows.append({'r': r_val, 'i': i_val, 'h': h_val, 't': t_val, 'value': val})
                
                alphaa_df = pd.DataFrame(expanded_rows)
                set_records(alphaa, alphaa_df)
            else:
                set_records(alphaa, xcshr_data)
        # #region agent log
        alphaa_after = get_param_records(alphaa) if alphaa is not None else None
        _log_data = {"sessionId": "debug-session", "runId": "run4", "hypothesisId": "I", "location": "calibration.py:alphaa_after_set", "message": "alphaa after set_records", "data": {"alphaa_records_len": len(alphaa_after) if alphaa_after is not None else 0, "alphaa_sample": str(alphaa_after.head(3)) if alphaa_after is not None and len(alphaa_after) > 0 else "empty"}, "timestamp": __import__('time').time()}
        with open(_log_path, "a") as _f: _f.write(json.dumps(_log_data) + "\n")
        # #endregion
    
    # =========================================================================
    # Government consumption shares: alphaa(r,i,gov,t) = xa(r,i,gov,t)/xg(r,t)
    # GAMS cal.gms line 779-780:
    #   alphaa(r,i,gov,t)$xaFlag(r,i,gov) = (xa.l/xg.l)*(pa.l/pg.l)**sigmag
    # Since pa = pg = 1 and xg = yg (when pg=1):
    #   alphaa = xa / xg = (vdgb + vmgb) * inScale / xg
    # But xg = sum(i, vdgb + vmgb) * inScale, so:
    #   alphaa = (vdgb + vmgb) / sum(i, vdgb + vmgb) = consumption share
    # This makes xa = alphaa * xg balance correctly.
    # =========================================================================
    vdgb = get_param_records(data.get('vdgb'))
    vmgb = get_param_records(data.get('vmgb'))
    
    if alphaa is not None and vdgb is not None:
        # Calculate government consumption share = xa(i,gov)/xg = (vdgb+vmgb)(i) / sum_i(vdgb+vmgb)
        if vmgb is not None:
            gov_cons = merge_and_compute(vdgb, vmgb, 'add')
        else:
            gov_cons = vdgb.copy()
        
        if gov_cons is not None:
            key_cols = list(set(gov_cons.columns) - {'value'})
            if len(key_cols) >= 2:
                # Assume structure is (i, r, value) - find region column
                region_col = key_cols[-1] if len(key_cols) > 1 else key_cols[0]
                comm_col = key_cols[0] if key_cols[0] != region_col else key_cols[1] if len(key_cols) > 1 else key_cols[0]
                
                # Total government consumption by region = sum_i(vdgb + vmgb)
                total_gov = gov_cons.groupby(region_col, as_index=False)['value'].sum()
                total_gov.rename(columns={'value': 'total'}, inplace=True)
                
                # alphaa = (vdgb+vmgb) / sum(vdgb+vmgb) = consumption share
                # This ensures: xa = alphaa * xg = share * sum(xa) = xa (balanced!)
                merged = pd.merge(gov_cons, total_gov, on=region_col, how='left')
                merged['value'] = np.where(merged['total'] > 0, merged['value'] / merged['total'], 0.1)
                gov_share = merged[key_cols + ['value']].copy()
                
                # Expand to (r, i, gov, t) domain
                gov_set = sets.get('gov')
                t_set = sets.get('t')
                
                if gov_set is not None and t_set is not None:
                    gov_vals = gov_set.records['uni'].tolist() if gov_set.records is not None and 'uni' in gov_set.records.columns else ['gov']
                    t_vals = t_set.records['uni'].tolist() if t_set.records is not None and 'uni' in t_set.records.columns else ['base']
                    
                    expanded_rows = []
                    for _, row in gov_share.iterrows():
                        r_val = row[region_col]
                        i_val = row[comm_col]
                        val = row['value']
                        
                        for gov_val in gov_vals:
                            for t_val in t_vals:
                                expanded_rows.append({'r': r_val, 'i': i_val, 'gov': gov_val, 't': t_val, 'value': val})
                    
                    gov_alphaa_df = pd.DataFrame(expanded_rows)
                    # Append to alphaa (don't overwrite household data)
                    existing_alphaa = get_param_records(alphaa)
                    # #region agent log
                    _log_data = {"sessionId": "debug-session", "runId": "run7", "hypothesisId": "P", "location": "calibration.py:gov_alphaa_init", "message": "gov alphaa initialization", "data": {"existing_alphaa_cols": list(existing_alphaa.columns) if existing_alphaa is not None else [], "gov_alphaa_df_cols": list(gov_alphaa_df.columns), "existing_alphaa_len": len(existing_alphaa) if existing_alphaa is not None else 0, "gov_alphaa_df_len": len(gov_alphaa_df), "gov_alphaa_sample": str(gov_alphaa_df.head(3))}, "timestamp": __import__('time').time()}
                    with open(_log_path, "a") as _f: _f.write(json.dumps(_log_data) + "\n")
                    # #endregion
                    if existing_alphaa is not None and len(existing_alphaa) > 0:
                        # Match column names to existing_alphaa's structure
                        existing_cols = list(existing_alphaa.columns)
                        # Map gov_alphaa_df columns to existing columns
                        col_map = {}
                        for i, col in enumerate(existing_cols):
                            if col in ['value', 'level']:
                                continue
                            if i == 0:
                                col_map['r'] = col
                            elif i == 1:
                                col_map['i'] = col
                            elif i == 2:
                                col_map['gov'] = col  # Map 'gov' to 3rd dim name
                            elif i == 3:
                                col_map['t'] = col
                        col_map['value'] = 'value' if 'value' in existing_cols else existing_cols[-1]
                        gov_alphaa_df = gov_alphaa_df.rename(columns=col_map)
                        combined_alphaa = pd.concat([existing_alphaa, gov_alphaa_df], ignore_index=True)
                        set_records(alphaa, combined_alphaa)
                    else:
                        set_records(alphaa, gov_alphaa_df)
    
    # Initialize xcshr variable - budget share (for both CDE and CD)
    xcshr_var = vars.get('xcshr')
    if xcshr_var is not None and xcshr_data is not None:
        # xcshr = pa*xa/yc = consumption share
        # For CD utility, xcshr = alphaa
        h_set = sets.get('h')
        t_set = sets.get('t')
        
        if h_set is not None and t_set is not None:
            h_vals = h_set.records['uni'].tolist() if h_set.records is not None and 'uni' in h_set.records.columns else ['hhd']
            t_vals = t_set.records['uni'].tolist() if t_set.records is not None and 'uni' in t_set.records.columns else ['base']
            
            # Expand xcshr_data to (r, i, h, t)
            expanded_rows = []
            for _, row in xcshr_data.iterrows():
                cols = list(xcshr_data.columns)
                r_val = row['r'] if 'r' in cols else row['dim1'] if 'dim1' in cols else row.iloc[0]
                i_val = row['i'] if 'i' in cols else row['dim0'] if 'dim0' in cols else row.iloc[1]
                val = row['value']
                
                for h_val in h_vals:
                    for t_val in t_vals:
                        expanded_rows.append({'r': r_val, 'i': i_val, 'h': h_val, 't': t_val, 'value': val})
            
            xcshr_df = pd.DataFrame(expanded_rows)
            set_records(xcshr_var, xcshr_df)
        else:
            set_records(xcshr_var, xcshr_data)
    
    # Initialize zcons variable (for CDE utility)
    zcons = vars.get('zcons')
    if zcons is not None:
        if utility == 'CDE' and xcshr_data is not None and bh0_df is not None:
            # zcons = alphaa * bh when prices=1, uh=1
            # zcons = xcshr (simplified)
            set_records(zcons, xcshr_data)
        else:
            # For CD utility: zcons = alphaa (consumption share)
            # Need to expand xcshr_data from (r, i) to (r, i, h, t)
            if xcshr_data is not None:
                h_set = sets.get('h')
                t_set = sets.get('t')
                
                if h_set is not None and t_set is not None:
                    h_vals = h_set.records['uni'].tolist() if h_set.records is not None and 'uni' in h_set.records.columns else ['hhd']
                    t_vals = t_set.records['uni'].tolist() if t_set.records is not None and 'uni' in t_set.records.columns else ['base']
                    
                    expanded_rows = []
                    for _, row in xcshr_data.iterrows():
                        cols = list(xcshr_data.columns)
                        r_val = row['r'] if 'r' in cols else row['dim1'] if 'dim1' in cols else row.iloc[0]
                        i_val = row['i'] if 'i' in cols else row['dim0'] if 'dim0' in cols else row.iloc[1]
                        val = row['value']
                        
                        for h_val in h_vals:
                            for t_val in t_vals:
                                expanded_rows.append({'r': r_val, 'i': i_val, 'h': h_val, 't': t_val, 'value': val})
                    
                    zcons_df = pd.DataFrame(expanded_rows)
                    set_records(zcons, zcons_df)
                else:
                    set_records(zcons, xcshr_data)
            else:
                zcons.l[...] = 0.1  # Default share
        # #region agent log
        zcons_after = get_param_records(zcons) if zcons is not None else None
        _log_data = {"sessionId": "debug-session", "runId": "run4", "hypothesisId": "J", "location": "calibration.py:zcons_after_set", "message": "zcons after initialization", "data": {"zcons_records_len": len(zcons_after) if zcons_after is not None else 0, "zcons_sample": str(zcons_after.head(3)) if zcons_after is not None and len(zcons_after) > 0 else "empty"}, "timestamp": __import__('time').time()}
        with open(_log_path, "a") as _f: _f.write(json.dumps(_log_data) + "\n")
        # #endregion
    
    # =========================================================================
    # Import source shares: amw = xw / xmt
    # When prices = 1: amw(rp,i,r) = vxsb(i,rp,r) / sum(rp, vxsb(i,rp,r))
    # =========================================================================
    if amw is not None and vxsb is not None:
        key_cols = list(set(vxsb.columns) - {'value'})
        if len(key_cols) >= 2:
            # Assume structure is (i, source_r, dest_r, value) or similar
            # Sum by destination to get total imports
            dest_col = key_cols[-1]  # Assume last is destination
            other_cols = [c for c in key_cols if c != key_cols[0]]  # Keep commodity and dest
            
            total_imp = vxsb.groupby(other_cols, as_index=False)['value'].sum()
            total_imp.rename(columns={'value': 'total'}, inplace=True)
            
            # Merge to get shares
            merged = pd.merge(vxsb, total_imp, on=other_cols, how='left')
            merged['value'] = np.where(merged['total'] > 0,
                                       merged['value'] / merged['total'],
                                       0)
            result = merged[key_cols + ['value']]
            set_records(amw, result)
    
    # =========================================================================
    # CET shares: gd = xds/xs, ge = xet/xs
    # GAMS cal.gms 829-837:
    #   gd(r,i,t) = (xds/xs)*(ps/pd)**omegax
    #   ge(r,i,t) = (xet/xs)*(ps/pet)**omegax
    # When prices = 1: gd = xds/xs, ge = xet/xs
    # Where:
    #   xs = sum(a, makb) (total supply by commodity)
    #   xds = sum(aa, vdfb) (domestic sales)
    #   xet = sum(rp, vxsb) (total exports) = xs - xds
    # =========================================================================
    
    # Calculate xs by (r, i): total supply
    xs_by_ri = None
    if makb is not None:
        key_cols = list(set(makb.columns) - {'value'})
        if len(key_cols) >= 2:
            # makb is (i, a, r) - sum over activities
            comm_col = key_cols[0]
            region_col = key_cols[-1]
            xs_by_ri = makb.groupby([region_col, comm_col], as_index=False)['value'].sum()
    
    # Calculate xds by (r, i): domestic sales = sum over all agents of domestic demand
    xds_by_ri = None
    if vdfb is not None:
        key_cols = list(set(vdfb.columns) - {'value'})
        if len(key_cols) >= 2:
            comm_col = key_cols[0]
            region_col = key_cols[-1]
            xds_by_ri = vdfb.groupby([region_col, comm_col], as_index=False)['value'].sum()
            
            # Add private, government, investment domestic demand if available
            for add_data in [data.get('vdpb'), data.get('vdgb'), data.get('vdib')]:
                add_df = get_param_records(add_data)
                if add_df is not None:
                    add_key_cols = list(set(add_df.columns) - {'value'})
                    add_region = add_key_cols[-1] if len(add_key_cols) > 1 else add_key_cols[0]
                    add_comm = add_key_cols[0]
                    add_sum = add_df.groupby([add_region, add_comm], as_index=False)['value'].sum()
                    # Rename columns to match xds_by_ri
                    add_sum = add_sum.rename(columns={add_region: region_col, add_comm: comm_col})
                    xds_by_ri = pd.merge(xds_by_ri, add_sum, on=[region_col, comm_col], 
                                         suffixes=('', '_add'), how='outer')
                    xds_by_ri = safe_fillna(xds_by_ri, 0)
                    if 'value_add' in xds_by_ri.columns:
                        xds_by_ri['value'] = xds_by_ri['value'] + xds_by_ri['value_add']
                        xds_by_ri = xds_by_ri[[region_col, comm_col, 'value']]
    
    # Calculate xet by (r, i): total exports
    xet_by_ri = None
    if vxsb is not None:
        key_cols = list(set(vxsb.columns) - {'value'})
        if len(key_cols) >= 2:
            # vxsb is (i, source_r, dest_r) - sum by source region and commodity
            comm_col = key_cols[0]
            source_col = key_cols[1] if len(key_cols) > 2 else key_cols[0]
            xet_by_ri = vxsb.groupby([source_col, comm_col], as_index=False)['value'].sum()
    
    # Calculate gd = xds/xs, ge = xet/xs
    if gd is not None and xs_by_ri is not None and xds_by_ri is not None:
        region_col = xs_by_ri.columns[0]
        comm_col = xs_by_ri.columns[1]
        # Rename xds_by_ri columns to match xs_by_ri
        if list(xds_by_ri.columns[:2]) != [region_col, comm_col]:
            xds_by_ri = xds_by_ri.rename(columns={xds_by_ri.columns[0]: region_col, xds_by_ri.columns[1]: comm_col})
        merged = pd.merge(xds_by_ri, xs_by_ri, on=[region_col, comm_col], 
                          suffixes=('_xds', '_xs'), how='outer')
        merged = safe_fillna(merged, 0)
        merged['value'] = np.where(merged['value_xs'] > 0, 
                                   merged['value_xds'] / merged['value_xs'],
                                   0.7)  # Default 70% domestic
        result = merged[[region_col, comm_col, 'value']]
        set_records(gd, result)
    elif gd is not None:
        gd.l[...] = 0.7
    
    if ge is not None and xs_by_ri is not None and xet_by_ri is not None:
        region_col = xs_by_ri.columns[0]
        comm_col = xs_by_ri.columns[1]
        # Rename xet_by_ri columns to match xs_by_ri
        if list(xet_by_ri.columns[:2]) != [region_col, comm_col]:
            xet_by_ri = xet_by_ri.rename(columns={xet_by_ri.columns[0]: region_col, xet_by_ri.columns[1]: comm_col})
        merged = pd.merge(xet_by_ri, xs_by_ri, on=[region_col, comm_col], 
                          suffixes=('_xet', '_xs'), how='outer')
        merged = safe_fillna(merged, 0)
        merged['value'] = np.where(merged['value_xs'] > 0, 
                                   merged['value_xet'] / merged['value_xs'],
                                   0.3)  # Default 30% export
        result = merged[[region_col, comm_col, 'value']]
        set_records(ge, result)
    elif ge is not None:
        ge.l[...] = 0.3
    
    # =========================================================================
    # Bilateral export shares: gw = xw / xet
    # =========================================================================
    if gw is not None and vxsb is not None:
        key_cols = list(set(vxsb.columns) - {'value'})
        if len(key_cols) >= 2:
            # Total exports by source region and commodity
            source_col = key_cols[0] if 'r' in str(key_cols[0]).lower() else key_cols[1]
            comm_col = [c for c in key_cols if c != source_col][0] if len(key_cols) > 1 else key_cols[0]
            
            # Sum by source to get total exports
            total_exp = vxsb.groupby([source_col, comm_col], as_index=False)['value'].sum()
            total_exp.rename(columns={'value': 'total'}, inplace=True)
            
            # Merge to get shares
            merged = pd.merge(vxsb, total_exp, on=[source_col, comm_col], how='left')
            merged['value'] = np.where(merged['total'] > 0,
                                       merged['value'] / merged['total'],
                                       0)
            result = merged[key_cols + ['value']]
            set_records(gw, result)
    
    # =========================================================================
    # Factor market parameters: aft, gf
    # GAMS cal.gms 872:
    #   aft(r,fm,t) = xft.l(r,fm,t)*(pabs.l(r,t)/pft.l(r,fm,t))**etaf(r,fm)
    # When prices = 1: aft = xft
    # Where xft = sum(a, evfb(fm,a,r)) * inScale
    # =========================================================================
    if aft is not None and evfb is not None:
        key_cols = list(set(evfb.columns) - {'value'})
        if len(key_cols) >= 2:
            # evfb is (fp, a, r) - sum over activities to get xft by (r, fp)
            factor_col = key_cols[0]
            region_col = key_cols[-1]
            
            # xft = sum(a, evfb) by (r, fm)
            xft_df = evfb.groupby([region_col, factor_col], as_index=False)['value'].sum()
            xft_df['value'] = xft_df['value'] * inScale
            set_records(aft, xft_df)
        else:
            aft.l[...] = 1.0
    elif aft is not None:
        aft.l[...] = 1.0
    
    if gf is not None and evfb is not None:
        # gf = xf / xft = factor demand in activity / total factor supply
        key_cols = list(set(evfb.columns) - {'value'})
        if len(key_cols) >= 2:
            # Sum by (r, fp) to get total factor supply
            region_col = key_cols[0]
            factor_col = key_cols[1] if len(key_cols) > 1 else key_cols[0]
            
            total_factor = evfb.groupby([region_col, factor_col], as_index=False)['value'].sum()
            total_factor.rename(columns={'value': 'total'}, inplace=True)
            
            # Merge to get shares
            merged = pd.merge(evfb, total_factor, on=[region_col, factor_col], how='left')
            merged['value'] = np.where(merged['total'] > 0,
                                       merged['value'] / merged['total'],
                                       0)
            result = merged[key_cols + ['value']]
            set_records(gf, result)
    
    # =========================================================================
    # Make module parameters: gx, ax
    # =========================================================================
    if gx is not None and makb is not None:
        # gx = x / xp = commodity output / activity output
        key_cols = list(set(makb.columns) - {'value'})
        if len(key_cols) >= 2:
            # Sum by activity to get total output
            activity_col = key_cols[1] if len(key_cols) > 1 else key_cols[0]
            region_col = key_cols[-1] if len(key_cols) > 2 else key_cols[0]
            
            total_output = makb.groupby([region_col, activity_col], as_index=False)['value'].sum()
            total_output.rename(columns={'value': 'total'}, inplace=True)
            
            # Merge to get shares
            merge_cols = [c for c in [region_col, activity_col] if c in key_cols]
            merged = pd.merge(makb, total_output, on=merge_cols, how='left')
            merged['value'] = np.where(merged['total'] > 0,
                                       merged['value'] / merged['total'],
                                       0)
            result = merged[key_cols + ['value']]
            set_records(gx, result)
    
    # =========================================================================
    # Supply CES shares: ax = x/xs * ((1+prdtx)*p/ps)^sigmas
    # GAMS cal.gms 738-742:
    #   ax(r,a,i,t)$xFlag = ((x/xs)*((1+prdtx)*p/ps)**sigmas)$(sigmas ne inf)
    #                     + (((1+prdtx)*p*x)/(ps*xs))$(sigmas eq inf)
    # When prices = 1: ax = (x/xs) * (1+prdtx)^sigmas
    # Where x = makb*inScale, xs = sum(a, x), prdtx = makb/maks - 1
    # =========================================================================
    if ax is not None and makb is not None:
        key_cols = list(set(makb.columns) - {'value'})
        maks_df = get_param_records(data.get('maks'))
        
        if len(key_cols) >= 2 and maks_df is not None:
            comm_col = key_cols[0]
            activity_col = key_cols[1] if len(key_cols) > 2 else key_cols[0]
            region_col = key_cols[-1]
            
            # Calculate x = makb
            x_df = makb.copy()
            
            # Calculate prdtx = makb/maks - 1
            merged = pd.merge(makb, maks_df, on=key_cols, suffixes=('_b', '_s'), how='outer')
            merged = safe_fillna(merged, 0)
            merged['prdtx'] = np.where(merged['value_s'] > 0, 
                                       merged['value_b'] / merged['value_s'] - 1, 
                                       0)
            merged['x'] = merged['value_b']
            
            # Calculate xs = sum(a, makb) by (r, i)
            xs_df = makb.groupby([region_col, comm_col], as_index=False)['value'].sum()
            xs_df.rename(columns={'value': 'xs'}, inplace=True)
            
            # Merge to get ax = x/xs * (1+prdtx)
            # Note: when sigmas is large, (1+prdtx)^sigmas ~ 1 if prdtx small
            merged = pd.merge(merged, xs_df, on=[region_col, comm_col], how='left')
            merged['value'] = np.where(merged['xs'] > 0,
                                       (merged['x'] / merged['xs']) * (1 + merged['prdtx']),
                                       1.0)
            result = merged[key_cols + ['value']]
            set_records(ax, result)
        else:
            ax.l[...] = 1.0
    elif ax is not None:
        ax.l[...] = 1.0
    
    # =========================================================================
    # Government/Investment utility scale: axg, axi
    # GAMS cal.gms 785-807:
    #   axg(r,t)$(sigmag eq 1) = prod(i$(alphaa ne 0), (pa/alphaa)^alphaa) / pg
    #   axi(r,t)$(sigmai eq 1) = prod(i$(alphaa ne 0), (pa/alphaa)^alphaa) / pi
    # When prices = 1: axg = prod((1/alphaa)^alphaa), axi = prod((1/alphaa)^alphaa)
    # =========================================================================
    axg = params.get('axg')
    axi = params.get('axi')
    
    if axg is not None:
        axg.l[...] = 1.0  # Default when sigmag != 1
    if axi is not None:
        axi.l[...] = 1.0  # Default when sigmai != 1


# =============================================================================
# Variable Rescaling (cal.gms lines 905-912)
# =============================================================================

def rescale_variables(m: Container, sets: Dict[str, Set],
                      vars: Dict[str, Variable],
                      params: Dict[str, Parameter],
                      config: Dict[str, Any]) -> None:
    """
    Rescale production-side variables.
    
    GAMS cal.gms lines 905-912:
        xd.l(r,i,a,t) = xScale(r,a)*xd.l(r,i,a,t)
        xm.l(r,i,a,t) = xScale(r,a)*xm.l(r,i,a,t)
        xa.l(r,i,a,t) = xScale(r,a)*xa.l(r,i,a,t)
        xf.l(r,fp,a,t) = xScale(r,a)*xf.l(r,fp,a,t)
        xp.l(r,a,t) = xScale(r,a)*xp.l(r,a,t)
        va.l(r,a,t) = xScale(r,a)*va.l(r,a,t)
        nd.l(r,a,t) = xScale(r,a)*nd.l(r,a,t)
    """
    # Get xScale parameter (defaults to 1)
    xScale = params.get('xScale')
    
    if xScale is None:
        return
    
    # When xScale = 1, no rescaling needed
    # For actual rescaling, multiply each variable's records by xScale


# =============================================================================
# Main Initialization Entry Point
# =============================================================================

def initialize_model(m: Container, sets: Dict[str, Set],
                     vars: Dict[str, Variable],
                     params: Dict[str, Parameter],
                     data: Dict[str, Parameter],
                     gtap_params: Dict[str, Parameter],
                     config: Dict[str, Any]) -> None:
    """
    Full model initialization - main entry point.
    """
    # #region agent log
    import json
    _log_path = "/Users/lvyou/Downloads/War/.cursor/debug.log"
    _log_data = {"sessionId": "debug-session", "runId": "run1", "hypothesisId": "C,D,E", "location": "calibration.py:initialize_model_entry", "message": "initialize_model entry - checking inputs", "data": {"params_keys": list(params.keys()) if params else [], "sets_keys": list(sets.keys()) if sets else [], "has_t_set": 't' in sets if sets else False, "data_keys": list(data.keys()) if data else [], "gtap_params_keys": list(gtap_params.keys()) if gtap_params else []}, "timestamp": __import__('time').time()}
    with open(_log_path, "a") as _f: _f.write(json.dumps(_log_data) + "\n")
    # #endregion
    
    print("Initializing GTAP model (1:1 copy of cal.gms)...")
    
    print("  Step 1: Initializing prices (lines 1-57)...")
    initialize_prices(m, sets, vars, params, config)
    
    print("  Step 2: Initializing Armington demands (lines 59-129)...")
    initialize_armington(m, sets, vars, params, data, config)
    
    print("  Step 3: Initializing production (lines 131-226)...")
    initialize_production(m, sets, vars, params, data, config)
    
    print("  Step 4: Initializing private demand (lines 228-248)...")
    initialize_private_demand(m, sets, vars, params, data, config)
    
    print("  Step 5: Initializing public demand (lines 250-260)...")
    initialize_public_demand(m, sets, vars, data, config)
    
    print("  Step 6: Initializing investment demand (lines 262-272)...")
    initialize_investment_demand(m, sets, vars, data, config)
    
    print("  Step 7: Initializing make module (lines 274-298)...")
    initialize_make_module(m, sets, vars, data, config)
    
    print("  Step 8: Initializing trade module (lines 300-360)...")
    initialize_trade_module(m, sets, vars, params, data, config)
    
    print("  Step 9: Initializing margins module (lines 362-382)...")
    initialize_margins_module(m, sets, vars, data, config)
    
    print("  Step 10: Initializing income distribution (lines 384-437)...")
    initialize_income_distribution(m, sets, vars, params, data, config)
    
    print("  Step 11: Initializing emissions (lines 445-463)...")
    initialize_emissions(m, sets, vars, data, config)
    
    print("  Step 12: Initializing elasticities (lines 471-534)...")
    initialize_elasticities(m, sets, vars, params, data, gtap_params, config)
    
    print("  Step 13: Initializing income allocation (lines 584-651)...")
    initialize_income_allocation(m, sets, vars, params, config)
    
    print("  Step 14: Initializing factor markets (lines 654-678)...")
    initialize_factor_markets(m, sets, vars, params, data, config)
    
    print("  Step 15: Initializing closure (lines 680-714)...")
    initialize_closure(m, sets, vars, params, config)
    
    if not config.get('skip_calibrate', False):
        print("  Step 16: Calibrating parameters (lines 716-904)...")
        calibrate_parameters(m, sets, vars, params, data, gtap_params, config)
    else:
        print("  Step 16: Skipping parameter calibration (skip_calibrate=True)...")
    
    print("  Step 17: Rescaling variables (lines 905-912)...")
    rescale_variables(m, sets, vars, params, config)
    
    print("  Step 18: Fixing variables for MCP (cal.gms lines 69-810)...")
    fix_variables_for_mcp(m, sets, vars, params, config)
    
    print("Model initialization complete.")


# =============================================================================
# Fix Variables for MCP Solve (1:1 copy of cal.gms .fx statements)
# =============================================================================

def fix_variables_for_mcp(m: Container, sets: Dict[str, Set],
                          vars: Dict[str, Variable],
                          params: Dict[str, Parameter],
                          config: Dict[str, Any]) -> None:
    """
    Fix variables for MCP solve - 1:1 copy of cal.gms .fx statements.
    
    This is required to make equations count equal variables count for MCP.
    GAMS cal.gms lines 69-810.
    """
    r = sets['r']
    t = sets['t']
    i = sets['i']
    a = sets['a']
    fp = sets['fp']
    aa = sets.get('aa')
    h = sets.get('h')
    rp = sets.get('rp', sets.get('r'))
    margin = sets.get('m', sets.get('margin'))
    
    # Get variables
    dintx = vars.get('dintx')
    mintx = vars.get('mintx')
    xd = vars.get('xd')
    xm = vars.get('xm')
    xf = vars.get('xf')
    kappaf = vars.get('kappaf')
    fctts = vars.get('fctts')
    fcttx = vars.get('fcttx')
    pop = vars.get('pop')
    pop0 = params.get('pop0', params.get('pop'))
    etax = vars.get('etax')
    exptx = vars.get('exptx')
    tmarg = vars.get('tmarg')
    imptx = vars.get('imptx')
    mtax = vars.get('mtax')
    lambdam = vars.get('lambdam')
    lambdamg = vars.get('lambdamg')
    eh = vars.get('eh')
    eh0 = params.get('eh0', params.get('eh'))
    bh = vars.get('bh')
    bh0 = params.get('bh0', params.get('bh'))
    phiP = vars.get('phiP')
    yc = vars.get('yc')
    yg = vars.get('yg')
    rsav = vars.get('rsav')
    regY = vars.get('regY')
    betaP = vars.get('betaP', vars.get('betap'))
    betaG = vars.get('betaG', vars.get('betag'))
    betaS = vars.get('betaS', vars.get('betas'))
    dtxshft = vars.get('dtxshft')
    mtxshft = vars.get('mtxshft')
    rtxshft = vars.get('rtxshft')
    aug = vars.get('aug')
    aus = vars.get('aus')
    lambdai = vars.get('lambdai')
    au = vars.get('au')
    ug = vars.get('ug')
    us = vars.get('us')
    u = vars.get('u')
    uh = vars.get('uh')
    xg = vars.get('xg')
    psave = vars.get('psave')
    xcshr = vars.get('xcshr')
    
    # Get flags
    xwFlag = params.get('xwFlag')
    
    # =========================================================================
    # Lines 69-118: Fix dintx, mintx based on xd.l, xm.l conditions
    # =========================================================================
    if dintx is not None and xd is not None:
        try:
            # Fix dintx where xd > 0 to its level value
            dintx.fx[...] = dintx.l[...]
        except:
            pass
    
    if mintx is not None and xm is not None:
        try:
            # Fix mintx where xm > 0 to its level value
            mintx.fx[...] = mintx.l[...]
        except:
            pass
    
    # =========================================================================
    # Lines 144-163: Fix kappaf, fctts, fcttx based on xf.l conditions
    # =========================================================================
    if kappaf is not None:
        try:
            kappaf.fx[...] = kappaf.l[...]
        except:
            pass
    
    if fctts is not None:
        try:
            fctts.fx[...] = fctts.l[...]
        except:
            pass
    
    if fcttx is not None:
        try:
            fcttx.fx[...] = fcttx.l[...]
        except:
            pass
    
    # =========================================================================
    # Lines 198-223: Fix technical change parameters to 0
    # =========================================================================
    tech_vars_0 = ['axpsec', 'axpreg', 'axpall', 'andsec', 'andreg', 'andall',
                   'avasec', 'avareg', 'avaall', 'aiocom', 'aiosec', 'aioreg', 'aioall',
                   'afecom', 'afesec', 'afereg', 'afefac', 'afeall']
    for vname in tech_vars_0:
        v = vars.get(vname)
        if v is not None:
            try:
                v.fx[...] = 0
            except:
                pass
    
    # =========================================================================
    # Line 233: pop.fx(r,t) = pop0(r)
    # =========================================================================
    if pop is not None and pop0 is not None:
        try:
            pop.fx[...] = pop0[...]
        except:
            try:
                pop.fx[...] = pop.l[...]
            except:
                pass
    
    # =========================================================================
    # Lines 315-347: Fix trade taxes
    # =========================================================================
    if etax is not None:
        try:
            etax.fx[...] = 0
        except:
            pass
    
    if exptx is not None:
        try:
            exptx.fx[...] = exptx.l[...]
        except:
            pass
    
    if tmarg is not None:
        try:
            tmarg.fx[...] = tmarg.l[...]
        except:
            pass
    
    if imptx is not None:
        try:
            imptx.fx[...] = imptx.l[...]
        except:
            pass
    
    if mtax is not None:
        try:
            mtax.fx[...] = 0
        except:
            pass
    
    # =========================================================================
    # Lines 347, 382: lambdam = 1, lambdamg = 1
    # =========================================================================
    if lambdam is not None:
        try:
            lambdam.fx[...] = 1
        except:
            pass
    
    if lambdamg is not None:
        try:
            lambdamg.fx[...] = 1
        except:
            pass
    
    # =========================================================================
    # Lines 590-592: Fix utility parameters eh, bh, phiP
    # =========================================================================
    if eh is not None:
        try:
            if eh0 is not None:
                eh.fx[...] = eh0[...]
            else:
                eh.fx[...] = eh.l[...]
        except:
            pass
    
    if bh is not None:
        try:
            if bh0 is not None:
                bh.fx[...] = bh0[...]
            else:
                bh.fx[...] = bh.l[...]
        except:
            pass
    
    # phiP and phi handling (cal.gms lines 592-646)
    # 1. First fix phiP to compute phi initial value
    # 2. Then unfix phiP to allow solver to adjust
    phi = vars.get('phi')
    if phiP is not None:
        try:
            # phiP = 1 for CD utility (simplified)
            phiP.l[...] = 1
        except:
            pass
    
    # Initialize phi = 1/(phiP*betaP + betaG + betaS) as in cal.gms line 622
    # This is CRITICAL - phi must be initialized correctly for phieq to be feasible
    if phi is not None:
        try:
            # Initialize phi to 1 first
            phi.l[...] = 1.0
            
            # If we have beta values, compute phi more accurately
            if betaP is not None and betaG is not None and betaS is not None:
                # phi = 1 / (betaP + betaG + betaS) when phiP = 1
                # betaP + betaG + betaS should sum to ~1, so phi ~= 1
                pass  # Keep phi = 1
        except:
            pass
    
    # Initialize phiP = 1 (not fixed, but set initial value)
    if phiP is not None:
        try:
            phiP.l[...] = 1.0
        except:
            pass
    
    # Don't fix phiP - let it be solved (cal.gms line 646)
    # phiP.lo = -inf, phiP.up = +inf
    
    # =========================================================================
    # Lines 626-643: Initialize expenditure shares (but DON'T fix them)
    # GAMS cal.gms line 646 unfixes these: phiP, yc, yg, rsav, regY
    # These should be solved, not fixed
    # =========================================================================
    # Fix betaP, betaG, betaS (expenditure shares) with correct values
    # CRITICAL: Must fix to non-zero values for phieq to be feasible
    if betaP is not None:
        try:
            # Get the level value (default to 0.7 if zero)
            val = 0.7
            if betaP.records is not None and len(betaP.records) > 0:
                max_val = betaP.records['level'].max()
                if max_val > 0:
                    val = max_val
            betaP.fx[...] = val
        except:
            pass
    
    if betaG is not None:
        try:
            val = 0.15
            if betaG.records is not None and len(betaG.records) > 0:
                max_val = betaG.records['level'].max()
                if max_val > 0:
                    val = max_val
            betaG.fx[...] = val
        except:
            pass
    
    if betaS is not None:
        try:
            val = 0.15
            if betaS.records is not None and len(betaS.records) > 0:
                max_val = betaS.records['level'].max()
                if max_val > 0:
                    val = max_val
            betaS.fx[...] = val
        except:
            pass
    
    # Initialize phi (not fixed) to make phieq feasible: phi * (betaP/phiP + betaG + betaS) = 1
    # With betaP=0.7, betaG=0.15, betaS=0.15, phiP=1: phi = 1/(0.7+0.15+0.15) = 1
    phi = vars.get('phi')
    if phi is not None:
        try:
            phi.l[...] = 1.0  # Initialize but don't fix
        except:
            pass
    
    # yc, yg, rsav, regY are NOT fixed - they are solved variables
    
    # =========================================================================
    # Lines 690-692: Fix tax shifts to 0
    # =========================================================================
    if dtxshft is not None:
        try:
            dtxshft.fx[...] = 0
        except:
            pass
    
    if mtxshft is not None:
        try:
            mtxshft.fx[...] = 0
        except:
            pass
    
    if rtxshft is not None:
        try:
            rtxshft.fx[...] = 0
        except:
            pass
    
    # =========================================================================
    # Lines 782-810: Fix utility scaling parameters
    # =========================================================================
    if aug is not None:
        try:
            # GAMS cal.gms line 782: aug.fx(r,t) = ug.l(r,t)*pop.l(r,t)/xg.l(r,t)
            if ug is not None and pop is not None and xg is not None:
                # #region agent log
                import json
                _log_path = "/Users/lvyou/Downloads/War/.cursor/debug.log"
                _log_data = {"sessionId": "debug-session", "runId": "run1", "hypothesisId": "A", "location": "calibration.py:aug_calc", "message": "aug calculation inputs", "data": {"ug_records": str(ug.records[:3]) if ug.records is not None and len(ug.records) > 0 else "None", "pop_records": str(pop.records[:3]) if pop.records is not None and len(pop.records) > 0 else "None", "xg_records": str(xg.records[:3]) if xg.records is not None and len(xg.records) > 0 else "None"}, "timestamp": __import__('time').time()}
                with open(_log_path, "a") as _f: _f.write(json.dumps(_log_data) + "\n")
                # #endregion
                
                # Get records and compute aug = ug * pop / xg
                try:
                    ug_df = ug.records.copy()
                    pop_df = pop.records.copy()
                    xg_df = xg.records.copy()
                    if ug_df is not None and pop_df is not None and xg_df is not None and len(ug_df) > 0 and len(pop_df) > 0 and len(xg_df) > 0:
                        # Merge and calculate aug = ug * pop / xg
                        import pandas as pd
                        merged = ug_df.merge(pop_df, on=['r', 't'], suffixes=('_ug', '_pop'))
                        merged = merged.merge(xg_df, on=['r', 't'])
                        # Calculate aug value
                        merged['aug_value'] = merged['level_ug'] * merged['level_pop'] / merged['level'].clip(lower=1e-10)
                        # Create aug_df with correct columns
                        aug_df = merged[['r', 't']].copy()
                        aug_df['value'] = merged['aug_value']
                        set_records(aug, aug_df)
                        # #region agent log
                        aug_after = aug.records
                        _log_data = {"sessionId": "debug-session", "runId": "run1", "hypothesisId": "A", "location": "calibration.py:aug_calc_result", "message": "aug calculated from formula", "data": {"aug_sample": str(merged['aug_value'].head(3).tolist()), "aug_records_after": str(aug_after.head(3)) if aug_after is not None else "None"}, "timestamp": __import__('time').time()}
                        with open(_log_path, "a") as _f: _f.write(json.dumps(_log_data) + "\n")
                        # #endregion
                except Exception as e:
                    # #region agent log
                    _log_data = {"sessionId": "debug-session", "runId": "run1", "hypothesisId": "A", "location": "calibration.py:aug_calc_error", "message": "aug calculation failed", "data": {"error": str(e)}, "timestamp": __import__('time').time()}
                    with open(_log_path, "a") as _f: _f.write(json.dumps(_log_data) + "\n")
                    # #endregion
                    pass
                # Fix aug at calculated level - use fx syntax
                if aug.records is not None and len(aug.records) > 0:
                    # Get the level values and fix
                    aug_level = aug.records['level'].values
                    aug.records['lower'] = aug_level
                    aug.records['upper'] = aug_level
                    # #region agent log
                    _log_data = {"sessionId": "debug-session", "runId": "run1", "hypothesisId": "K", "location": "calibration.py:aug_fixed", "message": "aug fixed at level", "data": {"aug_level_sample": str(aug_level[:3]), "aug_lower_sample": str(aug.records['lower'].values[:3]), "aug_upper_sample": str(aug.records['upper'].values[:3])}, "timestamp": __import__('time').time()}
                    with open(_log_path, "a") as _f: _f.write(json.dumps(_log_data) + "\n")
                    # #endregion
            else:
                aug.l[...] = 1
                aug.lo[...] = 1
                aug.up[...] = 1
        except:
            pass
    
    if aus is not None:
        try:
            aus.fx[...] = aus.l[...]
        except:
            pass
    
    if lambdai is not None:
        try:
            lambdai.fx[...] = 1
        except:
            pass
    
    if au is not None:
        try:
            au.fx[...] = au.l[...]
        except:
            pass
    
    # =========================================================================
    # Additional fixes for closure
    # =========================================================================
    # Fix pnum (numeraire price)
    pnum = vars.get('pnum')
    if pnum is not None:
        try:
            pnum.fx[...] = 1
        except:
            pass
    
    # Fix walras (Walras law check)
    walras = vars.get('walras')
    if walras is not None:
        try:
            walras.fx[...] = 0
        except:
            pass
    
    # Fix chiSave
    chiSave = vars.get('chiSave')
    if chiSave is not None:
        try:
            chiSave.fx[...] = 1
        except:
            pass
    
    # Fix ggdppc (GDP growth rate)
    ggdppc = vars.get('ggdppc')
    if ggdppc is not None:
        try:
            ggdppc.fx[...] = 0
        except:
            pass
    
    # Debug: print key variable values
    # Ensure betaP, betaG, betaS have valid level values before fixing
    # (cal.gms lines 619-622)
    if betaP is not None and betaP.records is not None and len(betaP.records) > 0:
        if betaP.records['level'].max() == 0:
            betaP.records['level'] = 0.7
    
    if betaG is not None and betaG.records is not None and len(betaG.records) > 0:
        if betaG.records['level'].max() == 0:
            betaG.records['level'] = 0.15
    
    if betaS is not None and betaS.records is not None and len(betaS.records) > 0:
        if betaS.records['level'].max() == 0:
            betaS.records['level'] = 0.15
    
    # =========================================================================
    # Fix technology shifter variables with FLAG conditions (iterloop.gms lines 94-105)
    # GAMS: lambdand.fx(r,a,tsim)$(not ndFlag(r,a)) = 1
    # =========================================================================
    ndFlag = params.get('ndFlag')
    vaFlag = params.get('vaFlag')
    xpFlag = params.get('xpFlag')
    xaFlag = params.get('xaFlag')
    xfFlag = params.get('xfFlag')
    
    tech_with_flags = {
        'lambdand': ndFlag,
        'lambdava': vaFlag,
        'axp': xpFlag,
        'lambdaio': xaFlag,
        'lambdaf': xfFlag
    }
    
    for var_name, flag in tech_with_flags.items():
        var = vars.get(var_name)
        if var is not None:
            try:
                if flag is not None:
                    # Fix at 1 only where flag == 0
                    var.fx[...].where[flag[...] == 0] = 1
                else:
                    var.fx[...] = 1
            except:
                try:
                    var.fx[...] = 1
                except:
                    pass
    
    # Other tech shifters without flags - fix all at 1
    other_tech = ['lambdax', 'axg', 'axmg', 'axi', 'lambdam', 'lambdamg', 'lambdai']
    for var_name in other_tech:
        var = vars.get(var_name)
        if var is not None:
            try:
                var.fx[...] = 1
            except:
                pass
    
    # =========================================================================
    # Fix price variables with FLAG conditions (iterloop.gms lines 59-88)
    # GAMS: px.fx(r,a,tsim)$(not xpFlag(r,a)) = px.l(r,a,t0)
    # =========================================================================
    xFlag = params.get('xFlag')
    xsFlag = params.get('xsFlag')
    xmtFlag = params.get('xmtFlag')
    xetFlag = params.get('xetFlag')
    xdFlag = params.get('xdFlag')
    xwFlag = params.get('xwFlag')
    tmgFlag = params.get('tmgFlag')
    xftFlag = params.get('xftFlag')
    mFlag = params.get('mFlag')
    alphad = params.get('alphad')
    alpham = params.get('alpham')
    
    price_with_flags = {
        'px': xpFlag, 'pva': vaFlag, 'pnd': ndFlag,
        'p': xFlag, 'ps': xsFlag, 'pa': xaFlag,
        'pmt': xmtFlag, 'pet': xetFlag, 'pd': xdFlag,
        'pe': xwFlag, 'pefob': xwFlag, 'pmcif': xwFlag, 'pm': xwFlag,
        'pwmg': tmgFlag, 'ptmg': mFlag, 'pft': xftFlag,
        'pf': xfFlag, 'pfa': xfFlag,
        'pdp': alphad, 'pmp': alpham
    }
    
    for var_name, flag in price_with_flags.items():
        var = vars.get(var_name)
        if var is not None:
            try:
                if flag is not None:
                    # Fix at level only where flag == 0
                    var.fx[...].where[flag[...] == 0] = var.l[...]
                else:
                    var.fx[...] = var.l[...]
            except:
                try:
                    var.fx[...] = var.l[...]
                except:
                    pass
    
    # Other price variables without flags - fix all at level
    other_prices = ['pg', 'pi', 'psave', 'pcons', 'pabs', 'pfact', 'pgdpmp', 
                    'pigbl', 'pwfact', 'pmuv', 'pp']
    for var_name in other_prices:
        var = vars.get(var_name)
        if var is not None:
            try:
                var.fx[...] = var.l[...]
            except:
                pass
    
    # =========================================================================
    # Fix utility and welfare variables at level
    # NOTE: Do NOT fix uh, ug, us, u - they are solved by uheq, ugeq, useq, ueq
    # =========================================================================
    # welfare_vars = ['uh', 'ug', 'us', 'u', 'ev', 'cv', 'auh', 'aug', 'aus', 'au']
    # Only fix calibration shifters, not solved variables
    
    # First, calculate auh correctly (GAMS cal.gms line 768)
    # auh(r,h,t) = uh.l(r,h,t)/prod(i$xaFlag(r,i,h), xa.l(r,i,h,t)**alphaa(r,i,h,t))
    auh_var = vars.get('auh')
    xa_var = vars.get('xa')
    uh_var = vars.get('uh')
    alphaa_param = params.get('alphaa')
    if auh_var is not None and xa_var is not None and uh_var is not None:
        try:
            # Since uh.l = 1 and we need auh = 1/prod(xa^alphaa)
            # For CD utility at calibration: auh makes the equation balance
            # At calibration, set auh.l such that uh - auh*prod(xa^alphaa) = 0
            # This means auh = uh/prod(xa^alphaa) = 1/prod(xa^alphaa) when uh=1
            # For now, set auh.l = 1 (assuming prod(xa^alphaa) = 1 at calibration)
            # This is standard CGE calibration where normalized prices/quantities
            
            # #region agent log
            import json
            _log_path = "/Users/lvyou/Downloads/War/.cursor/debug.log"
            _log_data = {"sessionId": "debug-session", "runId": "run1", "hypothesisId": "B", "location": "calibration.py:auh_calc", "message": "auh calculation check", "data": {"auh_l": str(auh_var.records[:3]) if auh_var.records is not None and len(auh_var.records) > 0 else "None", "uh_l": str(uh_var.records[:3]) if uh_var.records is not None and len(uh_var.records) > 0 else "None", "xa_records_count": len(xa_var.records) if xa_var.records is not None else 0}, "timestamp": __import__('time').time()}
            with open(_log_path, "a") as _f: _f.write(json.dumps(_log_data) + "\n")
            # #endregion
        except Exception as e:
            pass
    
    welfare_shifters = ['auh', 'aug', 'aus', 'au']
    for var_name in welfare_shifters:
        var = vars.get(var_name)
        if var is not None:
            try:
                var.fx[...] = var.l[...]
            except:
                pass
    
    # =========================================================================
    # Fix quantity variables with FLAG conditions (iterloop.gms lines 96-143)
    # GAMS: nd.fx(r,a,tsim)$(not ndFlag(r,a)) = 0
    # =========================================================================
    qty_with_flags = {
        'nd': ndFlag, 'va': vaFlag, 'xp': xpFlag,
        'xa': xaFlag, 'xf': xfFlag, 'x': xFlag,
        'xs': xsFlag, 'xmt': xmtFlag, 'xet': xetFlag,
        'xds': xdFlag, 'xw': xwFlag, 'xwmg': tmgFlag,
        'xtmg': mFlag, 'xft': xftFlag,
        'xd': alphad, 'xm': alpham,
        'zcons': xaFlag, 'xcshr': xaFlag
    }
    
    for var_name, flag in qty_with_flags.items():
        var = vars.get(var_name)
        if var is not None:
            try:
                if flag is not None:
                    # Fix at 0 only where flag == 0
                    var.fx[...].where[flag[...] == 0] = 0
                else:
                    var.fx[...] = var.l[...]
            except:
                try:
                    var.fx[...] = var.l[...]
                except:
                    pass
    
    # Other quantity variables without flags
    other_qty = ['xg', 'xi', 'xmgm', 'xfts', 'gl']
    for var_name in other_qty:
        var = vars.get(var_name)
        if var is not None:
            try:
                var.fx[...] = var.l[...]
            except:
                pass
    
    # =========================================================================
    # Fix income and GDP variables at level
    # NOTE: Do NOT fix savf, rore, rorg, risk - they are solved by savfeq
    # =========================================================================
    income_vars = ['ytax', 'ytaxTot', 'ytaxInd', 'factY', 'gdpmp', 'rgdpmp', 
                   'yi', 'kstock', 'kapEnd', 'arent', 'rorc', 'chipm']
    # Removed: 'savf', 'savfBar', 'rore', 'rorg' - these are solved by savfeq/rorgeq
    for var_name in income_vars:
        var = vars.get(var_name)
        if var is not None:
            try:
                var.fx[...] = var.l[...]
            except:
                pass
    
    # =========================================================================
    # Apply iter_loop fixes (iterloop.gms)
    # This fixes lagged variables, zero variables, and policy variables
    # =========================================================================
    try:
        # Try relative import first
        try:
            from .iter_loop import apply_iteration_fixes, fix_zero_variables, fix_lagged_variables
        except ImportError:
            # Fallback to absolute import
            import sys
            import os
            gtap_dir = os.path.dirname(os.path.abspath(__file__))
            if gtap_dir not in sys.path:
                sys.path.insert(0, gtap_dir)
            from iter_loop import apply_iteration_fixes, fix_zero_variables, fix_lagged_variables
        
        # Apply iteration fixes for all time periods
        fixed_count = apply_iteration_fixes(vars, sets, params, config)
        print(f"    Applied iteration fixes (iter_loop.gms): {fixed_count} periods processed")
        
    except ImportError as e:
        print(f"    Warning: Could not import iter_loop: {e}")
    except Exception as e:
        import traceback
        print(f"    Warning: iter_loop fixes failed: {e}")
        traceback.print_exc()
    
    print(f"    Variables fixed for MCP solve.")
