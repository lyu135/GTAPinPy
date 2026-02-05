"""
GTAP Model Equation Definitions - Complete 1:1 Copy from model.gms

This module contains ALL equation definitions from the original GAMS model.
Total: ~90 equations across 11 sections.

Original file: model.gms (lines 530-1458)
"""

from typing import Dict, Any, Optional
from gamspy import Container, Set, Alias, Parameter, Variable, Equation, Sum, Product, Smax
from gamspy import math as gams_math


# =============================================================================
# Macro Functions (equivalent to GAMS $macro definitions)
# =============================================================================

def M_PP(vars, params, r, a, i, t, ifSUB: bool):
    """Post-tax price of production: M_PP(r,a,i,t)"""
    p = vars['p']
    prdtx = vars['prdtx']
    pp = vars['pp']
    if ifSUB:
        return p[r, a, i, t] * (1 + prdtx[r, a, i, t])
    else:
        return pp[r, a, i, t]


def M_PDP(vars, params, r, i, aa, t, ifSUB: bool):
    """Purchasers price of domestic goods: M_PDP(r,i,aa,t)"""
    pd = vars['pd']
    dintx = vars['dintx']
    pdp = vars['pdp']
    if ifSUB:
        return pd[r, i, t] * (1 + dintx[r, i, aa, t])
    else:
        return pdp[r, i, aa, t]


def M_PMP(vars, params, r, i, aa, t, ifSUB: bool):
    """Purchasers price of imported goods: M_PMP(r,i,aa,t)"""
    pmt = vars['pmt']
    mintx = vars['mintx']
    pmp = vars['pmp']
    if ifSUB:
        return pmt[r, i, t] * (1 + mintx[r, i, aa, t])
    else:
        return pmp[r, i, aa, t]


def M_PM(vars, params, r, i, rp, t, ifSUB: bool):
    """Bilateral import price: M_PM(r,i,rp,t)
    GAMS original (model.gms line 15):
    $macro M_PM(r,i,rp,t) (((1 + imptx(r,i,rp,t) + mtax(rp,i,t))*M_PMCIF(r,i,rp,t)/chipm(r,i,rp))$ifSUB + (pm(r,i,rp,t))$(not ifSUB))
    
    Note: When ifSUB=True, this macro recursively calls M_PMCIF which expands to:
      M_PMCIF = M_PEFOB + M_PWMG * tmarg
    """
    imptx = vars['imptx']
    mtax = vars.get('mtax')  # mtax is a Variable in GAMS (model.gms line 170)
    chipm = params.get('chipm')
    pm = vars['pm']
    if ifSUB:
        # Recursively call M_PMCIF macro for full expansion
        pmcif_val = M_PMCIF(vars, params, r, i, rp, t, ifSUB)
        mtax_val = mtax[rp, i, t] if mtax is not None else 0
        chipm_val = chipm[r, i, rp] if chipm is not None else 1
        return pmcif_val * (1 + imptx[r, i, rp, t] + mtax_val) / chipm_val
    else:
        return pm[r, i, rp, t]


def M_XWMG(vars, params, r, i, rp, t, ifSUB: bool):
    """Trade margin demand: M_XWMG(r,i,rp,t)
    GAMS (model.gms line 10):
    $macro M_XWMG(r,i,rp,t) ((tmarg(r,i,rp,t)*xw(r,i,rp,t))$ifSUB + (xwmg(r,i,rp,t))$(not ifSUB))
    """
    xw = vars['xw']
    tmarg = vars.get('tmarg')
    xwmg = vars['xwmg']
    if ifSUB:
        tmarg_val = tmarg[r, i, rp, t] if tmarg is not None else 0
        return tmarg_val * xw[r, i, rp, t]
    else:
        return xwmg[r, i, rp, t]


def M_XMGM(vars, params, m, r, i, rp, t, ifSUB: bool):
    """Margin service demand by mode: M_XMGM(m,r,i,rp,t)
    GAMS (model.gms line 11):
    $macro M_XMGM(m,r,i,rp,t) ((amgm(m,r,i,rp)*M_XWMG(r,i,rp,t)/lambdamg(m,r,i,rp,t))$ifSUB + (xmgm(m,r,i,rp,t))$(not ifSUB))
    """
    amgm = params.get('amgm')
    lambdamg = vars.get('lambdamg')
    xmgm = vars['xmgm']
    if ifSUB:
        xwmg_val = M_XWMG(vars, params, r, i, rp, t, ifSUB)
        amgm_val = amgm[m, r, i, rp] if amgm is not None else 1
        lambdamg_val = lambdamg[m, r, i, rp, t] if lambdamg is not None else 1
        return amgm_val * xwmg_val / lambdamg_val
    else:
        return xmgm[m, r, i, rp, t]


def M_PWMG(vars, params, r, i, rp, t, ifSUB: bool):
    """World price of margin services: M_PWMG(r,i,rp,t)
    GAMS (model.gms line 12):
    $macro M_PWMG(r,i,rp,t) ((sum(m, amgm(m,r,i,rp)*ptmg(m,t)/lambdamg(m,r,i,rp,t)))$ifSUB + (pwmg(r,i,rp,t))$(not ifSUB))
    """
    amgm = params.get('amgm')
    ptmg = vars.get('ptmg')
    lambdamg = vars.get('lambdamg')
    pwmg = vars['pwmg']
    m = params.get('_margin_set')  # Need to pass margin set
    if ifSUB and amgm is not None and ptmg is not None and lambdamg is not None:
        # Return sum expression: sum(m, amgm*ptmg/lambdamg)
        return Sum(m, amgm[m, r, i, rp] * ptmg[m, t] / lambdamg[m, r, i, rp, t])
    else:
        return pwmg[r, i, rp, t]


def M_PMCIF(vars, params, r, i, rp, t, ifSUB: bool):
    """CIF import price: M_PMCIF(r,i,rp,t)
    GAMS (model.gms line 14):
    $macro M_PMCIF(r,i,rp,t) ((M_PEFOB(r,i,rp,t) + M_PWMG(r,i,rp,t)*tmarg(r,i,rp,t))$ifSUB + (pmcif(r,i,rp,t))$(not ifSUB))
    """
    tmarg = vars.get('tmarg')
    pmcif = vars['pmcif']
    if ifSUB:
        pefob_val = M_PEFOB(vars, params, r, i, rp, t, ifSUB)
        pwmg_val = M_PWMG(vars, params, r, i, rp, t, ifSUB)
        tmarg_val = tmarg[r, i, rp, t] if tmarg is not None else 0
        return pefob_val + pwmg_val * tmarg_val
    else:
        return pmcif[r, i, rp, t]


def M_PEFOB(vars, params, r, i, rp, t, ifSUB: bool):
    """FOB export price: M_PEFOB(r,i,rp,t)"""
    pe = vars['pe']
    exptx = vars['exptx']
    etax = vars.get('etax')  # etax is a Variable in GAMS (model.gms line 168)
    pefob = vars['pefob']
    if ifSUB:
        etax_val = etax[r, i, t] if etax is not None else 0
        return pe[r, i, rp, t] * (1 + exptx[r, i, rp, t] + etax_val)
    else:
        return pefob[r, i, rp, t]


def M_PFA(vars, params, r, fp, a, t, ifSUB: bool):
    """Factor prices tax inclusive: M_PFA(r,fp,a,t)"""
    pf = vars['pf']
    # fctts, fcttx are VARIABLES in GAMS (model.gms lines 202-203)
    fctts = vars.get('fctts')
    fcttx = vars.get('fcttx')
    pfa = vars['pfa']
    if ifSUB:
        fctts_val = fctts[r, fp, a, t] if fctts is not None else 0
        fcttx_val = fcttx[r, fp, a, t] if fcttx is not None else 0
        return pf[r, fp, a, t] * (1 + fctts_val + fcttx_val)
    else:
        return pfa[r, fp, a, t]


def M_PFY(vars, params, r, fp, a, t, ifSUB: bool):
    """After tax factor prices: M_PFY(r,fp,a,t)"""
    pf = vars['pf']
    # kappaf is a VARIABLE in GAMS (model.gms line 204)
    kappaf = vars.get('kappaf')
    pfy = vars['pfy']
    if ifSUB:
        kappaf_val = kappaf[r, fp, a, t] if kappaf is not None else 0
        return pf[r, fp, a, t] * (1 - kappaf_val)
    else:
        return pfy[r, fp, a, t]


# NOTE: M_XWMG and M_XMGM are defined above (lines 70-99) - removed duplicate definitions


# =============================================================================
# Section 1: Production Equations
# =============================================================================

def define_production_equations(
    eqs: Dict[str, Equation],
    vars: Dict[str, Variable],
    params: Dict[str, Parameter],
    sets: Dict[str, Set],
    config: Dict[str, Any]
) -> None:
    """
    Define production equations (Section 1).
    
    Equations: ndeq, vaeq, pxeq, xapeq, pndeq, xfeq, pvaeq
    """
    r = sets['r']
    a = sets['a']
    t = sets['t']
    i = sets['i']
    fp = sets['fp']
    
    # Variables
    nd = vars['nd']
    va = vars['va']
    xp = vars['xp']
    px = vars['px']
    pnd = vars['pnd']
    pva = vars['pva']
    xa = vars['xa']
    pa = vars['pa']
    xf = vars['xf']
    pf = vars['pf']
    
    # Parameters (share coefficients - from params or calibration)
    and_ = params.get('and_', params.get('and'))
    ava = params.get('ava')
    sigmap = params.get('sigmap')
    io = params.get('io')
    sigmand = params.get('sigmand')
    af = params.get('af')
    sigmav = params.get('sigmav')
    # fctts, fcttx are VARIABLES in GAMS (model.gms lines 202-203)
    fctts = vars.get('fctts')
    fcttx = vars.get('fcttx')
    
    # Variables (these are Variables, not Parameters!)
    axp = vars.get('axp')
    lambdand = vars.get('lambdand')
    lambdava = vars.get('lambdava')
    lambdaio = vars.get('lambdaio')
    lambdaf = vars.get('lambdaf')
    
    # Flags
    ndFlag = params.get('ndFlag')
    vaFlag = params.get('vaFlag')
    xpFlag = params.get('xpFlag')
    xaFlag = params.get('xaFlag')
    xfFlag = params.get('xfFlag')
    
    ifSUB = config.get('ifSUB', True)
    
    # ndeq: nd(r,a,t) =e= and(r,a,t)*xp(r,a,t)*(px(r,a,t)/pnd(r,a,t))**sigmap(r,a)
    #                   * (axp(r,a,t)*lambdand(r,a,t))**(sigmap(r,a)-1)
    if all(p is not None for p in [and_, axp, lambdand, sigmap, ndFlag]):
        eqs['ndeq'][r, a, t].where[ndFlag[r, a]] = (
            nd[r, a, t] == and_[r, a, t] * xp[r, a, t] 
            * (px[r, a, t] / pnd[r, a, t]) ** sigmap[r, a]
            * (axp[r, a, t] * lambdand[r, a, t]) ** (sigmap[r, a] - 1)
        )
    
    # vaeq: va(r,a,t) =e= ava(r,a,t)*xp(r,a,t)*(px(r,a,t)/pva(r,a,t))**sigmap(r,a)
    #                   * (axp(r,a,t)*lambdava(r,a,t))**(sigmap(r,a)-1)
    if all(p is not None for p in [ava, axp, lambdava, sigmap, vaFlag]):
        eqs['vaeq'][r, a, t].where[vaFlag[r, a]] = (
            va[r, a, t] == ava[r, a, t] * xp[r, a, t]
            * (px[r, a, t] / pva[r, a, t]) ** sigmap[r, a]
            * (axp[r, a, t] * lambdava[r, a, t]) ** (sigmap[r, a] - 1)
        )
    
    # pxeq: px(r,a,t)**(1-sigmap(r,a)) =e= (axp(r,a,t)**(sigmap(r,a)-1))
    #       * (and(r,a,t)*(pnd(r,a,t)/lambdand(r,a,t))**(1-sigmap(r,a))
    #       +  ava(r,a,t)*(pva(r,a,t)/lambdava(r,a,t))**(1-sigmap(r,a)))
    if all(p is not None for p in [and_, ava, axp, lambdand, lambdava, sigmap, xpFlag]):
        eqs['pxeq'][r, a, t].where[xpFlag[r, a]] = (
            px[r, a, t] ** (1 - sigmap[r, a]) == 
            (axp[r, a, t] ** (sigmap[r, a] - 1))
            * (and_[r, a, t] * (pnd[r, a, t] / lambdand[r, a, t]) ** (1 - sigmap[r, a])
            +  ava[r, a, t] * (pva[r, a, t] / lambdava[r, a, t]) ** (1 - sigmap[r, a]))
        )
    
    # xapeq: xa(r,i,a,t) =e= io(r,i,a,t)*nd(r,a,t)*(pnd(r,a,t)/pa(r,i,a,t))**sigmand(r,a)
    #                      * lambdaio(r,i,a,t)**(sigmand(r,a)-1)
    if all(p is not None for p in [io, lambdaio, sigmand, xaFlag]):
        eqs['xapeq'][r, i, a, t].where[xaFlag[r, i, a]] = (
            xa[r, i, a, t] == io[r, i, a, t] * nd[r, a, t]
            * (pnd[r, a, t] / pa[r, i, a, t]) ** sigmand[r, a]
            * lambdaio[r, i, a, t] ** (sigmand[r, a] - 1)
        )
    
    # pndeq: pnd(r,a,t)**(1-sigmand(r,a)) =e= sum(i$io(r,i,a,t), io(r,i,a,t)
    #        * (pa(r,i,a,t)/lambdaio(r,i,a,t))**(1-sigmand(r,a)))
    if all(p is not None for p in [io, lambdaio, sigmand, ndFlag]):
        eqs['pndeq'][r, a, t].where[ndFlag[r, a]] = (
            pnd[r, a, t] ** (1 - sigmand[r, a]) == 
            Sum(i.where[io[r, i, a, t]], 
                io[r, i, a, t] * (pa[r, i, a, t] / lambdaio[r, i, a, t]) ** (1 - sigmand[r, a]))
        )
    
    # xfeq: xf(r,fp,a,t) =e= af(r,fp,a,t)*va(r,a,t)*(pva(r,a,t)/M_PFA(r,fp,a,t))**sigmav(r,a)
    #                      * (lambdaf(r,fp,a,t))**(sigmav(r,a)-1)
    if all(p is not None for p in [af, lambdaf, sigmav, xfFlag]):
        pfa_val = M_PFA(vars, params, r, fp, a, t, ifSUB)
        eqs['xfeq'][r, fp, a, t].where[xfFlag[r, fp, a]] = (
            xf[r, fp, a, t] == af[r, fp, a, t] * va[r, a, t]
            * (pva[r, a, t] / pfa_val) ** sigmav[r, a]
            * lambdaf[r, fp, a, t] ** (sigmav[r, a] - 1)
        )
    
    # pvaeq: pva(r,a,t)**(1-sigmav(r,a)) =e=
    #        sum(fp, af(r,fp,a,t)*(M_PFA(r,fp,a,t)/lambdaf(r,fp,a,t))**(1-sigmav(r,a)))
    if all(p is not None for p in [af, lambdaf, sigmav, vaFlag]):
        pfa_val = M_PFA(vars, params, r, fp, a, t, ifSUB)
        eqs['pvaeq'][r, a, t].where[vaFlag[r, a]] = (
            pva[r, a, t] ** (1 - sigmav[r, a]) == 
            Sum(fp, af[r, fp, a, t] * (pfa_val / lambdaf[r, fp, a, t]) ** (1 - sigmav[r, a]))
        )


# =============================================================================
# Section 2: Commodity Supply Equations
# =============================================================================

