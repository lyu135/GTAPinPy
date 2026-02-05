"""
GTAP Model Parameters Creation - 1:1 Copy from model.gms

This module creates all GTAP model parameters with correct domains.
Based on model.gms lines 248-346.

All time-varying parameters include domain [t].
All agent-specific parameters include domain [aa] where applicable.
"""

from typing import Dict, Any, Optional
from gamspy import Container, Set, Parameter


def get_or_create_param(m: Container, params: dict, name: str, domain: list,
                        description: str = "", default_value=None) -> Parameter:
    """
    Get existing parameter from container or create a new one.
    """
    # Check if already in params dict
    if name in params:
        return params[name]
    
    # Check if symbol already exists in container using getSymbols
    try:
        existing = m[name]
        if existing is not None and isinstance(existing, Parameter):
            params[name] = existing
            return existing
    except (KeyError, Exception):
        pass  # Symbol doesn't exist, create it
    
    # Create new parameter
    try:
        p = Parameter(m, name, domain=domain, description=description)
        if default_value is not None and domain:
            try:
                p[tuple(domain)] = default_value
            except:
                pass  # Skip if assignment fails
        params[name] = p
        return p
    except ValueError as e:
        # Parameter already exists with different domain - try to get it
        if "Cannot overwrite" in str(e):
            try:
                existing = m[name]
                params[name] = existing
                return existing
            except:
                pass
        raise