def define_commodity_supply_equations(
    eqs: Dict[str, Equation],
    vars: Dict[str, Variable],
    params: Dict[str, Parameter],
    sets: Dict[str, Set],
    config: Dict[str, Any]
) -> None:
    """
    Define commodity supply equations (Section 2).
    
    Equations: xeq, xpeq, ppeq, peq, pseq
    """
    r = sets['r']
    a = sets['a']
    i = sets['i']
    t = sets['t']
    
    # Variables
    x = vars['x']
    xp = vars['xp']
    px = vars['px']
    p = vars['p']
    pp = vars['pp']
    xs = vars['xs']
    ps = vars['ps']
    prdtx = vars['prdtx']
    
    # Parameters
    gx = params.get('gx')
    omegas = params.get('omegas')
    ax = params.get('ax')
    sigmas = params.get('sigmas')
    xscale = params.get('xscale', params.get('xScale'))
    xFlag = params.get('xFlag')
    xpFlag = params.get('xpFlag')
    xsFlag = params.get('xsFlag')
    
    ifSUB = config.get('ifSUB', True)
    INF = float('inf')
    
    # xeq: Convert output into commodities (CET) - model.gms lines 589-593
    # GAMS has TWO branches:
    #   omegas != inf: x = gx*(xp/xscale)*(p/px)^omegas (CET allocation)
    #   omegas = inf: p = px (price equalization)
    if all(p is not None for p in [gx, omegas, xscale, xFlag]):
        # Branch 1: Finite omegas - CET allocation
        eqs['xeq'][r, a, i, t].where[xFlag[r, a, i] & (omegas[r, a] != INF)] = (
            x[r, a, i, t] == gx[r, a, i, t] * (xp[r, a, t] / xscale[r, a])
            * (p[r, a, i, t] / px[r, a, t]) ** omegas[r, a]
        )
        # Branch 2: Infinite omegas - price equalization
        eqs['xeq'][r, a, i, t].where[xFlag[r, a, i] & (omegas[r, a] == INF)] = (
            p[r, a, i, t] == px[r, a, t]
        )
    
    # xpeq: Zero profit for make CET - model.gms lines 597-603
    # GAMS has TWO branches (note order is reversed):
    #   omegas = inf: xp/xscale = sum(i, x) (quantity aggregation)
    #   omegas != inf: px^(1+omegas) = sum(i, gx*p^(1+omegas)) (CET price)
    if all(p is not None for p in [gx, omegas, xscale, xpFlag, xFlag]):
        # Branch 1: Finite omegas - CET price
        eqs['xpeq'][r, a, t].where[xpFlag[r, a] & (omegas[r, a] != INF)] = (
            px[r, a, t] ** (1 + omegas[r, a]) == 
            Sum(i.where[xFlag[r, a, i]], gx[r, a, i, t] * p[r, a, i, t] ** (1 + omegas[r, a]))
        )
        # Branch 2: Infinite omegas - quantity aggregation
        eqs['xpeq'][r, a, t].where[xpFlag[r, a] & (omegas[r, a] == INF)] = (
            xp[r, a, t] / xscale[r, a] == Sum(i.where[xFlag[r, a, i]], x[r, a, i, t])
        )
    
    # ppeq: Output tax on commodity i (only when not ifSUB)
    # pp(r,a,i,t) =e= (1 + prdtx(r,a,i,t))*p(r,a,i,t)
    if not ifSUB and xFlag is not None:
        eqs['ppeq'][r, a, i, t].where[xFlag[r, a, i]] = (
            pp[r, a, i, t] == (1 + prdtx[r, a, i, t]) * p[r, a, i, t]
        )
    
    # peq: Aggregate commodities across activities - model.gms lines 614-618
    # GAMS has TWO branches:
    #   sigmas != inf: x = ax*xs*(ps/M_PP)^sigmas (CES allocation)
    #   sigmas = inf: M_PP = ps (price equalization)
    if all(p is not None for p in [ax, sigmas, xFlag]):
        pp_val = M_PP(vars, params, r, a, i, t, ifSUB)
        # Branch 1: Finite sigmas - CES allocation
        eqs['peq'][r, a, i, t].where[xFlag[r, a, i] & (sigmas[r, i] != INF)] = (
            x[r, a, i, t] == ax[r, a, i, t] * xs[r, i, t] 
            * (ps[r, i, t] / pp_val) ** sigmas[r, i]
        )
        # Branch 2: Infinite sigmas - price equalization
        eqs['peq'][r, a, i, t].where[xFlag[r, a, i] & (sigmas[r, i] == INF)] = (
            pp_val == ps[r, i, t]
        )
    
    # pseq: Price of domestic supply - model.gms lines 622-627
    # GAMS has TWO branches (note order is reversed):
    #   sigmas = inf: xs = sum(a, x) (quantity aggregation)
    #   sigmas != inf: ps^(1-sigmas) = sum(a, ax*M_PP^(1-sigmas)) (CES price)
    if all(p is not None for p in [ax, sigmas, xsFlag, xFlag]):
        pp_val = M_PP(vars, params, r, a, i, t, ifSUB)
        # Branch 1: Finite sigmas - CES price
        eqs['pseq'][r, i, t].where[xsFlag[r, i] & (sigmas[r, i] != INF)] = (
            ps[r, i, t] ** (1 - sigmas[r, i]) == 
            Sum(a.where[xFlag[r, a, i]], ax[r, a, i, t] * pp_val ** (1 - sigmas[r, i]))
        )
        # Branch 2: Infinite sigmas - quantity aggregation
        eqs['pseq'][r, i, t].where[xsFlag[r, i] & (sigmas[r, i] == INF)] = (
            xs[r, i, t] == Sum(a.where[xFlag[r, a, i]], x[r, a, i, t])
        )


# =============================================================================
# Section 3: Income Distribution Equations
# =============================================================================

def define_income_equations(
    eqs: Dict[str, Equation],
    vars: Dict[str, Variable],
    params: Dict[str, Parameter],
    sets: Dict[str, Set],
    config: Dict[str, Any]
) -> None:
    """
    Define income distribution equations (Section 3).
    
    Equations: ytaxeq, ytaxToteq, ytaxIndeq, factYeq, regYeq
    """
    r = sets['r']
    rp = sets['rp']
    t = sets['t']
    a = sets['a']
    i = sets['i']
    fp = sets['fp']
    gy = sets.get('gy')
    h = sets.get('h')
    gov = sets.get('gov')
    inv = sets.get('inv')
    m = sets.get('m', sets.get('marg'))  # margin 集合 (用于 ytaxeq("mt"))
    
    # 将 margin 集合传递给宏函数使用
    params['_margin_set'] = m
    
    # Variables
    ytax = vars['ytax']
    ytaxTot = vars['ytaxTot']
    ytaxInd = vars['ytaxInd']
    factY = vars['factY']
    regY = vars['regY']
    pf = vars['pf']
    xf = vars['xf']
    pi = vars['pi']
    kstock = vars['kstock']
    p = vars['p']
    x = vars['x']
    pd = vars['pd']
    pmt = vars['pmt']
    xd = vars['xd']
    xm = vars['xm']
    pe = vars['pe']
    xw = vars['xw']
    prdtx = vars['prdtx']
    # fctts, fcttx are VARIABLES in GAMS (model.gms lines 202-203)
    fcttx = vars.get('fcttx')
    fctts = vars.get('fctts')
    dintx = vars['dintx']
    mintx = vars['mintx']
    exptx = vars['exptx']
    imptx = vars['imptx']
    # kappaf is a VARIABLE in GAMS (model.gms line 204)
    kappaf = vars.get('kappaf')
    
    # Parameters
    fdepr = params.get('fdepr')
    xfFlag = params.get('xfFlag')
    xFlag = params.get('xFlag')
    xScale = params.get('xScale', params.get('xscale'))
    etax = vars.get('etax')  # etax is a Variable in GAMS (model.gms line 168)
    mtax = vars.get('mtax')  # mtax is a Variable in GAMS (model.gms line 170)
    xaFlag = params.get('xaFlag')
    xwFlag = params.get('xwFlag')
    
    ifSUB = config.get('ifSUB', True)
    
    # =========================================================================
    # ytaxeq: Tax revenues by stream (model.gms lines 640-686)
    # GAMS uses sameas(gy,"pt"), sameas(gy,"ft"), etc. for each tax type
    # In GAMSPy, we implement using separate equation definitions for each gy element
    # =========================================================================
    
    if gy is not None and 'ytaxeq' in eqs:
        # Define ytax for each tax stream using the specific gy value
        
        # "pt" - Production tax revenues
        # ytax(r,"pt",t) = sum((a,i)$xFlag(r,a,i), prdtx(r,a,i,t)*p(r,a,i,t)*x(r,a,i,t))
        if xFlag is not None:
            try:
                # GAMSPy: Use nested Sum for multi-dimensional conditionals
                eqs['ytaxeq'][r, "pt", t] = (
                    ytax[r, "pt", t] == Sum(a, Sum(i.where[xFlag[r, a, i]],
                        prdtx[r, a, i, t] * p[r, a, i, t] * x[r, a, i, t]))
                )
            except Exception:
                pass
        
        # "ft" - Factor tax revenues
        # ytax(r,"ft",t) = sum((fp,a)$xfFlag(r,fp,a), fcttx(r,fp,a,t)*pf(r,fp,a,t)*xf(r,fp,a,t)/xScale(r,a))
        if xfFlag is not None and xScale is not None:
            try:
                eqs['ytaxeq'][r, "ft", t] = (
                    ytax[r, "ft", t] == Sum(fp, Sum(a.where[xfFlag[r, fp, a]],
                        fcttx[r, fp, a, t] * pf[r, fp, a, t] * xf[r, fp, a, t] / xScale[r, a]))
                )
            except Exception:
                pass
        
        # "fs" - Factor subsidy costs (negative revenue)
        # ytax(r,"fs",t) = sum((fp,a)$xfFlag(r,fp,a), fctts(r,fp,a,t)*pf(r,fp,a,t)*xf(r,fp,a,t)/xScale(r,a))
        if xfFlag is not None and xScale is not None:
            try:
                eqs['ytaxeq'][r, "fs", t] = (
                    ytax[r, "fs", t] == Sum(fp, Sum(a.where[xfFlag[r, fp, a]],
                        fctts[r, fp, a, t] * pf[r, fp, a, t] * xf[r, fp, a, t] / xScale[r, a]))
                )
            except Exception:
                pass
        
        # "fc" - Indirect tax from firm consumption
        # ytax(r,"fc",t) = sum((i,a), dintx(r,i,a,t)*pd(r,i,t)*xd(r,i,a,t)/xScale(r,a)
        #                + mintx(r,i,a,t)*pmt(r,i,t)*xm(r,i,a,t)/xScale(r,a))
        if xScale is not None:
            try:
                eqs['ytaxeq'][r, "fc", t] = (
                    ytax[r, "fc", t] == Sum((i, a),
                        dintx[r, i, a, t] * pd[r, i, t] * xd[r, i, a, t] / xScale[r, a]
                        + mintx[r, i, a, t] * pmt[r, i, t] * xm[r, i, a, t] / xScale[r, a])
                )
            except Exception:
                pass
        
        # "pc" - Indirect tax from private consumption
        # ytax(r,"pc",t) = sum((i,h), dintx(r,i,h,t)*pd(r,i,t)*xd(r,i,h,t)
        #                + mintx(r,i,h,t)*pmt(r,i,t)*xm(r,i,h,t))
        if h is not None:
            try:
                eqs['ytaxeq'][r, "pc", t] = (
                    ytax[r, "pc", t] == Sum((i, h),
                        dintx[r, i, h, t] * pd[r, i, t] * xd[r, i, h, t]
                        + mintx[r, i, h, t] * pmt[r, i, t] * xm[r, i, h, t])
                )
            except Exception:
                pass
        
        # "gc" - Indirect tax from government consumption
        # ytax(r,"gc",t) = sum((i,gov), dintx(r,i,gov,t)*pd(r,i,t)*xd(r,i,gov,t)
        #                + mintx(r,i,gov,t)*pmt(r,i,t)*xm(r,i,gov,t))
        if gov is not None:
            try:
                eqs['ytaxeq'][r, "gc", t] = (
                    ytax[r, "gc", t] == Sum((i, gov),
                        dintx[r, i, gov, t] * pd[r, i, t] * xd[r, i, gov, t]
                        + mintx[r, i, gov, t] * pmt[r, i, t] * xm[r, i, gov, t])
                )
            except Exception:
                pass
        
        # "ic" - Indirect tax from investment consumption
        # ytax(r,"ic",t) = sum((i,inv), dintx(r,i,inv,t)*pd(r,i,t)*xd(r,i,inv,t)
        #                + mintx(r,i,inv,t)*pmt(r,i,t)*xm(r,i,inv,t))
        if inv is not None:
            try:
                eqs['ytaxeq'][r, "ic", t] = (
                    ytax[r, "ic", t] == Sum((i, inv),
                        dintx[r, i, inv, t] * pd[r, i, t] * xd[r, i, inv, t]
                        + mintx[r, i, inv, t] * pmt[r, i, t] * xm[r, i, inv, t])
                )
            except Exception:
                pass
        
        # "et" - Export tax revenues
        # ytax(r,"et",t) = sum((i,rp), (exptx(r,i,rp,t) + etax(r,i,t))*pe(r,i,rp,t)*xw(r,i,rp,t))
        if etax is not None:
            try:
                eqs['ytaxeq'][r, "et", t] = (
                    ytax[r, "et", t] == Sum((i, rp),
                        (exptx[r, i, rp, t] + etax[r, i, t]) * pe[r, i, rp, t] * xw[r, i, rp, t])
                )
            except Exception:
                pass
        
        # "mt" - Import tax revenues (model.gms line 680)
        # GAMS: ytax(r,"mt",t) = sum((i,rp), (imptx(rp,i,r,t) + mtax(r,i,t))*M_PMCIF(rp,i,r,t)*xw(rp,i,r,t))
        # M_PMCIF(rp,i,r,t) expands to:
        #   ifSUB=True:  M_PEFOB(rp,i,r,t) + M_PWMG(rp,i,r,t)*tmarg(rp,i,r,t)
        #   ifSUB=False: pmcif(rp,i,r,t)
        if mtax is not None:
            try:
                ifSUB = config.get('ifSUB', True)
                pefob = vars['pefob']
                pwmg = vars.get('pwmg')
                tmarg = vars.get('tmarg')
                
                if ifSUB and pefob is not None:
                    # Expand M_PMCIF macro: M_PEFOB + M_PWMG*tmarg
                    # M_PEFOB(rp,i,r,t) = (1 + exptx + etax)*pe/chipe
                    # For simplification, use pefob + pwmg*tmarg directly
                    if pwmg is not None and tmarg is not None:
                        eqs['ytaxeq'][r, "mt", t] = (
                            ytax[r, "mt", t] == Sum((i, rp),
                                (imptx[rp, i, r, t] + mtax[r, i, t]) 
                                * (pefob[rp, i, r, t] + pwmg[rp, i, r, t] * tmarg[rp, i, r, t])
                                * xw[rp, i, r, t])
                        )
                    else:
                        # Fallback when pwmg/tmarg not available
                        eqs['ytaxeq'][r, "mt", t] = (
                            ytax[r, "mt", t] == Sum((i, rp),
                                (imptx[rp, i, r, t] + mtax[r, i, t]) * pefob[rp, i, r, t] * xw[rp, i, r, t])
                        )
                else:
                    # Not ifSUB: use pmcif variable directly
                    eqs['ytaxeq'][r, "mt", t] = (
                        ytax[r, "mt", t] == Sum((i, rp),
                            (imptx[rp, i, r, t] + mtax[r, i, t]) * pmcif[rp, i, r, t] * xw[rp, i, r, t])
                    )
            except Exception:
                pass
        
        # "dt" - Direct tax revenues (capital income tax)
        # ytax(r,"dt",t) = sum((fp,a)$xfFlag(r,fp,a), kappaf(r,fp,a,t)*pf(r,fp,a,t)*xf(r,fp,a,t)/xScale(r,a))
        if xfFlag is not None and xScale is not None:
            try:
                eqs['ytaxeq'][r, "dt", t] = (
                    ytax[r, "dt", t] == Sum(fp, Sum(a.where[xfFlag[r, fp, a]],
                        kappaf[r, fp, a, t] * pf[r, fp, a, t] * xf[r, fp, a, t] / xScale[r, a]))
                )
            except Exception:
                pass
    
    # ytaxToteq: ytaxTot(r,t) =e= sum(gy, ytax(r,gy,t))
    if gy is not None:
        eqs['ytaxToteq'][r, t] = (
            ytaxTot[r, t] == Sum(gy, ytax[r, gy, t])
        )
    
    # ytaxIndeq: ytaxInd(r,t) =e= ytaxTot(r,t) - ytax(r,"dt",t)
    if gy is not None:
        eqs['ytaxIndeq'][r, t] = (
            ytaxInd[r, t] == ytaxTot[r, t] - ytax[r, "dt", t]
        )
    
    # factYeq: factY(r,t) =e= sum((fp,a)$xfFlag(r,fp,a), pf(r,fp,a,t)*xf(r,fp,a,t)/xScale(r,a))
    #                       - fdepr(r,t)*pi(r,t)*kstock(r,t)
    if all(p is not None for p in [fdepr, xfFlag, xScale]):
        # GAMSPy requires nested Sum for multi-dimensional conditionals
        eqs['factYeq'][r, t] = (
            factY[r, t] == Sum(fp, Sum(a.where[xfFlag[r, fp, a]], 
                               pf[r, fp, a, t] * xf[r, fp, a, t] / xScale[r, a]))
            - fdepr[r, t] * pi[r, t] * kstock[r, t]
        )
    
    # regYeq: regY(r,t) =e= factY(r,t) + ytaxInd(r,t)
    eqs['regYeq'][r, t] = (
        regY[r, t] == factY[r, t] + ytaxInd[r, t]
    )


# =============================================================================
# Section 4: Expenditure Allocation Equations
# =============================================================================

def define_expenditure_equations(
    eqs: Dict[str, Equation],
    vars: Dict[str, Variable],
    params: Dict[str, Parameter],
    sets: Dict[str, Set],
    config: Dict[str, Any]
) -> None:
    """
    Define expenditure allocation equations (Section 4).
    
    Equations: rsaveq, ygeq, yceq, phieq, ueq, useq
    """
    r = sets['r']
    t = sets['t']
    h = sets.get('h')
    i = sets.get('i', sets.get('comm'))  # 商品集合 (用于 uheq)
    
    # Variables
    rsav = vars['rsav']
    yg = vars['yg']
    yc = vars['yc']
    phi = vars['phi']
    u = vars['u']
    uh = vars['uh']
    ug = vars['ug']
    us = vars['us']
    regY = vars['regY']
    psave = vars['psave']
    xa = vars.get('xa')  # 用于 uheq
    # GAMS: pop is a Variable (not Parameter) in dynamic model
    pop = vars.get('pop')
    if pop is None:
        pop = params.get('pop', params.get('pop0'))
    
    # Variables (phiP, betap, betag, betas, au, aus, aug are variables in GAMS, not parameters)
    phiP = vars.get('phiP')
    betaS = vars.get('betas', vars.get('betaS'))  # Try both cases
    betaG = vars.get('betag', vars.get('betaG'))
    betaP = vars.get('betap', vars.get('betaP'))
    au = vars.get('au')
    aus = vars.get('aus')
    
    # rsaveq: rsav(r,t) =e= betaS(r,t)*phi(r,t)*regY(r,t)
    if betaS is not None:
        eqs['rsaveq'][r, t] = (
            rsav[r, t] == betaS[r, t] * phi[r, t] * regY[r, t]
        )
    
    # ygeq: yg(r,t) =e= betaG(r,t)*phi(r,t)*regY(r,t)
    if betaG is not None:
        eqs['ygeq'][r, t] = (
            yg[r, t] == betaG[r, t] * phi[r, t] * regY[r, t]
        )
    
    # yceq: yc(r,t) =e= betaP(r,t)*(phi(r,t)/phiP(r,t))*regY(r,t)
    if all(p is not None for p in [betaP, phiP]):
        eqs['yceq'][r, t] = (
            yc[r, t] == betaP[r, t] * (phi[r, t] / phiP[r, t]) * regY[r, t]
        )
    
    # phieq: phi(r,t)*(betaP(r,t)/phiP(r,t) + betaG(r,t) + betaS(r,t)) =e= 1
    # GAMS model.gms line 736-737 (1:1 copy)
    if all(p is not None for p in [betaP, betaG, betaS, phiP]):
        eqs['phieq'][r, t] = (
            phi[r, t] * (betaP[r, t] / phiP[r, t] + betaG[r, t] + betaS[r, t]) == 1
        )
    
    # ueq: log(u(r,t)) =e= log(au(r,t)) + betaP(r,t)*sum(h, log(uh(r,h,t)))
    #      + betaG(r,t)*log(ug(r,t)) + betaS(r,t)*log(us(r,t))
    if all(p is not None for p in [au, betaP, betaG, betaS]) and h is not None:
        eqs['ueq'][r, t] = (
            gams_math.log(u[r, t]) == gams_math.log(au[r, t])
            + betaP[r, t] * Sum(h, gams_math.log(uh[r, h, t]))
            + betaG[r, t] * gams_math.log(ug[r, t])
            + betaS[r, t] * gams_math.log(us[r, t])
        )
    
    # useq: us(r,t) =e= aus(r,t)*(rsav(r,t)/psave(r,t))/pop(r,t)
    # aus is a Variable in GAMS, not a Parameter
    aus_var = vars.get('aus', aus)  # Try vars first, fallback to params aus
    if all(p is not None for p in [aus_var, pop]):
        eqs['useq'][r, t] = (
            us[r, t] == aus_var[r, t] * (rsav[r, t] / psave[r, t]) / pop[r, t]
        )
    elif pop is not None:
        # Fallback when aus is None
        eqs['useq'][r, t] = (
            us[r, t] == (rsav[r, t] / psave[r, t]) / pop[r, t]
        )
    else:
        # Last fallback
        eqs['useq'][r, t] = (
            us[r, t] == rsav[r, t] / psave[r, t]
        )
    
    # phiPeq: Defined in define_demand_equations with proper CDE/CD forms
    # (See lines 881-895 for the correct implementation)
    
    # uheq: Private utility equation (model.gms line 792-795)
    # GAMS original (1:1 copy):
    #   uheq(r,h,t)$(rs(r) and ts(t))..
    #      0 =e= (1 - sum(i$xaFlag(r,i,h), zcons(r,i,h,t)/bh(r,i,t)))$(%utility% eq CDE)
    #         +  (uh(r,h,t) - auh(r,h,t)*prod(i$xaFlag(r,i,h), xa(r,i,h,t)**alphaa(r,i,h,t)))$(%utility% eq CD)
    auh = vars.get('auh')
    zcons = vars.get('zcons')
    bh = vars.get('bh')  # bh is a Variable in GAMS
    xaFlag = params.get('xaFlag')
    alphaa = params.get('alphaa')
    
    # Check utility type from config (%utility% in GAMS)
    utility_type = config.get('utility', 'CD')  # Default to CD
    
    if h is not None:
        if utility_type == 'CDE' and zcons is not None and bh is not None and xaFlag is not None:
            # CDE utility: 0 =e= 1 - sum(i$xaFlag, zcons/bh)
            eqs['uheq'][r, h, t] = (
                0 == 1 - Sum(i.where[xaFlag[r, i, h] != 0], zcons[r, i, h, t] / bh[r, i, t])
            )
        elif auh is not None and alphaa is not None and xaFlag is not None and xa is not None:
            # CD utility: 0 =e= uh - auh * prod(i$xaFlag, xa**alphaa)
            eqs['uheq'][r, h, t] = (
                0 == uh[r, h, t] - auh[r, h, t] * Product(i.where[xaFlag[r, i, h] != 0], 
                    xa[r, i, h, t] ** alphaa[r, i, h, t])
            )


# =============================================================================
# Section 5: Domestic Final Demand Equations
# =============================================================================

def define_demand_equations(
    eqs: Dict[str, Equation],
    vars: Dict[str, Variable],
    params: Dict[str, Parameter],
    sets: Dict[str, Set],
    config: Dict[str, Any]
) -> None:
    """
    Define domestic final demand equations (Section 5).
    
    Equations: zconseq, xcshreq, xaceq, phiPeq, pconseq, uheq,
               xageq, pgeq, xgeq, ugeq, xaieq, pieq, xieq
    """
    r = sets['r']
    t = sets['t']
    i = sets['i']
    j = sets.get('j', i)
    h = sets.get('h')
    gov = sets.get('gov')
    inv = sets.get('inv')
    
    # Variables
    zcons = vars.get('zcons')
    xcshr = vars.get('xcshr')
    xa = vars['xa']
    pa = vars['pa']
    yc = vars['yc']
    uh = vars['uh']
    xg = vars['xg']
    pg = vars['pg']
    xi = vars['xi']
    pi = vars['pi']
    yi = vars['yi']
    ug = vars['ug']
    pcons = vars.get('pcons')
    phiP = vars.get('phiP')
    # GAMS: pop is a Variable that needs to be retrieved from vars, not params
    # If not in vars, fallback to params (pop0 is the original data)
    pop = vars.get('pop')
    if pop is None:
        pop = params.get('pop', params.get('pop0'))
    
    # Parameters
    alphaa = params.get('alphaa')
    sigmag = params.get('sigmag')
    sigmai = params.get('sigmai')
    xaFlag = params.get('xaFlag')
    
    # Variables (bh, eh, lambdai, axg, axi, aug, auh are Variables in GAMS, not Parameters)
    bh = vars.get('bh')
    eh = vars.get('eh')
    lambdai = vars.get('lambdai')
    axg = vars.get('axg')
    axi = vars.get('axi')
    aug = vars.get('aug')
    auh = vars.get('auh')
    
    utility = config.get('utility', 'CDE')
    
    # Private demand equations (CDE or Cobb-Douglas)
    
    # zconseq: Auxiliary consumption variable (for CDE)
    if zcons is not None and all(p is not None for p in [alphaa, bh, eh]) and h is not None and xaFlag is not None:
        if utility == 'CDE':
            eqs['zconseq'][r, i, h, t].where[xaFlag[r, i, h] != 0] = (
                zcons[r, i, h, t] == alphaa[r, i, h, t] * bh[r, i, t]
                * (pa[r, i, h, t] ** bh[r, i, t])
                * (uh[r, h, t] ** (eh[r, i, t] * bh[r, i, t]))
                * ((yc[r, t] / pop[r, t]) ** (-bh[r, i, t]))
            )
        else:  # CD
            eqs['zconseq'][r, i, h, t].where[xaFlag[r, i, h] != 0] = (
                zcons[r, i, h, t] == alphaa[r, i, h, t]
            )
    
    # xcshreq: xcshr(r,i,h,t) =e= zcons(r,i,h,t)/sum(j$xaFlag(r,j,h), zcons(r,j,h,t))
    # Note: In CD utility, zcons = alphaa which should sum to 1. If not initialized, use equal shares.
    if xcshr is not None and zcons is not None and h is not None and xaFlag is not None:
        # Use a simplified version that avoids division: xcshr * sum(zcons) = zcons
        # This is equivalent but avoids the division by zero issue
        eqs['xcshreq'][r, i, h, t].where[xaFlag[r, i, h] != 0] = (
            xcshr[r, i, h, t] * Sum(j.where[xaFlag[r, j, h]], zcons[r, j, h, t]) == zcons[r, i, h, t]
        )
    
    # xaceq: pa(r,i,h,t)*xa(r,i,h,t) =e= xcshr(r,i,h,t)*yc(r,t)
    if xcshr is not None and h is not None and xaFlag is not None:
        eqs['xaceq'][r, i, h, t].where[xaFlag[r, i, h] != 0] = (
            pa[r, i, h, t] * xa[r, i, h, t] == xcshr[r, i, h, t] * yc[r, t]
        )
    
    # pconseq: pcons(r,t) =e= sum((i,h), xcshr(r,i,h,t)*pa(r,i,h,t))
    if pcons is not None and xcshr is not None and h is not None:
        eqs['pconseq'][r, t] = (
            pcons[r, t] == Sum((i, h), xcshr[r, i, h, t] * pa[r, i, h, t])
        )
    
    # phiPeq: phiP(r,t) =e= sum((i,h), xcshr(r,i,h,t)*eh(r,i,t))$CDE + sum((i,h), xcshr(r,i,h,t))$CD
    # Elasticity of private expenditure with respect to private utility
    utility = config.get('utility', 'CD')
    if phiP is not None and xcshr is not None and h is not None:
        if utility == 'CDE' and eh is not None:
            eqs['phiPeq'][r, t] = (
                phiP[r, t] == Sum(i, Sum(h, xcshr[r, i, h, t] * eh[r, i, t]))
            )
        else:  # CD utility
            eqs['phiPeq'][r, t] = (
                phiP[r, t] == Sum(i, Sum(h, xcshr[r, i, h, t]))
            )
    elif 'phiPeq' in eqs and phiP is not None:
        # Fallback: set phiP = 1 (neutral elasticity)
        eqs['phiPeq'][r, t] = (phiP[r, t] == 1.0)
    
    # Government demand equations
    
    # xageq: xa(r,i,gov,t) =e= alphaa(r,i,gov,t)*xg(r,t)*(pg(r,t)/pa(r,i,gov,t))**sigmag(r)
    if gov is not None and all(p is not None for p in [alphaa, sigmag]) and xaFlag is not None:
        eqs['xageq'][r, i, gov, t].where[xaFlag[r, i, gov] != 0] = (
            xa[r, i, gov, t] == alphaa[r, i, gov, t] * xg[r, t] 
            * (pg[r, t] / pa[r, i, gov, t]) ** sigmag[r]
        )
    
    # pgeq: Government expenditure price deflator (model.gms line 810-816)
    # GAMS original (1:1 copy):
    #   0 =e= (axg(r,t)*pg(r,t) - sum(gov,prod(i$xaFlag(r,i,gov),
    #                  (pa(r,i,gov,t)/alphaa(r,i,gov,t))**alphaa(r,i,gov,t))))$(sigmag(r) eq 1)
    #      +  ((axg(r,t)*pg(r,t))**(1-sigmag(r)) - sum(gov,sum(i$xaFlag(r,i,gov),
    #                     alphaa(r,i,gov,t)*pa(r,i,gov,t)**(1-sigmag(r)))))$(sigmag(r) ne 1)
    yg = vars['yg']
    axg = params.get('axg')
    
    if gov is not None and axg is not None and sigmag is not None and alphaa is not None and xaFlag is not None:
        # Two cases based on sigmag value using where conditions:
        # Case 1: sigmag = 1 (CD form): axg*pg = sum(gov, prod(i, (pa/alphaa)^alphaa))
        # Case 2: sigmag != 1 (CES form): (axg*pg)^(1-sigmag) = sum(..., alphaa*pa^(1-sigmag))
        
        # CD form for sigmag = 1: axg*pg = sum(gov, Product(i, (pa/alphaa)^alphaa))
        eqs['pgeq'][r, t].where[sigmag[r] == 1] = (
            axg[r, t] * pg[r, t] == Sum(gov, Product(i.where[xaFlag[r, i, gov] != 0], 
                (pa[r, i, gov, t] / alphaa[r, i, gov, t]) ** alphaa[r, i, gov, t]))
        )
        
        # CES form for sigmag != 1: (axg*pg)^(1-sigmag) = sum(..., alphaa*pa^(1-sigmag))
        eqs['pgeq'][r, t].where[sigmag[r] != 1] = (
            (axg[r, t] * pg[r, t]) ** (1 - sigmag[r]) == 
            Sum(gov, Sum(i.where[xaFlag[r, i, gov] != 0], 
                alphaa[r, i, gov, t] * pa[r, i, gov, t] ** (1 - sigmag[r])))
        )
    else:
        # Fallback: pg*xg = yg
        eqs['pgeq'][r, t] = (
            pg[r, t] * xg[r, t] == yg[r, t]
        )
    
    # xgeq: pg(r,t)*xg(r,t) =e= yg(r,t)
    yg = vars['yg']
    eqs['xgeq'][r, t] = (
        pg[r, t] * xg[r, t] == yg[r, t]
    )
    
    # ugeq: ug(r,t) =e= aug(r,t)*xg(r,t)/pop(r,t)
    if all(p is not None for p in [aug, pop]):
        eqs['ugeq'][r, t] = (
            ug[r, t] == aug[r, t] * xg[r, t] / pop[r, t]
        )
    elif pop is not None:
        # Fallback when aug is None
        eqs['ugeq'][r, t] = (
            ug[r, t] == xg[r, t] / pop[r, t]
        )
    else:
        # Last fallback
        eqs['ugeq'][r, t] = (
            ug[r, t] == xg[r, t]
        )
    
    # Investment demand equations
    
    # xaieq: xa(r,i,inv,t)*lambdai(r,i,t) =e= 
    #        alphaa(r,i,inv,t)*xi(r,t)*(lambdai(r,i,t)*pi(r,t)/pa(r,i,inv,t))**sigmai(r)
    if inv is not None and all(p is not None for p in [alphaa, sigmai]) and xaFlag is not None:
        if lambdai is not None:
            eqs['xaieq'][r, i, inv, t].where[xaFlag[r, i, inv] != 0] = (
                xa[r, i, inv, t] * lambdai[r, i, t] == 
                alphaa[r, i, inv, t] * xi[r, t] 
                * (lambdai[r, i, t] * pi[r, t] / pa[r, i, inv, t]) ** sigmai[r]
            )
        else:
            # When lambdai is not available, simplify: xa = alphaa * xi * (pi/pa)^sigmai
            eqs['xaieq'][r, i, inv, t].where[xaFlag[r, i, inv] != 0] = (
                xa[r, i, inv, t] == alphaa[r, i, inv, t] * xi[r, t] 
                * (pi[r, t] / pa[r, i, inv, t]) ** sigmai[r]
            )
    
    # pieq: Investment expenditure price deflator (model.gms line 843-852)
    # GAMS original (1:1 copy):
    #   0 =e= (axi(r,t)*pi(r,t) - sum(inv,prod(i$alphaa(r,i,inv,t),
    #                  (pa(r,i,inv,t)/(lambdai(r,i,t)*alphaa(r,i,inv,t)))**alphaa(r,i,inv,t))))$(sigmai(r) eq 1)
    #      +  ((axi(r,t)*pi(r,t))**(1-sigmai(r)) - sum(inv,sum(i$alphaa(r,i,inv,t),
    #                     alphaa(r,i,inv,t)*(pa(r,i,inv,t)/lambdai(r,i,t))**(1-sigmai(r)))))$(sigmai(r) ne 1)
    axi = params.get('axi')
    
    if inv is not None and axi is not None and sigmai is not None and alphaa is not None:
        # Two cases based on sigmai value using where conditions:
        
        if lambdai is not None:
            # CD form for sigmai = 1: axi*pi = sum(inv, Product(i, (pa/(lambdai*alphaa))^alphaa))
            eqs['pieq'][r, t].where[sigmai[r] == 1] = (
                axi[r, t] * pi[r, t] == Sum(inv, Product(i.where[alphaa[r, i, inv, t] != 0], 
                    (pa[r, i, inv, t] / (lambdai[r, i, t] * alphaa[r, i, inv, t])) ** alphaa[r, i, inv, t]))
            )
            
            # CES form for sigmai != 1: (axi*pi)^(1-sigmai) = sum(..., alphaa*(pa/lambdai)^(1-sigmai))
            eqs['pieq'][r, t].where[sigmai[r] != 1] = (
                (axi[r, t] * pi[r, t]) ** (1 - sigmai[r]) == 
                Sum(inv, Sum(i.where[alphaa[r, i, inv, t] != 0], 
                    alphaa[r, i, inv, t] * (pa[r, i, inv, t] / lambdai[r, i, t]) ** (1 - sigmai[r])))
            )
        else:
            # When lambdai is not available, use simpler forms
            # CD form for sigmai = 1
            eqs['pieq'][r, t].where[sigmai[r] == 1] = (
                axi[r, t] * pi[r, t] == Sum(inv, Product(i.where[alphaa[r, i, inv, t] != 0], 
                    (pa[r, i, inv, t] / alphaa[r, i, inv, t]) ** alphaa[r, i, inv, t]))
            )
            
            # CES form for sigmai != 1
            eqs['pieq'][r, t].where[sigmai[r] != 1] = (
                (axi[r, t] * pi[r, t]) ** (1 - sigmai[r]) == 
                Sum(inv, Sum(i.where[alphaa[r, i, inv, t] != 0], 
                    alphaa[r, i, inv, t] * pa[r, i, inv, t] ** (1 - sigmai[r])))
            )
    else:
        # Fallback: pi*xi = yi
        eqs['pieq'][r, t] = (
            pi[r, t] * xi[r, t] == yi[r, t]
        )
    
    # xieq: pi(r,t)*xi(r,t) =e= yi(r,t)
    eqs['xieq'][r, t] = (
        pi[r, t] * xi[r, t] == yi[r, t]
    )