def create_model_parameters(m: Container, sets: Dict[str, Set],
                           config: Dict[str, Any] = None) -> Dict[str, Parameter]:
    """
    Create all GTAP model parameters with correct domains.
    
    This is a 1:1 copy from GAMS model.gms lines 248-346.
    """
    # Get set references
    r = sets['r']
    a = sets['a']
    i = sets['i']
    j = sets.get('j', i)
    aa = sets['aa']
    fp = sets['fp']
    fm = sets.get('fm', fp)
    fnm = sets.get('fnm')
    rp = sets['rp']
    t = sets['t']
    h = sets.get('h')
    gov = sets.get('gov')
    inv = sets.get('inv')
    margin = sets.get('m')
    l_set = sets.get('l')
    
    params = {}
    
    # Shorthand
    def P(name, domain, desc, default=None):
        return get_or_create_param(m, params, name, domain, desc, default)
    
    # =========================================================================
    # Scale Parameters (model.gms line 249)
    # =========================================================================
    
    xscale = P("xscale", [r, aa], "Scale factor for IO columns", 1.0)
    params['xScale'] = xscale  # Alias
    
    # =========================================================================
    # Production Parameters (model.gms lines 250-258)
    # =========================================================================
    
    # ND and VA bundle share parameters - WITH time dimension
    and_ = P("and_", [r, a, t], "ND bundle share parameter", 0.5)
    params['and'] = and_
    
    ava = P("ava", [r, a, t], "VA bundle share parameter", 0.5)
    
    # Top CES elasticity (no time dimension) - may already exist from get_data
    P("sigmap", [r, a], "CES elasticity between ND and VA", 0.5)
    
    # IO coefficients - WITH time dimension [r,i,a,t]
    P("io", [r, i, a, t], "Input output coefficient wrt ND", 0.1)
    
    # ND CES elasticity (no time dimension)
    P("sigmand", [r, a], "CES elasticity across intermediate demand", 0.5)
    
    # Factor shares - WITH time dimension [r,fp,a,t]
    P("af", [r, fp, a, t], "Factor shares wrt VA", 0.2)
    
    # VA CES elasticity (no time dimension)
    P("sigmav", [r, a], "CES elasticity across factors", 1.0)
    
    # =========================================================================
    # Make Module Parameters (model.gms lines 260-264)
    # =========================================================================
    
    P("gx", [r, a, i, t], "CET share parameter for commodity supply", 1.0)
    P("omegas", [r, a], "CET elasticity for commodity supply")  # inf default
    P("ax", [r, a, i, t], "CES share parameter for commodity demand", 1.0)
    P("sigmas", [r, i], "CES elasticity for commodity demand")  # inf default
    
    # =========================================================================
    # Utility Parameters (model.gms lines 266-271)
    # NOTE: auh, axg, axi are VARIABLES in GAMS, created in model.py
    # =========================================================================
    
    P("sigmag", [r], "CES elasticity in government expenditures", 1.0)
    P("sigmai", [r], "CES elasticity in investment", 1.0)
    
    # =========================================================================
    # Armington Parameters (model.gms lines 273-280)
    # =========================================================================
    
    P("alphaa", [r, i, aa, t], "Armington demand shift parameter", 0.1)
    P("alphad", [r, i, aa, t], "Armington demand domestic shift parameter", 0.5)
    P("alpham", [r, i, aa, t], "Armington demand import shift parameter", 0.5)
    P("sigmam", [r, i, aa], "Top level Armington elasticity", 4.0)
    
    # =========================================================================
    # Trade Parameters (model.gms lines 278-287)
    # =========================================================================
    
    P("amw", [r, i, rp, t], "Import share parameters by region of origin", 0.1)
    P("sigmaw", [r, i], "Second level Armington elasticity", 8.0)
    P("chipm", [r, i, rp], "Import price normalization factor", 1.0)
    P("gd", [r, i, t], "Domestic CET share parameter", 0.7)
    P("ge", [r, i, t], "Export CET share parameter", 0.3)
    P("omegax", [r, i], "Top level CET elasticity")  # inf default
    P("gw", [r, i, rp, t], "Export share parameters by region of destination", 0.1)
    P("omegaw", [r, i], "Second level CET elasticity")  # inf default
    
    # =========================================================================
    # Margin Parameters (model.gms lines 288-289)
    # =========================================================================
    
    if margin is not None:
        P("amgm", [margin, r, i, rp], "Share parameter for demand for TT services by mode", 0.5)
    
    # =========================================================================
    # Factor Market Parameters (model.gms lines 290-295)
    # =========================================================================
    
    P("aft", [r, fp, t], "Aggregate factor supply shifter", 1.0)
    P("etaf", [r, fp], "Aggregate factor supply elasticity", 0.0)
    P("gf", [r, fp, a, t], "Sector supply share/shift parameter", 0.2)
    P("omegaf", [r, fp], "CET elasticity of factor supply across sectors")  # inf default
    P("etaff", [r, fp, a], "Sector specific factor supply elasticity", 0.0)
    
    # =========================================================================
    # Investment/Savings Parameters (model.gms lines 297-301)
    # =========================================================================
    
    P("RoRflex", [r, t], "Flexibility of expected net ROR", 0.5)
    params['RoRFlex'] = params.get('RoRflex')
    
    P("fdepr", [r, t], "Fiscal depreciation rate", 0.05)
    P("depr", [r, t], "Physical depreciation rate", 0.05)
    P("risk", [r, t], "Regional risk factor", 1.0)
    P("krat", [r, t], "Ratio of normalized capital stock", 1.0)
    
    # =========================================================================
    # Margin Mode Parameters (model.gms lines 303-304)
    # =========================================================================
    
    if margin is not None:
        P("sigmamg", [margin], "TT elasticity across suppliers", 1.0)
        P("axmg", [margin, t], "TT shift parameter", 1.0)
    
    # =========================================================================
    # Savings/Investment Parameters (model.gms lines 306-310)
    # =========================================================================
    
    P("savfBar", [r, t], "Exogenous real foreign savings flow", 0.0)
    P("ggdppcT", [r, t], "Exogenous rate of growth of per capita GDP", 0.0)
    P("invwgt", [r, t], "Regional share of global investment", 0.1)
    P("savwgt", [r, t], "Regional share of global savings", 0.1)
    
    # =========================================================================
    # Technical Change Parameters (model.gms lines 312-313)
    # =========================================================================
    
    if l_set is not None:
        P("piadd", [r, l_set, a, t], "Labor productivity additive sectoral shifter", 0.0)
        P("pimlt", [r, l_set, a, t], "Labor productivity multiplicative sectoral shifter", 1.0)
    
    # =========================================================================
    # Tax Parameters (model.gms lines 315-316)
    # =========================================================================
    
    P("dintx0", [r, i, aa], "Base year indirect tax on domestic consumption", 0.0)
    P("mintx0", [r, i, aa], "Base year indirect tax on imported consumption", 0.0)
    
    # =========================================================================
    # CDE Parameters (for consumer demand)
    # =========================================================================
    
    P("eh0", [r, i], "CDE expansion parameter (base)", 1.0)
    P("bh0", [r, i], "CDE substitution parameter (base)", 1.0)
    
    # =========================================================================
    # NOTE: betaP, betaG, betaS, phiP, aug, aus, au are VARIABLES in GAMS
    # They are created in model.py, not here as parameters
    # =========================================================================
    
    # =========================================================================
    # NOTE: lambdai, lambdam, lambdamg are VARIABLES in GAMS
    # They are created in model.py, not here as parameters
    # =========================================================================
    
    # =========================================================================
    # Flag Parameters (model.gms lines 323-346)
    # =========================================================================
    
    P("ndFlag", [r, a], "ND flags", 1)
    P("vaFlag", [r, a], "VA flags", 1)
    P("xpFlag", [r, a], "XP flags", 1)
    P("xsFlag", [r, i], "XS flags", 1)
    P("xFlag", [r, a, i], "X flags", 1)
    P("xaFlag", [r, i, aa], "XA flags", 1)
    P("xfFlag", [r, fp, a], "XF flags", 1)
    P("xftFlag", [r, fp], "XFT flags", 1)
    P("xdFlag", [r, i], "XD flags", 1)
    P("xmtFlag", [r, i], "XMT flags", 1)
    P("xetFlag", [r, i], "XET flags", 1)
    P("xwFlag", [r, i, rp], "XW flag", 1)
    P("tmgFlag", [r, i, rp], "TT flag", 1)
    
    if margin is not None:
        P("mFlag", [margin], "Margin flags", 1)
    
    P("intxFlag", [r, i, aa], "Set to 1 for endogenous indirect sales tax", 1)
    P("afeFlag", [r, fp], "Factor or Hicks neutral tech change", 0)
    
    # =========================================================================
    # NOTE: The following are VARIABLES in GAMS (model.gms Variables section):
    # pop, kstock, fctts, fcttx, kappaf, etax, mtax, tmarg
    # They are created in model.py, not here as parameters
    # =========================================================================
    
    # =========================================================================
    # NOTE: lambdaio, lambdaf, lambdand, lambdava are VARIABLES in GAMS
    # They are created in model.py, not here as parameters
    # =========================================================================
    
    return params