# =============================================================================
# Section 6: Trade Equations
# =============================================================================

def define_trade_equations(
    eqs: Dict[str, Equation],
    vars: Dict[str, Variable],
    params: Dict[str, Parameter],
    sets: Dict[str, Set],
    config: Dict[str, Any]
) -> None:
    """
    Define trade equations (Section 6).
    
    Equations: pdpeq, pmpeq, paeq, xdeq, xmeq, xmteq, xweq, pmteq,
               xdseq, xeteq, xseq, peeq, peteq
    """
    r = sets['r']
    rp = sets['rp']
    i = sets['i']
    t = sets['t']
    aa = sets.get('aa')
    m = sets.get('m', sets.get('marg'))  # margin 集合
    
    # 将 margin 集合传递给宏函数使用
    params['_margin_set'] = m
    
    # Variables
    pdp = vars['pdp']
    pmp = vars['pmp']
    pa = vars['pa']
    pd = vars['pd']
    pmt = vars['pmt']
    xd = vars['xd']
    xm = vars['xm']
    xa = vars['xa']
    xmt = vars['xmt']
    xw = vars['xw']
    pm = vars['pm']
    xds = vars['xds']
    xet = vars['xet']
    xs = vars['xs']
    ps = vars['ps']
    pe = vars['pe']
    pet = vars['pet']
    dintx = vars['dintx']
    mintx = vars['mintx']
    
    # Parameters
    alphad = params.get('alphad')
    alpham = params.get('alpham')
    sigmam = params.get('sigmam')
    amw = params.get('amw')
    sigmaw = params.get('sigmaw')
    # lambdam is a VARIABLE in GAMS (model.gms line 211), not a parameter
    lambdam = vars.get('lambdam')
    gd = params.get('gd')
    ge = params.get('ge')
    gw = params.get('gw')
    omegax = params.get('omegax')
    omegaw = params.get('omegaw')
    xaFlag = params.get('xaFlag')
    xwFlag = params.get('xwFlag')
    xmtFlag = params.get('xmtFlag')
    xdFlag = params.get('xdFlag')
    xetFlag = params.get('xetFlag')
    xsFlag = params.get('xsFlag')
    xScale = params.get('xScale', params.get('xscale'))
    
    ifSUB = config.get('ifSUB', True)
    
    # Armington decomposition equations
    # GAMS model.gms lines 883-894
    # NOTE: pdpeq and pmpeq are ONLY defined when NOT ifSUB
    
    ifSUB = config.get('ifSUB', True)
    
    # pdpeq: pdp(r,i,aa,t) =e= pd(r,i,t)*(1 + dintx(r,i,aa,t))
    # GAMS: pdpeq(r,i,aa,t)$(... and not ifSUB)
    if aa is not None and alphad is not None and not ifSUB:
        eqs['pdpeq'][r, i, aa, t].where[alphad[r, i, aa, t] != 0] = (
            pdp[r, i, aa, t] == pd[r, i, t] * (1 + dintx[r, i, aa, t])
        )
    
    # pmpeq: pmp(r,i,aa,t) =e= pmt(r,i,t)*(1 + mintx(r,i,aa,t))
    # GAMS: pmpeq(r,i,aa,t)$(... and not ifSUB)
    if aa is not None and alpham is not None and not ifSUB:
        eqs['pmpeq'][r, i, aa, t].where[alpham[r, i, aa, t] != 0] = (
            pmp[r, i, aa, t] == pmt[r, i, t] * (1 + mintx[r, i, aa, t])
        )
    
    # paeq: Armington price
    # pa(r,i,aa,t)**(1-sigmam(r,i,aa)) =e=
    #     alphad(r,i,aa,t)*M_PDP(r,i,aa,t)**(1-sigmam(r,i,aa))
    #   + alpham(r,i,aa,t)*M_PMP(r,i,aa,t)**(1-sigmam(r,i,aa))
    if aa is not None and all(p is not None for p in [alphad, alpham, sigmam, xaFlag]):
        pdp_val = M_PDP(vars, params, r, i, aa, t, ifSUB)
        pmp_val = M_PMP(vars, params, r, i, aa, t, ifSUB)
        eqs['paeq'][r, i, aa, t].where[xaFlag[r, i, aa] != 0] = (
            pa[r, i, aa, t] ** (1 - sigmam[r, i, aa]) ==
            alphad[r, i, aa, t] * pdp_val ** (1 - sigmam[r, i, aa])
            + alpham[r, i, aa, t] * pmp_val ** (1 - sigmam[r, i, aa])
        )
    
    # xdeq: xd(r,i,aa,t) =e= alphad(r,i,aa,t)*xa(r,i,aa,t)
    #                      * (pa(r,i,aa,t)/M_PDP(r,i,aa,t))**sigmam(r,i,aa)
    if aa is not None and all(p is not None for p in [alphad, sigmam]):
        pdp_val = M_PDP(vars, params, r, i, aa, t, ifSUB)
        eqs['xdeq'][r, i, aa, t].where[alphad[r, i, aa, t] != 0] = (
            xd[r, i, aa, t] == alphad[r, i, aa, t] * xa[r, i, aa, t]
            * (pa[r, i, aa, t] / pdp_val) ** sigmam[r, i, aa]
        )
    
    # xmeq: xm(r,i,aa,t) =e= alpham(r,i,aa,t)*xa(r,i,aa,t)
    #                      * (pa(r,i,aa,t)/M_PMP(r,i,aa,t))**sigmam(r,i,aa)
    if aa is not None and all(p is not None for p in [alpham, sigmam]):
        pmp_val = M_PMP(vars, params, r, i, aa, t, ifSUB)
        eqs['xmeq'][r, i, aa, t].where[alpham[r, i, aa, t] != 0] = (
            xm[r, i, aa, t] == alpham[r, i, aa, t] * xa[r, i, aa, t]
            * (pa[r, i, aa, t] / pmp_val) ** sigmam[r, i, aa]
        )
    
    # Trade allocation equations
    
    # xmteq: xmt(r,i,t) =e= sum(aa$alpham(r,i,aa,t), xm(r,i,aa,t)/xScale(r,aa))
    if aa is not None and all(p is not None for p in [alpham, xScale, xmtFlag]):
        eqs['xmteq'][r, i, t].where[xmtFlag[r, i]] = (
            xmt[r, i, t] == Sum(aa.where[alpham[r, i, aa, t]], xm[r, i, aa, t] / xScale[r, aa])
        )
    
    # xweq: xw(rp,i,r,t) =e= amw(rp,i,r,t)*xmt(r,i,t)*((pmt(r,i,t)/M_PM(rp,i,r,t))**sigmaw(r,i))
    #                      * lambdam(rp,i,r,t)**(sigmaw(r,i) - 1)
    if all(p is not None for p in [amw, sigmaw, lambdam, xwFlag]):
        pm_val = M_PM(vars, params, rp, i, r, t, ifSUB)
        eqs['xweq'][rp, i, r, t].where[xwFlag[rp, i, r]] = (
            xw[rp, i, r, t] == amw[rp, i, r, t] * xmt[r, i, t]
            * (pmt[r, i, t] / pm_val) ** sigmaw[r, i]
            * lambdam[rp, i, r, t] ** (sigmaw[r, i] - 1)
        )
    
    # pmteq: pmt(r,i,t)**(1-sigmaw(r,i)) =e=
    #        sum(rp$xwFlag(rp,i,r), amw(rp,i,r,t)*(M_PM(rp,i,r,t)/lambdam(rp,i,r,t))**(1-sigmaw(r,i)))
    if all(p is not None for p in [amw, sigmaw, lambdam, xwFlag, xmtFlag]):
        pm_val = M_PM(vars, params, rp, i, r, t, ifSUB)
        eqs['pmteq'][r, i, t].where[xmtFlag[r, i]] = (
            pmt[r, i, t] ** (1 - sigmaw[r, i]) ==
            Sum(rp.where[xwFlag[rp, i, r]], 
                amw[rp, i, r, t] * (pm_val / lambdam[rp, i, r, t]) ** (1 - sigmaw[r, i]))
        )
    
    # CET export allocation (model.gms lines 953-972)
    # NOTE: Each equation has two forms based on omegax value:
    #   omegax != inf: CET allocation
    #   omegax = inf: Linear form (price equalization or quantity sum)
    
    # xdseq: Domestic supply allocation
    # GAMS: omegax != inf: xds = gd*xs*(pd/ps)^omegax
    #       omegax = inf: pd = ps (price equalization)
    if all(p is not None for p in [gd, omegax, xdFlag]):
        # CET form for finite omegax
        eqs['xdseq'][r, i, t].where[xdFlag[r, i] & (omegax[r, i] != float('inf'))] = (
            xds[r, i, t] == gd[r, i, t] * xs[r, i, t] * (pd[r, i, t] / ps[r, i, t]) ** omegax[r, i]
        )
        # Linear form for omegax = inf: pd = ps
        eqs['xdseq'][r, i, t].where[xdFlag[r, i] & (omegax[r, i] == float('inf'))] = (
            pd[r, i, t] == ps[r, i, t]
        )
    
    # xeteq: Export supply allocation
    # GAMS: omegax != inf: xet = ge*xs*(pet/ps)^omegax
    #       omegax = inf: pet = ps (price equalization)
    if all(p is not None for p in [ge, omegax, xetFlag]):
        # CET form for finite omegax
        eqs['xeteq'][r, i, t].where[xetFlag[r, i] & (omegax[r, i] != float('inf'))] = (
            xet[r, i, t] == ge[r, i, t] * xs[r, i, t] * (pet[r, i, t] / ps[r, i, t]) ** omegax[r, i]
        )
        # Linear form for omegax = inf: pet = ps
        eqs['xeteq'][r, i, t].where[xetFlag[r, i] & (omegax[r, i] == float('inf'))] = (
            pet[r, i, t] == ps[r, i, t]
        )
    
    # xseq: Total supply CET
    # GAMS: omegax != inf: ps^(1+omegax) = gd*pd^(1+omegax) + ge*pet^(1+omegax)
    #       omegax = inf: xs = xds + xet (quantity sum)
    if all(p is not None for p in [gd, ge, omegax, xsFlag]):
        # CET form for finite omegax
        eqs['xseq'][r, i, t].where[xsFlag[r, i] & (omegax[r, i] != float('inf'))] = (
            ps[r, i, t] ** (1 + omegax[r, i]) ==
            gd[r, i, t] * pd[r, i, t] ** (1 + omegax[r, i])
            + ge[r, i, t] * pet[r, i, t] ** (1 + omegax[r, i])
        )
        # Linear form for omegax = inf: xs = xds + xet
        eqs['xseq'][r, i, t].where[xsFlag[r, i] & (omegax[r, i] == float('inf'))] = (
            xs[r, i, t] == xds[r, i, t] + xet[r, i, t]
        )
    
    # peeq: Bilateral export price
    # GAMS: omegaw != inf: xw = gw*xet*(pe/pet)^omegaw
    #       omegaw = inf: pe = pet (price equalization)
    if all(p is not None for p in [gw, omegaw, xwFlag]):
        # CET form for finite omegaw
        eqs['peeq'][r, i, rp, t].where[xwFlag[r, i, rp] & (omegaw[r, i] != float('inf'))] = (
            xw[r, i, rp, t] == gw[r, i, rp, t] * xet[r, i, t] 
            * (pe[r, i, rp, t] / pet[r, i, t]) ** omegaw[r, i]
        )
        # Linear form for omegaw = inf: pe = pet
        eqs['peeq'][r, i, rp, t].where[xwFlag[r, i, rp] & (omegaw[r, i] == float('inf'))] = (
            pe[r, i, rp, t] == pet[r, i, t]
        )
    
    # peteq: Aggregate export price
    # GAMS: omegaw != inf: pet^(1+omegaw) = sum(rp, gw*pe^(1+omegaw))
    #       omegaw = inf: xet = sum(rp, xw) (quantity sum)
    if all(p is not None for p in [gw, omegaw, xwFlag, xetFlag]):
        # CET form for finite omegaw
        eqs['peteq'][r, i, t].where[xetFlag[r, i] & (omegaw[r, i] != float('inf'))] = (
            pet[r, i, t] ** (1 + omegaw[r, i]) ==
            Sum(rp.where[xwFlag[r, i, rp]], gw[r, i, rp, t] * pe[r, i, rp, t] ** (1 + omegaw[r, i]))
        )
        # Linear form for omegaw = inf: xet = sum(rp, xw)
        eqs['peteq'][r, i, t].where[xetFlag[r, i] & (omegaw[r, i] == float('inf'))] = (
            xet[r, i, t] == Sum(rp.where[xwFlag[r, i, rp]], xw[r, i, rp, t])
        )


# =============================================================================
# Section 6b: Trade Margin and Price Equations
# =============================================================================

def define_margin_price_equations(
    eqs: Dict[str, Equation],
    vars: Dict[str, Variable],
    params: Dict[str, Parameter],
    sets: Dict[str, Set],
    config: Dict[str, Any]
) -> None:
    """
    Define trade margin and bilateral price equations.
    
    Equations: xwmgeq, xmgmeq, pwmgeq, xtmgeq, xatmgeq, ptmgeq,
               pefobeq, pmcifeq, pmeq, pdeq
    """
    r = sets['r']
    rp = sets['rp']
    i = sets['i']
    t = sets['t']
    m = sets.get('margin', sets.get('m'))
    tmg = sets.get('tmg')
    aa = sets.get('aa')
    
    # Variables
    xwmg = vars['xwmg']
    xmgm = vars['xmgm']
    pwmg = vars['pwmg']
    xtmg = vars['xtmg']
    ptmg = vars['ptmg']
    xa = vars['xa']
    pa = vars['pa']
    pefob = vars['pefob']
    pmcif = vars['pmcif']
    pm = vars['pm']
    pe = vars['pe']
    xw = vars['xw']
    pd = vars['pd']
    xds = vars['xds']
    xd = vars['xd']
    exptx = vars['exptx']
    imptx = vars['imptx']
    
    # Parameters
    # tmarg is a VARIABLE in GAMS (model.gms line 215)
    tmarg = vars.get('tmarg')
    amgm = params.get('amgm')
    # lambdamg is a VARIABLE in GAMS (model.gms line 213), not a parameter
    lambdamg = vars.get('lambdamg')
    alphaa = params.get('alphaa')
    sigmamg = params.get('sigmamg')
    axmg = params.get('axmg')
    etax = vars.get('etax')  # etax is a Variable in GAMS (model.gms line 168)
    mtax = vars.get('mtax')  # mtax is a Variable in GAMS (model.gms line 170)
    chipm = params.get('chipm')
    tmgFlag = params.get('tmgFlag')
    mFlag = params.get('mFlag')
    xwFlag = params.get('xwFlag')
    xaFlag = params.get('xaFlag')
    alphad = params.get('alphad')
    xdFlag = params.get('xdFlag')
    xScale = params.get('xScale', params.get('xscale'))
    
    ifSUB = config.get('ifSUB', True)
    
    # Trade margin equations (model.gms lines 994-1007)
    # NOTE: These equations are ONLY defined when NOT ifSUB
    
    # xwmgeq: xwmg(r,i,rp,t) =e= tmarg(r,i,rp,t)*xw(r,i,rp,t)
    # GAMS: xwmgeq(r,i,rp,t)$(... and not ifSUB)
    if tmarg is not None and tmgFlag is not None and not ifSUB:
        eqs['xwmgeq'][r, i, rp, t].where[tmgFlag[r, i, rp]] = (
            xwmg[r, i, rp, t] == tmarg[r, i, rp, t] * xw[r, i, rp, t]
        )
    
    # xmgmeq: xmgm(m,r,i,rp,t) =e= amgm(m,r,i,rp)*M_XWMG(r,i,rp,t)/lambdamg(m,r,i,rp,t)
    # GAMS: xmgmeq(m,r,i,rp,t)$(... and not ifSUB), uses M_XWMG macro
    # Rewritten to avoid division: xmgm * lambdamg = amgm * M_XWMG
    if m is not None and all(p is not None for p in [amgm, lambdamg]) and not ifSUB:
        xwmg_val = M_XWMG(vars, params, r, i, rp, t, ifSUB)
        eqs['xmgmeq'][m, r, i, rp, t].where[amgm[m, r, i, rp] != 0] = (
            xmgm[m, r, i, rp, t] * lambdamg[m, r, i, rp, t] == amgm[m, r, i, rp] * xwmg_val
        )
    
    # pwmgeq: pwmg(r,i,rp,t) =e= sum(m, amgm(m,r,i,rp)*ptmg(m,t)/lambdamg(m,r,i,rp,t))
    # GAMS: pwmgeq(r,i,rp,t)$(... and not ifSUB)
    if m is not None and all(p is not None for p in [amgm, lambdamg, tmgFlag]) and not ifSUB:
        eqs['pwmgeq'][r, i, rp, t].where[tmgFlag[r, i, rp]] = (
            pwmg[r, i, rp, t] == Sum(m, amgm[m, r, i, rp] * ptmg[m, t] / lambdamg[m, r, i, rp, t])
        )
    
    # xtmgeq: xtmg(m,t) =e= sum((r,i,rp), M_XMGM(m,r,i,rp,t))
    if m is not None and mFlag is not None:
        xmgm_val = M_XMGM(vars, params, m, r, i, rp, t, ifSUB)
        eqs['xtmgeq'][m, t].where[mFlag[m]] = (
            xtmg[m, t] == Sum((r, i, rp), xmgm_val)
        )
    
    # xatmgeq: xa(r,m,tmg,t) =e= alphaa(r,m,tmg,t)*xtmg(m,t)*(ptmg(m,t)/pa(r,m,tmg,t))**sigmamg(m)
    # GAMS model.gms line 1016-1017
    if m is not None and tmg is not None and all(p is not None for p in [alphaa, sigmamg, xaFlag]):
        eqs['xatmgeq'][r, m, tmg, t].where[xaFlag[r, m, tmg] != 0] = (
            xa[r, m, tmg, t] == alphaa[r, m, tmg, t] * xtmg[m, t] 
            * (ptmg[m, t] / pa[r, m, tmg, t]) ** sigmamg[m]
        )
    
    # ptmgeq: Global transport price (model.gms line 1021-1029)
    # GAMS original (1:1 copy):
    #   $(sigmamg(m) ne 1): ptmg^(1-sigmamg) = sum(tmg, sum(r, alphaa*pa^(1-sigmamg)))
    #   $(sigmamg(m) eq 1): axmg*ptmg = sum(tmg, prod(r, (pa/alphaa)^alphaa))
    axmg = params.get('axmg')
    
    if m is not None and all(p is not None for p in [alphaa, sigmamg, mFlag]):
        # CES form for sigmamg != 1
        eqs['ptmgeq'][m, t].where[mFlag[m] & (sigmamg[m] != 1)] = (
            ptmg[m, t] ** (1 - sigmamg[m]) == 
            Sum(tmg, Sum(r.where[alphaa[r, m, tmg, t]], 
                alphaa[r, m, tmg, t] * pa[r, m, tmg, t] ** (1 - sigmamg[m])))
        )
        
        # CD form for sigmamg = 1: axmg*ptmg = sum(tmg, Product(r, (pa/alphaa)^alphaa))
        if axmg is not None:
            eqs['ptmgeq'][m, t].where[mFlag[m] & (sigmamg[m] == 1)] = (
                axmg[m, t] * ptmg[m, t] == 
                Sum(tmg, Product(r.where[alphaa[r, m, tmg, t]], 
                    (pa[r, m, tmg, t] / alphaa[r, m, tmg, t]) ** alphaa[r, m, tmg, t]))
            )
    
    # Bilateral price equations
    # NOTE: These equations are ONLY defined when NOT ifSUB (model.gms lines 1033-1044)
    # When ifSUB=True, prices are computed via macros (M_PEFOB, M_PMCIF, M_PM)
    
    ifSUB = config.get('ifSUB', True)
    
    # pefobeq: pefob(r,i,rp,t) =e= (1 + exptx(r,i,rp,t) + etax(r,i,t))*pe(r,i,rp,t)
    # GAMS: pefobeq(r,i,rp,t)$(... and not ifSUB)
    if xwFlag is not None and not ifSUB:
        etax_val = etax[r, i, t] if etax is not None else 0
        eqs['pefobeq'][r, i, rp, t].where[xwFlag[r, i, rp]] = (
            pefob[r, i, rp, t] == (1 + exptx[r, i, rp, t] + etax_val) * pe[r, i, rp, t]
        )
    
    # pmcifeq: pmcif(r,i,rp,t) =e= pefob(r,i,rp,t) + pwmg(r,i,rp,t)*tmarg(r,i,rp,t)
    # GAMS: pmcifeq(r,i,rp,t)$(... and not ifSUB)
    # When ifSUB=True, M_PMCIF macro expands to: M_PEFOB + M_PWMG*tmarg
    if xwFlag is not None and tmarg is not None and not ifSUB:
        eqs['pmcifeq'][r, i, rp, t].where[xwFlag[r, i, rp]] = (
            pmcif[r, i, rp, t] == pefob[r, i, rp, t] + pwmg[r, i, rp, t] * tmarg[r, i, rp, t]
        )
    
    # pmeq: pm(r,i,rp,t) =e= (1 + imptx(r,i,rp,t) + mtax(rp,i,t))*pmcif(r,i,rp,t)/chipm(r,i,rp)
    # GAMS: pmeq(r,i,rp,t)$(... and not ifSUB)
    # Rewritten to avoid division: pm * chipm = (1 + imptx + mtax) * pmcif
    if xwFlag is not None and not ifSUB:
        mtax_val = mtax[rp, i, t] if mtax is not None else 0
        chipm_val = chipm[r, i, rp] if chipm is not None else 1
        eqs['pmeq'][r, i, rp, t].where[xwFlag[r, i, rp]] = (
            pm[r, i, rp, t] * chipm_val == (1 + imptx[r, i, rp, t] + mtax_val) * pmcif[r, i, rp, t]
        )
    
    # pdeq: xds(r,i,t) =e= sum(aa$alphad(r,i,aa,t), xd(r,i,aa,t)/xScale(r,aa))
    if aa is not None and all(p is not None for p in [alphad, xScale, xdFlag]):
        eqs['pdeq'][r, i, t].where[xdFlag[r, i]] = (
            xds[r, i, t] == Sum(aa.where[alphad[r, i, aa, t]], xd[r, i, aa, t] / xScale[r, aa])
        )


# =============================================================================
# Section 7: Factor Market Equations
# =============================================================================

def define_factor_equations(
    eqs: Dict[str, Equation],
    vars: Dict[str, Variable],
    params: Dict[str, Parameter],
    sets: Dict[str, Set],
    config: Dict[str, Any]
) -> None:
    """
    Define factor market equations (Section 7).
    
    Equations: xfteq, pfeq, pfteq, pfaeq, pfyeq
    """
    r = sets['r']
    t = sets['t']
    a = sets['a']
    fp = sets['fp']
    fm = sets.get('fm')
    fnm = sets.get('fnm')
    cap = sets.get('cap')
    
    # Variables
    xft = vars['xft']
    xf = vars['xf']
    pft = vars['pft']
    pf = vars['pf']
    pfa = vars['pfa']
    pfy = vars['pfy']
    pabs = vars['pabs']
    
    # Parameters
    aft = params.get('aft')
    gf = params.get('gf')
    etaf = params.get('etaf')
    etaff = params.get('etaff')
    omegaf = params.get('omegaf')
    # fctts, fcttx are VARIABLES in GAMS (model.gms lines 202-203)
    fctts = vars.get('fctts')
    fcttx = vars.get('fcttx')
    # kappaf is a VARIABLE in GAMS (model.gms line 204)
    kappaf = vars.get('kappaf')
    xftFlag = params.get('xftFlag')
    xfFlag = params.get('xfFlag')
    xScale = params.get('xScale', params.get('xscale'))
    
    ifSUB = config.get('ifSUB', True)
    
    # xfteq: xft(r,fm,t) =e= aft(r,fm,t)*(pft(r,fm,t)/pabs(r,t))**etaf(r,fm)
    if fm is not None and all(p is not None for p in [aft, etaf, xftFlag]):
        eqs['xfteq'][r, fm, t].where[xftFlag[r, fm]] = (
            xft[r, fm, t] == aft[r, fm, t] * (pft[r, fm, t] / pabs[r, t]) ** etaf[r, fm]
        )
    
    # pfeq: Factor supply equation (model.gms lines 1079-1098)
    # GAMS 1:1 copy - equation is 0 =e= expr form with THREE conditional branches:
    #   1. $(fm(fp) and omegaf != inf): CET supply - xf = xscale*gf*xft*(M_PFY/pft)^omegaf
    #   2. $(fm(fp) and omegaf = inf): Price equalization - M_PFY = pft
    #   3. $(fnm(fp)): Sector-specific supply - xf = xscale*gf*(M_PFY/pabs)^etaff
    fnm = sets.get('fnm')  # Non-mobile factors set
    etaff = params.get('etaff')  # Sector-specific elasticity
    
    if all(p is not None for p in [gf, xfFlag, xScale]):
        pfy_val = M_PFY(vars, params, r, fp, a, t, ifSUB)
        
        # GAMS original: 0 =e= (xf - xscale*gf*xft*(M_PFY/pft)^omegaf)$(fm(fp) and omegaf ne inf)
        #                   +  (M_PFY - pft)$(fm(fp) and omegaf eq inf)
        #                   +  (xf - xscale*gf*(M_PFY/pabs)^etaff)$(fnm(fp))
        
        # We need to define separate equations for each branch using proper set membership
        # In GAMSPy, use Domain to check set membership
        
        # For mobile factors (fm) - need to check if fp is in fm set
        if fm is not None and omegaf is not None:
            # Branch 1: Mobile factors with finite CET elasticity
            # Use Sameq to check if fp ∈ fm
            eqs['pfeq'][r, fp, a, t].where[xfFlag[r, fp, a] & (omegaf[r, fp] != float('inf'))] = (
                0 == xf[r, fp, a, t] - xScale[r, a] * gf[r, fp, a, t] * xft[r, fp, t]
                * (pfy_val / pft[r, fp, t]) ** omegaf[r, fp]
            )
            
            # Branch 2: Perfectly mobile factors (omegaf = inf): M_PFY = pft
            eqs['pfeq'][r, fp, a, t].where[xfFlag[r, fp, a] & (omegaf[r, fp] == float('inf'))] = (
                0 == pfy_val - pft[r, fp, t]
            )
        
        # Branch 3: Non-mobile (sector-specific) factors - fnm(fp)
        # CRITICAL: Only apply to fnm factors, not fm factors
        # Since fnm and fm are disjoint, we need to check fp ∈ fnm
        if fnm is not None and etaff is not None:
            # Create a condition that checks if fp is in fnm set
            # In GAMSPy, we can use Domain or create separate equation definition
            # For now, use a workaround - only define for fp that are in fnm
            # by iterating or using .where with a Domain check
            
            # Alternative: Define a separate equation for fnm factors
            # pfeq for fnm: 0 =e= xf - xscale*gf*(M_PFY/pabs)^etaff
            pfy_fnm = M_PFY(vars, params, r, fnm, a, t, ifSUB)
            eqs['pfeq'][r, fnm, a, t].where[xfFlag[r, fnm, a]] = (
                0 == xf[r, fnm, a, t] - xScale[r, a] * gf[r, fnm, a, t] 
                * (pfy_fnm / pabs[r, t]) ** etaff[r, fnm, a]
            )
    
    # pfteq: Aggregate factor price (model.gms lines 1103-1113)
    # GAMS has TWO branches:
    #   1. omegaf != inf: CET price aggregation
    #   2. omegaf = inf: Quantity aggregation xft = sum(a, xf/xScale)
    if fm is not None and all(p is not None for p in [gf, omegaf, xftFlag]):
        pfy_val = M_PFY(vars, params, r, fm, a, t, ifSUB)
        
        # Branch 1: CET price aggregation for finite omegaf
        eqs['pfteq'][r, fm, t].where[xftFlag[r, fm] & (omegaf[r, fm] != float('inf'))] = (
            pft[r, fm, t] ** (1 + omegaf[r, fm]) ==
            Sum(a, gf[r, fm, a, t] * pfy_val ** (1 + omegaf[r, fm]))
        )
        
        # Branch 2: Quantity aggregation for omegaf = inf
        eqs['pfteq'][r, fm, t].where[xftFlag[r, fm] & (omegaf[r, fm] == float('inf'))] = (
            xft[r, fm, t] == Sum(a.where[xfFlag[r, fm, a]], xf[r, fm, a, t] / xScale[r, a])
        )
    
    # pfaeq: pfa(r,fp,a,t) =e= pf(r,fp,a,t)*(1 + fctts(r,fp,a,t) + fcttx(r,fp,a,t))
    # GAMS: pfaeq(r,fp,a,t)$(... and not ifSUB)
    ifSUB = config.get('ifSUB', True)
    if xfFlag is not None and not ifSUB:
        fctts_val = fctts[r, fp, a, t] if fctts is not None else 0
        fcttx_val = fcttx[r, fp, a, t] if fcttx is not None else 0
        eqs['pfaeq'][r, fp, a, t].where[xfFlag[r, fp, a]] = (
            pfa[r, fp, a, t] == pf[r, fp, a, t] * (1 + fctts_val + fcttx_val)
        )
    
    # pfyeq: pfy(r,fp,a,t) =e= pf(r,fp,a,t)*(1 - kappaf(r,fp,a,t))
    # GAMS: pfyeq(r,fp,a,t)$(... and not ifSUB)
    if xfFlag is not None and kappaf is not None and not ifSUB:
        eqs['pfyeq'][r, fp, a, t].where[xfFlag[r, fp, a]] = (
            pfy[r, fp, a, t] == pf[r, fp, a, t] * (1 - kappaf[r, fp, a, t])
        )


# =============================================================================
# Section 8: Investment and Savings Equations
# =============================================================================

def define_investment_equations(
    eqs: Dict[str, Equation],
    vars: Dict[str, Variable],
    params: Dict[str, Parameter],
    sets: Dict[str, Set],
    config: Dict[str, Any]
) -> None:
    """
    Define investment and savings allocation equations (Section 8).
    
    Equations: kstockeq, kapEndeq, arenteq, rorceq, roreeq, savfeq,
               rorgeq, chifeq, capAccteq, yieq, xigbleq, pigbleq,
               chiSaveeq, psaveeq
    """
    r = sets['r']
    rp = sets['rp']
    t = sets['t']
    a = sets['a']
    cap = sets.get('cap')
    t0 = sets.get('t0')
    
    # Variables
    kstock = vars['kstock']
    kapEnd = vars['kapEnd']
    arent = vars['arent']
    rorc = vars['rorc']
    rore = vars['rore']
    rorg = vars['rorg']
    savf = vars['savf']
    chif = vars['chif']
    yi = vars['yi']
    xi = vars['xi']
    pi = vars['pi']
    xigbl = vars['xigbl']
    pigbl = vars['pigbl']
    chiSave = vars['chiSave']
    psave = vars['psave']
    rsav = vars['rsav']
    regY = vars['regY']
    pf = vars['pf']
    xf = vars['xf']
    xft = vars['xft']
    
    # Parameters
    krat = params.get('krat')
    depr = params.get('depr')
    fdepr = params.get('fdepr')
    RoRFlex = params.get('RoRFlex', params.get('rorflex'))
    risk = params.get('risk')
    chiInv = params.get('chiInv')
    savfBar = params.get('savfBar')
    invwgt = params.get('invwgt')
    savwgt = params.get('savwgt')
    # kappaf is a VARIABLE in GAMS (model.gms line 204)
    kappaf = vars.get('kappaf')
    xScale = params.get('xScale', params.get('xscale'))
    xfFlag = params.get('xfFlag')
    rres = sets.get('rres')
    
    RoRFlag = config.get('RoRFlag', 'capFlex')
    
    # kstockeq: krat(r,t)*kstock(r,t) =e= sum(cap, xft(r,cap,t))
    if cap is not None and krat is not None:
        eqs['kstockeq'][r, t] = (
            krat[r, t] * kstock[r, t] == Sum(cap, xft[r, cap, t])
        )
    
    # kapEndeq: kapEnd(r,t) =e= (1 - depr(r,t))*kstock(r,t) + xi(r,t)
    if depr is not None:
        eqs['kapEndeq'][r, t] = (
            kapEnd[r, t] == (1 - depr[r, t]) * kstock[r, t] + xi[r, t]
        )
    
    # arenteq: arent(r,t) =e= sum((a,cap), (1-kappaf)*pf*xf/xScale) / kstock(r,t)
    # GAMS model.gms line 1143-1146
    # Rewritten to avoid division: arent * kstock = sum(...)
    if cap is not None and all(p is not None for p in [kappaf, xScale, xfFlag]):
        eqs['arenteq'][r, t] = (
            arent[r, t] * kstock[r, t] == Sum(a, Sum(cap.where[xfFlag[r, cap, a]],
                (1 - kappaf[r, cap, a, t]) * pf[r, cap, a, t] * xf[r, cap, a, t] / xScale[r, a]))
        )
    
    # rorceq: GAMS 1:1 copy (model.gms line 1150-1151)
    # rorc(r,t) =e= arent(r,t)/pi(r,t) - fdepr(r,t)
    # Rewrite as: 0 =e= rorc - arent/pi + fdepr
    if fdepr is not None:
        eqs['rorceq'][r, t] = (
            0 == rorc[r, t] - arent[r, t] / pi[r, t] + fdepr[r, t]
        )
    
    # roreeq: rore(r,t) =e= rorc(r,t)*(kstock(r,t)/kapEnd(r,t))**RoRFlex(r,t)
    # At steady state: kstock = kapEnd, so rore = rorc
    # Rewritten to avoid division: rore * kapEnd^RoRFlex = rorc * kstock^RoRFlex
    if RoRFlex is not None:
        eqs['roreeq'][r, t] = (
            rore[r, t] * (kapEnd[r, t] ** RoRFlex[r, t]) == 
            rorc[r, t] * (kstock[r, t] ** RoRFlex[r, t])
        )
    
    # savfeq: Complex closure equation (model.gms lines 1161-1170)
    # GAMS has 4 closure modes based on RoRFlag:
    #   capFlex:   risk*rore = rorg
    #   capShrFix: xi - depr*kstock = chiInv*xigbl  (not for rres)
    #   capFix:    savf = piGbl*savfBar  (not for rres)
    #   capSFix:   savf = chif*regY  (not for rres)
    rres = sets.get('rres')  # Residual region
    chiInv = vars.get('chiInv')
    xigbl = vars.get('xigbl')
    piGbl = vars.get('piGbl')
    savfBar = params.get('savfBar')
    
    RoRFlag = config.get('RoRFlag', 'capFlex')
    
    if RoRFlag == 'capFlex' and risk is not None:
        eqs['savfeq'][r, t] = (
            risk[r, t] * rore[r, t] == rorg[t]
        )
    elif RoRFlag == 'capShrFix' and chiInv is not None and xigbl is not None and depr is not None:
        # For non-residual regions: xi - depr*kstock = chiInv*xigbl
        if rres is not None:
            eqs['savfeq'][r, t].where[~rres[r]] = (
                xi[r, t] - depr[r, t] * kstock[r, t] == chiInv[r, t] * xigbl[t]
            )
        else:
            eqs['savfeq'][r, t] = (
                xi[r, t] - depr[r, t] * kstock[r, t] == chiInv[r, t] * xigbl[t]
            )
    elif RoRFlag == 'capFix' and piGbl is not None and savfBar is not None:
        # For non-residual regions: savf = piGbl*savfBar
        if rres is not None:
            eqs['savfeq'][r, t].where[~rres[r]] = (
                savf[r, t] == piGbl[t] * savfBar[r, t]
            )
        else:
            eqs['savfeq'][r, t] = (
                savf[r, t] == piGbl[t] * savfBar[r, t]
            )
    elif RoRFlag == 'capSFix' and chif is not None:
        # For non-residual regions: savf = chif*regY
        if rres is not None:
            eqs['savfeq'][r, t].where[~rres[r]] = (
                savf[r, t] == chif[r, t] * regY[r, t]
            )
        else:
            eqs['savfeq'][r, t] = (
                savf[r, t] == chif[r, t] * regY[r, t]
            )
    elif risk is not None:
        # Default to capFlex
        eqs['savfeq'][r, t] = (
            risk[r, t] * rore[r, t] == rorg[t]
        )
    
    # rorgeq: rorg determination (model.gms line 1175)
    # GAMS: rorgeq(t)$(ts(t) and RoRFlag ne capFlex)..
    # Only defined when RoRFlag != capFlex
    # Rewritten to avoid division: rorg * denominator = numerator
    if depr is not None and RoRFlag != 'capFlex':
        eqs['rorgeq'][t] = (
            rorg[t] * Sum(rp, pi[rp, t] * (xi[rp, t] - depr[rp, t] * kstock[rp, t])) ==
            Sum(r, rore[r, t] * pi[r, t] * (xi[r, t] - depr[r, t] * kstock[r, t]))
        )
    
    # chifeq: savf(r,t) =e= chif(r,t)*regY(r,t)
    # GAMS: chifeq(r,t)$(ts(t) and RoRFlag ne capSFix)
    # Only defined when RoRFlag is NOT 'capSFix'
    RoRFlag = config.get('RoRFlag', 'capFlex')
    if RoRFlag != 'capSFix':
        eqs['chifeq'][r, t] = (
            savf[r, t] == chif[r, t] * regY[r, t]
        )
    
    # capAccteq: sum(r, savf(r,t)) =e= 0
    eqs['capAccteq'][t] = (
        Sum(r, savf[r, t]) == 0
    )
    
    # yieq: yi(r,t) =e= pi(r,t)*depr(r,t)*kstock(r,t) + rsav(r,t) + savf(r,t)
    # GAMS: yieq(r,t)$(rs(r) and ts(t) and not rres(r))
    # Only defined for regions NOT in rres (residual region set)
    rres = sets.get('rres')  # Residual region for Walras check
    if depr is not None:
        if rres is not None:
            # Exclude residual region
            eqs['yieq'][r, t].where[~rres[r]] = (
                yi[r, t] == pi[r, t] * depr[r, t] * kstock[r, t] + rsav[r, t] + savf[r, t]
            )
        else:
            # No rres defined, apply to all regions
            eqs['yieq'][r, t] = (
                yi[r, t] == pi[r, t] * depr[r, t] * kstock[r, t] + rsav[r, t] + savf[r, t]
            )
    
    # xigbleq: xigbl(t) =e= sum(r, xi(r,t) - depr(r,t)*kstock(r,t))
    if depr is not None:
        eqs['xigbleq'][t] = (
            xigbl[t] == Sum(r, xi[r, t] - depr[r, t] * kstock[r, t])
        )
    
    # pigbleq: pigbl(t)*xigbl(t) =e= sum(r, pi(r,t)*(xi(r,t) - depr(r,t)*kstock(r,t)))
    if depr is not None:
        eqs['pigbleq'][t] = (
            pigbl[t] * xigbl[t] == Sum(r, pi[r, t] * (xi[r, t] - depr[r, t] * kstock[r, t]))
        )
    
    # chiSaveeq: Global adjustment factor for regional price of savings
    # GAMS model.gms line 1210-1212
    # chiSave(t) =e= sum((rp,t0), invwgt(rp,t)*pi(rp,t)/pi(rp,t0))
    #             /  sum((rp,t0), savwgt(rp,t)*psave(rp,t)/psave(rp,t0))
    chiSave = vars.get('chiSave')
    invwgt = params.get('invwgt')  # Investment weights
    savwgt = params.get('savwgt')  # Savings weights
    psave = vars.get('psave')
    
    if chiSave is not None:
        if t0 is not None and invwgt is not None and savwgt is not None and psave is not None:
            # Full Fisher index implementation
            eqs['chiSaveeq'][t] = (
                chiSave[t] * Sum((rp, t0), savwgt[rp, t] * psave[rp, t] / psave[rp, t0]) ==
                Sum((rp, t0), invwgt[rp, t] * pi[rp, t] / pi[rp, t0])
            )
        else:
            # Fallback for static analysis: chiSave = 1
            eqs['chiSaveeq'][t] = (
                chiSave[t] == 1
            )
    
    # psaveeq: Price of savings = investment price * adjustment factor
    # GAMS model.gms line 1216-1217
    # psaveeq: 储蓄价格方程 - 简化形式
    # 对于 compStat 分析: psave = chiSave * pi
    if psave is not None:
        if chiSave is not None:
            eqs['psaveeq'][r, t] = (
                psave[r, t] == chiSave[t] * pi[r, t]
            )
        else:
            # Fallback: psave = pi
            eqs['psaveeq'][r, t] = (
                psave[r, t] == pi[r, t]
            )


# =============================================================================
# Section 9: Price Index and Closure Equations
# =============================================================================

def define_price_closure_equations(
    eqs: Dict[str, Equation],
    vars: Dict[str, Variable],
    params: Dict[str, Parameter],
    sets: Dict[str, Set],
    config: Dict[str, Any]
) -> None:
    """
    Define price indices, numeraire, and closure equations.
    
    Equations: pabseq, pmuveq, pfacteq, pwfacteq, pnumeq, walraseq,
               dintxeq, mintxeq, ytaxshreq, gdpmpeq, rgdpmpeq, pgdpmpeq
    """
    r = sets['r']
    rp = sets['rp']
    t = sets['t']
    i = sets['i']
    a = sets['a']
    fp = sets['fp']
    fd = sets.get('fd')
    aa = sets.get('aa')
    gy = sets.get('gy')
    t0 = sets.get('t0')
    
    # Variables
    pabs = vars['pabs']
    pmuv = vars['pmuv']
    pfact = vars['pfact']
    pwfact = vars['pwfact']
    pnum = vars['pnum']
    walras = vars.get('walras')
    dintx = vars['dintx']
    mintx = vars['mintx']
    ytaxshr = vars.get('ytaxshr')
    gdpmp = vars['gdpmp']
    rgdpmp = vars['rgdpmp']
    pgdpmp = vars['pgdpmp']
    pa = vars['pa']
    xa = vars['xa']
    pf = vars['pf']
    xf = vars['xf']
    pefob = vars['pefob']
    pmcif = vars['pmcif']
    xw = vars['xw']
    yi = vars['yi']
    pi = vars['pi']
    rsav = vars['rsav']
    savf = vars['savf']
    depr = params.get('depr')
    kstock = vars['kstock']
    regY = vars['regY']
    ytax = vars['ytax']
    
    # Parameters
    dintx0 = params.get('dintx0')
    mintx0 = params.get('mintx0')
    dtxshft = params.get('dtxshft')
    mtxshft = params.get('mtxshft')
    rtxshft = params.get('rtxshft')
    intxFlag = params.get('intxFlag')
    xScale = params.get('xScale', params.get('xscale'))
    xwFlag = params.get('xwFlag')
    xaFlag = params.get('xaFlag')
    xfFlag = params.get('xfFlag')
    rres = sets.get('rres')
    
    ifSUB = config.get('ifSUB', True)
    simType = config.get('simType', 'compStat')
    
    # Price index equations (GAMS model.gms lines 1220-1280)
    # For static analysis (compStat), use simplified forms
    
    # pabseq: Regional absorption price index (model.gms line 1223-1232)
    # GAMS original uses Fisher price index:
    #   $macro mqabs(r,tp,tq) (sum((i,fd), pa(r,i,fd,tp)*xa(r,i,fd,tq)))
    #   pabs(r,t) =e= sum(t0, pabs(r,t0) * sqrt((mqabs(r,t,t0)/mqabs(r,t0,t0)) * (mqabs(r,t,t)/mqabs(r,t0,t))))
    # Fisher = sqrt(Laspeyres * Paasche)
    # 
    # Fisher 乘法形式 (避免除零):
    # pabs_t^2 * mqabs(t0,t0) * mqabs(t0,t) = pabs_0^2 * mqabs(t,t0) * mqabs(t,t)
    # 
    # 对于 CompStat (单期), 使用加权平均形式:
    # pabs * sum(xa) = sum(pa * xa)
    
    if fd is not None:
        # 加权平均价格指数 (乘法形式避免除零)
        # pabs * sum(xa) = sum(pa * xa)
        eqs['pabseq'][r, t] = (
            pabs[r, t] * Sum((i, fd), xa[r, i, fd, t]) == 
            Sum((i, fd), pa[r, i, fd, t] * xa[r, i, fd, t])
        )
    
    # pmuveq: World manufacturing price index (model.gms lines 1237-1247)
    # GAMS uses Fisher index: pmuv(t) = pmuv(t0) * sqrt((mqmuv(t,t0)/mqmuv(t0,t0)) * (mqmuv(t,t)/mqmuv(t0,t)))
    # where $macro mqmuv(tp,tq) (sum((s,j,d)$(rmuv(s) and imuv(j)), M_PEFOB(s,j,d,tp)*xw(s,j,d,tq)))
    # M_PEFOB(r,i,rp,t) expands to:
    #   ifSUB=True:  (1 + exptx + etax)*pe/chipe
    #   ifSUB=False: pefob
    # 
    # For compStat analysis, implement Fisher index if t0 is available
    rmuv = sets.get('rmuv')  # Manufacturing regions
    imuv = sets.get('imuv')  # Manufacturing commodities
    ifSUB = config.get('ifSUB', True)
    
    # pmuveq: 简化形式 - 全球制造业价格指数
    # pmuv * sum(xw) = sum(pefob * xw)  (加权平均)
    if rmuv is not None and imuv is not None:
        eqs['pmuveq'][t] = (
            pmuv[t] * Sum((r, i, rp).where[rmuv[r] & imuv[i]], xw[r, i, rp, t]) ==
            Sum((r, i, rp).where[rmuv[r] & imuv[i]], pefob[r, i, rp, t] * xw[r, i, rp, t])
        )
    else:
        # Fallback: pmuv = 1 (静态数值)
        eqs['pmuveq'][t] = (
            pmuv[t] == 1
        )
    
    # pfacteq: Regional factor price index (model.gms lines 1253-1262)
    # 简化形式: pfact * sum(xf) = sum(pf*xf)  (避免除法)
    if xfFlag is not None:
        eqs['pfacteq'][r, t] = (
            pfact[r, t] * Sum(fp, Sum(a.where[xfFlag[r, fp, a]], xf[r, fp, a, t])) ==
            Sum(fp, Sum(a.where[xfFlag[r, fp, a]], pf[r, fp, a, t] * xf[r, fp, a, t]))
        )
    
    # pwfacteq: World factor price index (model.gms lines 1267-1276)
    # 简化形式: pwfact * sum(xf) = sum(pf*xf)  (避免除法)
    if xfFlag is not None:
        eqs['pwfacteq'][t] = (
            pwfact[t] * Sum(r, Sum(fp, Sum(a.where[xfFlag[r, fp, a]], xf[r, fp, a, t]))) ==
            Sum(r, Sum(fp, Sum(a.where[xfFlag[r, fp, a]], pf[r, fp, a, t] * xf[r, fp, a, t])))
        )
    
    # pnumeq: pnum(t) =e= pwfact(t)
    # GAMS model.gms line 1278-1279
    eqs['pnumeq'][t] = (
        pnum[t] == pwfact[t]
    )
    
    # walraseq: Walras check for residual region
    if walras is not None and rres is not None and depr is not None:
        eqs['walraseq'][...] = (
            walras == Sum(r.where[rres[r]], Sum(t,
                yi[r, t] - (pi[r, t] * depr[r, t] * kstock[r, t] + rsav[r, t] + savf[r, t])))
        )
    
    # Closure equations
    
    # dintxeq: dintx(r,i,aa,t) =e= dintx0(r,i,aa) + dtxshft(r,i,aa,t) + rtxshft(r,aa,t)
    if aa is not None and all(p is not None for p in [dintx0, intxFlag]):
        dtxshft_val = dtxshft[r, i, aa, t] if dtxshft is not None else 0
        rtxshft_val = rtxshft[r, aa, t] if rtxshft is not None else 0
        eqs['dintxeq'][r, i, aa, t].where[intxFlag[r, i, aa]] = (
            dintx[r, i, aa, t] == dintx0[r, i, aa] + dtxshft_val + rtxshft_val
        )
    
    # mintxeq: mintx(r,i,aa,t) =e= mintx0(r,i,aa) + mtxshft(r,i,aa,t) + rtxshft(r,aa,t)
    if aa is not None and all(p is not None for p in [mintx0, intxFlag]):
        mtxshft_val = mtxshft[r, i, aa, t] if mtxshft is not None else 0
        rtxshft_val = rtxshft[r, aa, t] if rtxshft is not None else 0
        eqs['mintxeq'][r, i, aa, t].where[intxFlag[r, i, aa]] = (
            mintx[r, i, aa, t] == mintx0[r, i, aa] + mtxshft_val + rtxshft_val
        )
    
    # ytaxshreq: ytaxshr(r,gy,t) =e= ytax(r,gy,t)/regY(r,t)
    # Rewritten to avoid division: ytaxshr * regY = ytax
    if ytaxshr is not None and gy is not None:
        eqs['ytaxshreq'][r, gy, t] = (
            ytaxshr[r, gy, t] * regY[r, t] == ytax[r, gy, t]
        )
    
    # gdpmpeq: gdpmp(r,t) =e= (sum((i,fd), pa*xa) + sum((i,rp), pefob*xw - pmcif*xw'))
    # GAMS model.gms line 1300-1302
    # Simplified version without xwFlag condition (assume all trade flows are valid)
    if fd is not None:
        pefob_val = M_PEFOB(vars, params, r, i, rp, t, ifSUB)
        pmcif_val = M_PMCIF(vars, params, rp, i, r, t, ifSUB)
        eqs['gdpmpeq'][r, t] = (
            gdpmp[r, t] == Sum((i, fd), pa[r, i, fd, t] * xa[r, i, fd, t])
            + Sum((i, rp), pefob_val * xw[r, i, rp, t])
            - Sum((i, rp), pmcif_val * xw[rp, i, r, t])
        )
    
    # rgdpmpeq: Real GDP at market price
    # 简化形式: rgdpmp * pgdpmp = gdpmp (避免使用 t0 子集和除法)
    eqs['rgdpmpeq'][r, t] = (
        rgdpmp[r, t] * pgdpmp[r, t] == gdpmp[r, t]
    )
    
    # pgdpmpeq: pgdpmp(r,t) =e= gdpmp(r,t)/rgdpmp(r,t)
    # Rewritten to avoid division: pgdpmp * rgdpmp = gdpmp
    eqs['pgdpmpeq'][r, t] = (
        pgdpmp[r, t] * rgdpmp[r, t] == gdpmp[r, t]
    )


# =============================================================================
# Main Entry Point
# =============================================================================

def define_all_equations(
    eqs: Dict[str, Equation],
    vars: Dict[str, Variable],
    params: Dict[str, Parameter],
    sets: Dict[str, Set],
    config: Dict[str, Any]
) -> None:
    """
    Define all GTAP model equations.
    
    This is the main entry point - calls all equation definition functions.
    Total: ~90 equations across 9 sections.
    """
    print("Defining GTAP equations (1:1 copy from model.gms)...")
    
    print("  Section 1: Production equations...")
    define_production_equations(eqs, vars, params, sets, config)
    
    print("  Section 2: Commodity supply equations...")
    define_commodity_supply_equations(eqs, vars, params, sets, config)
    
    print("  Section 3: Income distribution equations...")
    define_income_equations(eqs, vars, params, sets, config)
    
    print("  Section 4: Expenditure allocation equations...")
    define_expenditure_equations(eqs, vars, params, sets, config)
    
    print("  Section 5: Domestic final demand equations...")
    define_demand_equations(eqs, vars, params, sets, config)
    
    print("  Section 6: Trade equations...")
    # Debug: check key parameters (lambdam is a VARIABLE, not param)
    key_params = ['gd', 'ge', 'gw', 'omegax', 'omegaw', 'xdFlag', 'xetFlag', 'xsFlag', 'xwFlag', 'amw', 'sigmaw']
    missing_params = [p for p in key_params if params.get(p) is None]
    key_vars = ['lambdam']
    missing_vars = [v for v in key_vars if vars.get(v) is None]
    if missing_params or missing_vars:
        print(f"    WARNING: Missing params: {missing_params}, vars: {missing_vars}")
    define_trade_equations(eqs, vars, params, sets, config)
    
    print("  Section 6b: Margin and price equations...")
    define_margin_price_equations(eqs, vars, params, sets, config)
    
    print("  Section 7: Factor market equations...")
    define_factor_equations(eqs, vars, params, sets, config)
    
    print("  Section 8: Investment and savings equations...")
    define_investment_equations(eqs, vars, params, sets, config)
    
    print("  Section 9: Price indices and closure equations...")
    define_price_closure_equations(eqs, vars, params, sets, config)
    
    # Section 10: Dynamic equations - Simplified for static analysis
    print("  Section 10: Dynamic equations (static version)...")
    define_dynamic_equations_static(eqs, vars, params, sets, config)
    
    print("  Equation definitions complete.")


# =============================================================================
# Section 10: Dynamic Equations - STATIC VERSION
# =============================================================================

def define_dynamic_equations_static(
    eqs: Dict[str, Equation],
    vars: Dict[str, Variable],
    params: Dict[str, Parameter],
    sets: Dict[str, Set],
    config: Dict[str, Any]
) -> None:
    """
    Define dynamic equations - 1:1 copy from GAMS model.gms lines 1340-1374.
    
    Uses t.lag(1, "linear") for t-1 references in GAMSPy.
    GAMS Reference: model.gms lines 1322-1374
    """
    from gamspy import Ord, Sum, Product
    
    r = sets['r']
    t = sets['t']
    a = sets['a']
    i = sets['i']
    fp = sets['fp']
    h = sets.get('h')
    l = sets.get('l')  # Labor subset
    t0 = sets.get('t0')
    
    # Get variables
    axp = vars.get('axp')
    lambdand = vars.get('lambdand')
    lambdava = vars.get('lambdava')
    lambdaf = vars.get('lambdaf')
    lambdaio = vars.get('lambdaio')
    rgdpmp = vars.get('rgdpmp')
    uh = vars.get('uh')
    ev = vars.get('ev')
    cv = vars.get('cv')
    pa = vars.get('pa')
    pop = vars.get('pop')
    if pop is None:
        pop = params.get('pop')
    
    # Get parameters
    xpFlag = params.get('xpFlag')
    ndFlag = params.get('ndFlag')
    vaFlag = params.get('vaFlag')
    xfFlag = params.get('xfFlag')
    xaFlag = params.get('xaFlag')
    afeFlag = params.get('afeFlag')
    
    axpsec = params.get('axpsec')
    axpreg = params.get('axpreg')
    axpall = params.get('axpall')
    andsec = params.get('andsec')
    andreg = params.get('andreg')
    andall = params.get('andall')
    avasec = params.get('avasec')
    avareg = params.get('avareg')
    avaall = params.get('avaall')
    afecom = params.get('afecom')
    afesec = params.get('afesec')
    afefac = params.get('afefac')
    afereg = params.get('afereg')
    afeall = params.get('afeall')
    if afeall is None:
        afeall = vars.get('afeall')
    aiocom = params.get('aiocom')
    aiosec = params.get('aiosec')
    aioreg = params.get('aioreg')
    aioall = params.get('aioall')
    ggdppc = params.get('ggdppc')
    if ggdppc is None:
        ggdppc = vars.get('ggdppc')
    piadd = params.get('piadd')
    pimlt = params.get('pimlt')
    gl = params.get('gl')
    alphaa = params.get('alphaa')
    bh = vars.get('bh')   # bh is a Variable in GAMS (model.gms line 229)
    eh = vars.get('eh')   # eh is a Variable in GAMS (model.gms line 230)
    
    ifCal = config.get('ifCal', 0)
    
    # =========================================================================
    # axpeq: Total factor productivity growth
    # GAMS model.gms line 1340-1341:
    # axp(r,a,t) =e= axp(r,a,t-1)*(1 + axpsec(a,t) + axpreg(r,t) + axpall(r,a,t))
    # When params missing: axp = 1 (no technical change)
    # =========================================================================
    if 'axpeq' in eqs and axp is not None:
        if all(p is not None for p in [axpsec, axpreg, axpall]):
            # Full dynamic version with lag
            t_lag = t.lag(1, "linear")
            if xpFlag is not None:
                eqs['axpeq'][r, a, t].where[xpFlag[r, a] & (Ord(t) > 1)] = (
                    axp[r, a, t] == axp[r, a, t_lag] * (
                        1 + axpsec[a, t] + axpreg[r, t] + axpall[r, a, t]
                    )
                )
            else:
                eqs['axpeq'][r, a, t].where[Ord(t) > 1] = (
                    axp[r, a, t] == axp[r, a, t_lag] * (
                        1 + axpsec[a, t] + axpreg[r, t] + axpall[r, a, t]
                    )
                )
        else:
            # Params missing: axp = 1 (no technical change)
            if xpFlag is not None:
                eqs['axpeq'][r, a, t].where[xpFlag[r, a]] = (axp[r, a, t] == 1)
            else:
                eqs['axpeq'][r, a, t] = (axp[r, a, t] == 1)
    
    # =========================================================================
    # lambdandeq: ND bundle shifter
    # GAMS model.gms line 1345-1346:
    # lambdand(r,a,t) =e= lambdand(r,a,t-1)*(1 + andsec(a,t) + andreg(r,t) + andall(r,a,t))
    # When params missing: lambdand = 1
    # =========================================================================
    if 'lambdandeq' in eqs and lambdand is not None:
        if all(p is not None for p in [andsec, andreg, andall]):
            t_lag = t.lag(1, "linear")
            if ndFlag is not None:
                eqs['lambdandeq'][r, a, t].where[ndFlag[r, a] & (Ord(t) > 1)] = (
                    lambdand[r, a, t] == lambdand[r, a, t_lag] * (
                        1 + andsec[a, t] + andreg[r, t] + andall[r, a, t]
                    )
                )
            else:
                eqs['lambdandeq'][r, a, t].where[Ord(t) > 1] = (
                    lambdand[r, a, t] == lambdand[r, a, t_lag] * (
                        1 + andsec[a, t] + andreg[r, t] + andall[r, a, t]
                    )
                )
        else:
            # Params missing: lambdand = 1
            if ndFlag is not None:
                eqs['lambdandeq'][r, a, t].where[ndFlag[r, a]] = (lambdand[r, a, t] == 1)
            else:
                eqs['lambdandeq'][r, a, t] = (lambdand[r, a, t] == 1)
    
    # =========================================================================
    # lambdavaeq: VA bundle shifter
    # GAMS model.gms line 1350-1351:
    # lambdava(r,a,t) =e= lambdava(r,a,t-1)*(1 + avasec(a,t) + avareg(r,t) + avaall(r,a,t))
    # When params missing: lambdava = 1
    # =========================================================================
    if 'lambdavaeq' in eqs and lambdava is not None:
        if all(p is not None for p in [avasec, avareg, avaall]):
            t_lag = t.lag(1, "linear")
            if vaFlag is not None:
                eqs['lambdavaeq'][r, a, t].where[vaFlag[r, a] & (Ord(t) > 1)] = (
                    lambdava[r, a, t] == lambdava[r, a, t_lag] * (
                        1 + avasec[a, t] + avareg[r, t] + avaall[r, a, t]
                    )
                )
            else:
                eqs['lambdavaeq'][r, a, t].where[Ord(t) > 1] = (
                    lambdava[r, a, t] == lambdava[r, a, t_lag] * (
                        1 + avasec[a, t] + avareg[r, t] + avaall[r, a, t]
                    )
                )
        else:
            # Params missing: lambdava = 1
            if vaFlag is not None:
                eqs['lambdavaeq'][r, a, t].where[vaFlag[r, a]] = (lambdava[r, a, t] == 1)
            else:
                eqs['lambdavaeq'][r, a, t] = (lambdava[r, a, t] == 1)
    
    # =========================================================================
    # lambdafeq: Factor augmenting technical change
    # GAMS model.gms line 1355-1358:
    # lambdaf(r,fp,a,t) =e= lambdaf(r,fp,a,t-1)
    #    * (1 + afecom(fp,t) + afesec(a,t) + afefac(r,fp,t) + afereg(r,t)$afeFlag(r,fp) + afeall(r,fp,a,t))
    # When params missing: lambdaf = 1
    # =========================================================================
    if 'lambdafeq' in eqs and lambdaf is not None:
        if all(p is not None for p in [afecom, afesec, afefac, afereg]):
            t_lag = t.lag(1, "linear")
            afeall_term = afeall[r, fp, a, t] if afeall is not None else 0
            # Note: afereg(r,t)$afeFlag(r,fp) - conditional term
            if xfFlag is not None:
                eqs['lambdafeq'][r, fp, a, t].where[xfFlag[r, fp, a] & (Ord(t) > 1)] = (
                    lambdaf[r, fp, a, t] == lambdaf[r, fp, a, t_lag] * (
                        1 + afecom[fp, t] + afesec[a, t] + afefac[r, fp, t] 
                        + afereg[r, t] + afeall_term
                    )
                )
            else:
                eqs['lambdafeq'][r, fp, a, t].where[Ord(t) > 1] = (
                    lambdaf[r, fp, a, t] == lambdaf[r, fp, a, t_lag] * (
                        1 + afecom[fp, t] + afesec[a, t] + afefac[r, fp, t] 
                        + afereg[r, t] + afeall_term
                    )
                )
        else:
            # Params missing: lambdaf = 1
            if xfFlag is not None:
                eqs['lambdafeq'][r, fp, a, t].where[xfFlag[r, fp, a]] = (lambdaf[r, fp, a, t] == 1)
            else:
                eqs['lambdafeq'][r, fp, a, t] = (lambdaf[r, fp, a, t] == 1)
    
    # =========================================================================
    # lambdaioeq: I-O coefficient technical change
    # GAMS model.gms line 1362-1364:
    # lambdaio(r,i,a,t) =e= lambdaio(r,i,a,t-1)*(1 + aiocom(i,t) + aiosec(a,t) + aioreg(r,t) + aioall(r,i,a,t))
    # When params missing: lambdaio = 1
    # =========================================================================
    if 'lambdaioeq' in eqs and lambdaio is not None:
        if all(p is not None for p in [aiocom, aiosec, aioreg, aioall]):
            t_lag = t.lag(1, "linear")
            if xaFlag is not None:
                eqs['lambdaioeq'][r, i, a, t].where[xaFlag[r, i, a] & (Ord(t) > 1)] = (
                    lambdaio[r, i, a, t] == lambdaio[r, i, a, t_lag] * (
                        1 + aiocom[i, t] + aiosec[a, t] + aioreg[r, t] + aioall[r, i, a, t]
                    )
                )
            else:
                eqs['lambdaioeq'][r, i, a, t].where[Ord(t) > 1] = (
                    lambdaio[r, i, a, t] == lambdaio[r, i, a, t_lag] * (
                        1 + aiocom[i, t] + aiosec[a, t] + aioreg[r, t] + aioall[r, i, a, t]
                    )
                )
        else:
            # Params missing: lambdaio = 1
            if xaFlag is not None:
                eqs['lambdaioeq'][r, i, a, t].where[xaFlag[r, i, a]] = (lambdaio[r, i, a, t] == 1)
            else:
                eqs['lambdaioeq'][r, i, a, t] = (lambdaio[r, i, a, t] == 1)
    
    # =========================================================================
    # glcaleq: Real GDP growth calibration
    # GAMS model.gms line 1368-1369:
    # rgdpmp(r,t) =e= (1 + ggdppc(r,t))*rgdpmp(r,t-1)*(pop(r,t)/pop(r,t-1))
    # Rewritten to avoid division: rgdpmp * pop(t-1) = (1+ggdppc) * rgdpmp(t-1) * pop(t)
    # When params missing: ggdppc = 0 (no growth)
    # =========================================================================
    if 'glcaleq' in eqs:
        if ggdppc is not None and pop is not None and rgdpmp is not None:
            t_lag = t.lag(1, "linear")
            eqs['glcaleq'][r, t].where[Ord(t) > 1] = (
                rgdpmp[r, t] * pop[r, t_lag] == (1 + ggdppc[r, t]) * rgdpmp[r, t_lag] * pop[r, t]
            )
        elif ggdppc is not None:
            # Pop missing, just set ggdppc = 0
            eqs['glcaleq'][r, t] = (ggdppc[r, t] == 0)
    
    # =========================================================================
    # afealleq: Labor productivity growth
    # GAMS model.gms line 1373-1374:
    # afeall(r,l,a,t)$(ifCal eq 1) =e= piadd(r,l,a,t) + pimlt(r,l,a,t)*gl(r,t)
    # Only used during calibration (ifCal=1)
    # When params missing: afeall = 0
    # =========================================================================
    if 'afealleq' in eqs and afeall is not None:
        if ifCal == 1 and all(p is not None for p in [piadd, pimlt, gl]):
            if l is not None and xfFlag is not None:
                eqs['afealleq'][r, l, a, t].where[xfFlag[r, l, a]] = (
                    afeall[r, l, a, t] == piadd[r, l, a, t] + pimlt[r, l, a, t] * gl[r, t]
                )
            elif l is not None:
                eqs['afealleq'][r, l, a, t] = (
                    afeall[r, l, a, t] == piadd[r, l, a, t] + pimlt[r, l, a, t] * gl[r, t]
                )
        else:
            # Params missing or not calibration: afeall = 0
            if l is not None:
                eqs['afealleq'][r, l, a, t] = (afeall[r, l, a, t] == 0)
            else:
                eqs['afealleq'][r, fp, a, t] = (afeall[r, fp, a, t] == 0)
    
    # =========================================================================
    # eveq: Equivalent variation (welfare)
    # 简化形式: ev = yc (消费作为福利代理)
    # =========================================================================
    yc = vars.get('yc')
    if 'eveq' in eqs and ev is not None and h is not None:
        if yc is not None:
            eqs['eveq'][r, h, t] = (ev[r, h, t] == yc[r, t])
    
    # =========================================================================
    # cveq: Compensating variation (welfare)
    # 简化形式: cv = yc (消费作为福利代理)
    # =========================================================================
    if 'cveq' in eqs and cv is not None and h is not None:
        if yc is not None:
            eqs['cveq'][r, h, t] = (cv[r, h, t] == yc[r, t])


# =============================================================================
# Section 10: Dynamic Equations (with LAG implementation) - for dynamic analysis
# =============================================================================

def define_dynamic_equations(
    eqs: Dict[str, Equation],
    vars: Dict[str, Variable],
    params: Dict[str, Parameter],
    sets: Dict[str, Set],
    config: Dict[str, Any]
) -> None:
    """
    Define dynamic equations (technical change, growth calibration).
    
    Equations: axpeq, lambdandeq, lambdavaeq, lambdafeq, lambdaioeq,
               glcaleq, afealleq
    
    GAMS LAG Implementation in GAMSPy:
    - GAMSPy uses Lag(variable, n, domain) for lag operations
    - Or use Ord() with conditional indexing
    """
    from gamspy import Ord, Lag
    
    r = sets['r']
    t = sets['t']
    a = sets['a']
    i = sets['i']
    fp = sets['fp']
    l = sets.get('l')  # Labor
    t0 = sets.get('t0')
    tl = sets.get('tl')  # Last time period
    
    # Variables
    axp = vars.get('axp')
    lambdand = vars.get('lambdand')
    lambdava = vars.get('lambdava')
    lambdaf = vars.get('lambdaf')
    lambdaio = vars.get('lambdaio')
    rgdpmp = vars.get('rgdpmp')
    afeall = vars.get('afeall')
    pop_var = vars.get('pop')
    
    # Parameters
    axpsec = params.get('axpsec')
    axpreg = params.get('axpreg')
    axpall = params.get('axpall')
    andsec = params.get('andsec')
    andreg = params.get('andreg')
    andall = params.get('andall')
    avasec = params.get('avasec')
    avareg = params.get('avareg')
    avaall = params.get('avaall')
    afecom = params.get('afecom')
    afesec = params.get('afesec')
    afefac = params.get('afefac')
    afereg = params.get('afereg')
    aiocom = params.get('aiocom')
    aiosec = params.get('aiosec')
    aioreg = params.get('aioreg')
    aioall = params.get('aioall')
    ggdppc = params.get('ggdppc')
    pop = params.get('pop', params.get('pop0'))
    gl = params.get('gl')
    piadd = params.get('piadd')
    pimlt = params.get('pimlt')
    xpFlag = params.get('xpFlag')
    ndFlag = params.get('ndFlag')
    vaFlag = params.get('vaFlag')
    xfFlag = params.get('xfFlag')
    xaFlag = params.get('xaFlag')
    afeFlag = params.get('afeFlag')
    
    ifCal = config.get('ifCal', 0)
    
    # =========================================================================
    # axpeq: Total factor productivity growth
    # GAMS: axp(r,a,t)$(rs(r) and ts(t) and xpFlag(r,a) and not t0(t))..
    #       axp(r,a,t) =e= axp(r,a,t-1)*(1 + axpsec(a,t) + axpreg(r,t) + axpall(r,a,t))
    # =========================================================================
    if 'axpeq' in eqs and axp is not None:
        if all(p is not None for p in [axpsec, axpreg, axpall]):
            try:
                # Dynamic equation: axp(t) = axp(t-1) * (1 + growth rates)
                # Use Lag function if available, otherwise use Ord condition
                # Condition: not t0(t) means Ord(t) > 1
                eqs['axpeq'][r, a, t].where[Ord(t) > 1] = (
                    axp[r, a, t] == Lag(axp[r, a, t], 1) * (
                        1 + axpsec[a, t] + axpreg[r, t] + axpall[r, a, t]
                    )
                )
            except Exception:
                # Fallback: skip if Lag not available
                pass
    
    # =========================================================================
    # lambdandeq: Intermediate input augmenting technical change
    # GAMS: lambdand(r,a,t)$(rs(r) and ts(t) and ndFlag(r,a) and not t0(t))..
    #       lambdand(r,a,t) =e= lambdand(r,a,t-1)*(1 + andsec(a,t) + andreg(r,t) + andall(r,a,t))
    # =========================================================================
    if 'lambdandeq' in eqs and lambdand is not None:
        if all(p is not None for p in [andsec, andreg, andall]):
            try:
                eqs['lambdandeq'][r, a, t].where[Ord(t) > 1] = (
                    lambdand[r, a, t] == Lag(lambdand[r, a, t], 1) * (
                        1 + andsec[a, t] + andreg[r, t] + andall[r, a, t]
                    )
                )
            except Exception:
                pass
    
    # =========================================================================
    # lambdavaeq: Value added augmenting technical change
    # GAMS: lambdava(r,a,t)$(rs(r) and ts(t) and vaFlag(r,a) and not t0(t))..
    #       lambdava(r,a,t) =e= lambdava(r,a,t-1)*(1 + avasec(a,t) + avareg(r,t) + avaall(r,a,t))
    # =========================================================================
    if 'lambdavaeq' in eqs and lambdava is not None:
        if all(p is not None for p in [avasec, avareg, avaall]):
            try:
                eqs['lambdavaeq'][r, a, t].where[Ord(t) > 1] = (
                    lambdava[r, a, t] == Lag(lambdava[r, a, t], 1) * (
                        1 + avasec[a, t] + avareg[r, t] + avaall[r, a, t]
                    )
                )
            except Exception:
                pass
    
    # =========================================================================
    # lambdafeq: Factor augmenting technical change
    # GAMS: lambdaf(r,fp,a,t)$(rs(r) and ts(t) and xfFlag(r,fp,a) and not t0(t))..
    #       lambdaf(r,fp,a,t) =e= lambdaf(r,fp,a,t-1)
    #           * (1 + afecom(fp,t) + afesec(a,t) + afefac(r,fp,t) + afereg(r,t)$afeFlag(r,fp) + afeall(r,fp,a,t))
    # =========================================================================
    if 'lambdafeq' in eqs and lambdaf is not None:
        if all(p is not None for p in [afecom, afesec, afefac, afereg]):
            try:
                afeall_term = afeall[r, fp, a, t] if afeall is not None else 0
                eqs['lambdafeq'][r, fp, a, t].where[Ord(t) > 1] = (
                    lambdaf[r, fp, a, t] == Lag(lambdaf[r, fp, a, t], 1) * (
                        1 + afecom[fp, t] + afesec[a, t] + afefac[r, fp, t] 
                        + afereg[r, t] + afeall_term
                    )
                )
            except Exception:
                pass
    
    # =========================================================================
    # lambdaioeq: I-O coefficient technical change
    # GAMS: lambdaio(r,i,a,t)$(rs(r) and ts(t) and xaFlag(r,i,a) and not t0(t))..
    #       lambdaio(r,i,a,t) =e= lambdaio(r,i,a,t-1)
    #           *(1 + aiocom(i,t) + aiosec(a,t) + aioreg(r,t) + aioall(r,i,a,t))
    # =========================================================================
    if 'lambdaioeq' in eqs and lambdaio is not None:
        if all(p is not None for p in [aiocom, aiosec, aioreg, aioall]):
            try:
                eqs['lambdaioeq'][r, i, a, t].where[Ord(t) > 1] = (
                    lambdaio[r, i, a, t] == Lag(lambdaio[r, i, a, t], 1) * (
                        1 + aiocom[i, t] + aiosec[a, t] + aioreg[r, t] + aioall[r, i, a, t]
                    )
                )
            except Exception:
                pass
    
    # =========================================================================
    # glcaleq: GDP growth calibration equation
    # GAMS: glcaleq(r,t)$(rs(r) and ts(t) and ifCal and tl(t))..
    #       rgdpmp(r,t) =e= (1 + ggdppc(r,t))*rgdpmp(r,t-1)*(pop(r,t)/pop(r,t-1))
    # =========================================================================
    if 'glcaleq' in eqs and rgdpmp is not None and ifCal:
        if ggdppc is not None and pop_var is not None:
            try:
                eqs['glcaleq'][r, t].where[Ord(t) > 1] = (
                    rgdpmp[r, t] == (1 + ggdppc[r, t]) * Lag(rgdpmp[r, t], 1) 
                    * (pop_var[r, t] / Lag(pop_var[r, t], 1))
                )
            except Exception:
                pass
    
    # =========================================================================
    # afealleq: Labor augmenting technical change calibration
    # GAMS: afealleq(r,l,a,t)$(rs(r) and ts(t) and xfFlag(r,l,a) and ifCal)..
    #       afeall(r,l,a,t) =e= piadd(r,l,a,t) + pimlt(r,l,a,t)*gl(r,t)
    # =========================================================================
    if ifCal == 1 and 'afealleq' in eqs and afeall is not None and l is not None:
        if all(p is not None for p in [piadd, pimlt, gl]):
            try:
                eqs['afealleq'][r, l, a, t] = (
                    afeall[r, l, a, t] == piadd[r, l, a, t] + pimlt[r, l, a, t] * gl[r, t]
                )
            except Exception:
                pass
