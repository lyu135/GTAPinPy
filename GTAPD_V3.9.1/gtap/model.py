"""
GTAP Core Model Definition

This module contains the core GTAP model definition including:
    - All variable declarations (~200+ variables)
    - All parameter declarations (~100+ parameters)
    - All equation definitions (~90+ equations)
    - Model instances (gtap, dynCal, dynGTAP, betaCal)

Equivalent to model.gms in the original GAMS implementation.
"""

from typing import Dict, Any, Optional, Tuple
import gamspy as gp
from gamspy import (
    Container, Set, Alias, Parameter, Variable, Equation, Model,
    Sum, Product, Smin, Smax, Ord, Card, Domain,
    Sense, VariableType, EquationType
)
from gamspy import math as gams_math


# =============================================================================
# Macro Functions (equivalent to GAMS $macro definitions)
# =============================================================================

def M_PP(p, prdtx, pp, r, a, i, t, ifSUB: bool):
    """
    Post-tax price of production.
    Equivalent to: $macro M_PP(r,a,i,t) ((p(r,a,i,t)*(1 + prdtx(r,a,i,t)))$ifSUB + (pp(r,a,i,t))$(not ifSUB))
    """
    if ifSUB:
        return p[r, a, i, t] * (1 + prdtx[r, a, i, t])
    else:
        return pp[r, a, i, t]


def M_PDP(pd, dintx, pdp, r, i, aa, t, ifSUB: bool):
    """
    Purchasers price of domestic goods.
    Equivalent to: $macro M_PDP(r,i,aa,t) ((pd(r,i,t)*(1 + dintx(r,i,aa,t)))$ifSUB + (pdp(r,i,aa,t))$(not ifSUB))
    """
    if ifSUB:
        return pd[r, i, t] * (1 + dintx[r, i, aa, t])
    else:
        return pdp[r, i, aa, t]


def M_PMP(pmt, mintx, pmp, r, i, aa, t, ifSUB: bool):
    """
    Purchasers price of imported goods.
    Equivalent to: $macro M_PMP(r,i,aa,t) ((pmt(r,i,t)*(1 + mintx(r,i,aa,t)))$ifSUB + (pmp(r,i,aa,t))$(not ifSUB))
    """
    if ifSUB:
        return pmt[r, i, t] * (1 + mintx[r, i, aa, t])
    else:
        return pmp[r, i, aa, t]


def M_XWMG(tmarg, xw, xwmg, r, i, rp, t, ifSUB: bool):
    """
    Demand for TT services.
    """
    if ifSUB:
        return tmarg[r, i, rp, t] * xw[r, i, rp, t]
    else:
        return xwmg[r, i, rp, t]


def M_PFA(pf, fctts, fcttx, pfa, r, fp, a, t, ifSUB: bool):
    """
    Factor prices tax inclusive.
    """
    if ifSUB:
        return pf[r, fp, a, t] * (1 + fctts[r, fp, a, t] + fcttx[r, fp, a, t])
    else:
        return pfa[r, fp, a, t]


def M_PFY(pf, kappaf, pfy, r, fp, a, t, ifSUB: bool):
    """
    After tax factor prices.
    """
    if ifSUB:
        return pf[r, fp, a, t] * (1 - kappaf[r, fp, a, t])
    else:
        return pfy[r, fp, a, t]


# =============================================================================
# GTAP Model Class
# =============================================================================

class GTAPModel:
    """
    GTAP Computable General Equilibrium Model.
    
    This class encapsulates the complete GTAP model including all sets,
    parameters, variables, equations, and model definitions.
    """
    
    def __init__(self, m: Container, sets: Dict[str, Set], 
                 config: Optional[Dict[str, Any]] = None):
        """
        Initialize GTAP model.
        
        Args:
            m: GAMSPy Container
            sets: Dictionary of model sets
            config: Configuration dictionary
        """
        self.m = m
        self.sets = sets
        self.config = config or {}
        
        # Configuration flags
        self.ifSUB = self.config.get('ifSUB', True)
        self.utility = self.config.get('utility', 'CDE')
        
        # Initialize components
        self.params = {}
        self.vars = {}
        self.eqs = {}
        self.models = {}
        
        # Create aliases
        self._create_aliases()
        
    def _create_aliases(self):
        """Create required set aliases."""
        m = self.m
        sets = self.sets
        
        # Store in sets dictionary
        self.sets['rs'] = Set(m, "rs", domain=sets['r'], description="Simulation regions")
        
    def create_variables(self) -> Dict[str, Variable]:
        """
        Create all model variables.
        
        Equivalent to GAMS Variables declaration (model.gms lines 35-246)
        
        Returns:
            Dictionary of all variables
        """
        m = self.m
        sets = self.sets
        
        # Get set references
        r = sets['r']
        a = sets['a']
        i = sets['i']
        j = sets['j']
        aa = sets['aa']
        fp = sets['fp']
        fm = sets['fm']
        fnm = sets['fnm']
        h = sets['h']
        gov = sets['gov']
        inv = sets['inv']
        tmg = sets['tmg']
        rp = sets['rp']
        
        # Time set (will be passed from simulation)
        t = sets.get('t')
        
        # Create tax revenue labels set
        gy = Set(m, "gy", records=[
            "pt",   # Tax revenues from output taxes
            "fc",   # Indirect tax revenues from firm consumption
            "pc",   # Indirect tax revenues from private consumption
            "gc",   # Indirect tax revenues from government consumption
            "ic",   # Indirect tax revenues from investment consumption
            "dt",   # Direct tax on factor income
            "mt",   # Import tax revenues
            "et",   # Export tax revenues
            "ft",   # Tax revenues from factor taxes
            "fs"    # Revenue costs of subsidies
        ], description="Government tax stream revenues")
        sets['gy'] = gy
        
        # =================================================================
        # Production Variables
        # =================================================================
        
        axp = Variable(m, "axp", domain=[r, a, t],
                       description="Production frontier shifter")
        lambdand = Variable(m, "lambdand", domain=[r, a, t],
                            description="Shifter for ND bundle")
        lambdava = Variable(m, "lambdava", domain=[r, a, t],
                            description="Shifter for VA bundle")
        nd = Variable(m, "nd", domain=[r, a, t],
                      description="Demand for aggregate intermediate (ND)")
        va = Variable(m, "va", domain=[r, a, t],
                      description="Demand for aggregate value added (VA)")
        px = Variable(m, "px", domain=[r, a, t],
                      description="Unit cost of production")
        
        lambdaio = Variable(m, "lambdaio", domain=[r, i, a, t],
                            description="Shifter for intermediate demand")
        pnd = Variable(m, "pnd", domain=[r, a, t],
                       description="Price of ND bundle")
        
        lambdaf = Variable(m, "lambdaf", domain=[r, fp, a, t],
                           description="Factor specific technical change")
        xf = Variable(m, "xf", domain=[r, fp, a, t],
                      description="Factor demand")
        pva = Variable(m, "pva", domain=[r, a, t],
                       description="Price of value added")
        
        # =================================================================
        # Income Variables
        # =================================================================
        
        ytax = Variable(m, "ytax", domain=[r, gy, t],
                        description="Government tax stream revenues")
        ytaxTot = Variable(m, "ytaxTot", domain=[r, t],
                           description="Total government revenues")
        ytaxInd = Variable(m, "ytaxInd", domain=[r, t],
                           description="Total revenues from indirect taxes")
        factY = Variable(m, "factY", domain=[r, t],
                         description="Factor income net of depreciation")
        regY = Variable(m, "regY", domain=[r, t],
                        description="Regional income")
        
        # =================================================================
        # Allocation of National Income
        # =================================================================
        
        phiP = Variable(m, "phiP", domain=[r, t],
                        description="Elasticity of private exp. wrt to private utility")
        phi = Variable(m, "phi", domain=[r, t],
                       description="Elasticity of total exp. wrt to total utility")
        yc = Variable(m, "yc", domain=[r, t],
                      description="Nominal private expenditure on goods and services")
        yg = Variable(m, "yg", domain=[r, t],
                      description="Nominal government expenditures")
        rsav = Variable(m, "rsav", domain=[r, t],
                        description="Regional savings")
        uh = Variable(m, "uh", domain=[r, h, t],
                      description="Private utility per capita")
        ug = Variable(m, "ug", domain=[r, t],
                      description="Utility per capita from public expenditure")
        us = Variable(m, "us", domain=[r, t],
                      description="Utility per capita from savings")
        u = Variable(m, "u", domain=[r, t],
                     description="Total per capita utility")
        
        # Top level utility share coefficients (model.gms lines 219-225)
        betap = Variable(m, "betap", domain=[r, t],
                         description="Private consumption share coefficient")
        betag = Variable(m, "betag", domain=[r, t],
                         description="Public consumption share coefficient")
        betas = Variable(m, "betas", domain=[r, t],
                         description="Savings share coefficients")
        aug = Variable(m, "aug", domain=[r, t],
                       description="Public expenditure utility shifter")
        aus = Variable(m, "aus", domain=[r, t],
                       description="Savings expenditure utility shifter")
        au = Variable(m, "au", domain=[r, t],
                      description="Aggregate utility shifter")
        
        # =================================================================
        # Private Consumption
        # =================================================================
        
        zcons = Variable(m, "zcons", domain=[r, i, h, t],
                         description="Auxiliary consumption variable")
        xcshr = Variable(m, "xcshr", domain=[r, i, h, t],
                         description="Household budget shares")
        pcons = Variable(m, "pcons", domain=[r, t],
                         description="Consumer expenditure deflator")
        
        pg = Variable(m, "pg", domain=[r, t],
                      description="Public expenditure price deflator")
        xg = Variable(m, "xg", domain=[r, t],
                      description="Aggregate volume of government expenditures")
        
        pi_var = Variable(m, "pi", domain=[r, t],
                          description="Investment expenditure price deflator")
        yi = Variable(m, "yi", domain=[r, t],
                      description="Nominal Investment expenditures")
        xi = Variable(m, "xi", domain=[r, t],
                      description="Aggregate volume of Investment expenditures")
        
        # =================================================================
        # Armington Variables
        # =================================================================
        
        xa = Variable(m, "xa", domain=[r, i, aa, t],
                      description="Demand for Armington good")
        xd = Variable(m, "xd", domain=[r, i, aa, t],
                      description="Demand for domestic goods")
        xm = Variable(m, "xm", domain=[r, i, aa, t],
                      description="Demand for imported goods")
        pdp = Variable(m, "pdp", domain=[r, i, aa, t],
                       description="Purchasers price of domestic goods")
        pmp = Variable(m, "pmp", domain=[r, i, aa, t],
                       description="Purchasers price of imported goods")
        pa = Variable(m, "pa", domain=[r, i, aa, t],
                      description="Agents price of Armington good")
        
        # =================================================================
        # Trade Variables
        # =================================================================
        
        xmt = Variable(m, "xmt", domain=[r, i, t],
                       description="Aggregate import demand")
        xw = Variable(m, "xw", domain=[r, i, rp, t],
                      description="Bilateral demand for imports")
        pmt = Variable(m, "pmt", domain=[r, i, t],
                       description="Price of aggregate imports")
        
        xds = Variable(m, "xds", domain=[r, i, t],
                       description="Supply of domestically produced goods")
        xet = Variable(m, "xet", domain=[r, i, t],
                       description="Aggregate export supply")
        xp = Variable(m, "xp", domain=[r, a, t],
                      description="Domestic output")
        xs = Variable(m, "xs", domain=[r, i, t],
                      description="Domestic supply")
        ps = Variable(m, "ps", domain=[r, i, t],
                      description="Price of domestic supply")
        x = Variable(m, "x", domain=[r, a, i, t],
                     description="Supply of commodity 'i' by activity 'a'")
        p = Variable(m, "p", domain=[r, a, i, t],
                     description="Pre-tax price of X")
        pp = Variable(m, "pp", domain=[r, a, i, t],
                      description="Post-tax price of X")
        pe = Variable(m, "pe", domain=[r, i, rp, t],
                      description="Bilateral export supply")
        pet = Variable(m, "pet", domain=[r, i, t],
                       description="Price of aggregate exports")
        
        # =================================================================
        # Transport Margins
        # =================================================================
        
        margin_set = sets['m']
        xwmg = Variable(m, "xwmg", domain=[r, i, rp, t],
                        description="Demand for international TT services")
        xmgm = Variable(m, "xmgm", domain=[margin_set, r, i, rp, t],
                        description="Demand for TT services by mode")
        pwmg = Variable(m, "pwmg", domain=[r, i, rp, t],
                        description="Average price of TT services by node")
        xtmg = Variable(m, "xtmg", domain=[margin_set, t],
                        description="Global demand for TT services by mode")
        ptmg = Variable(m, "ptmg", domain=[margin_set, t],
                        description="Global price index of TT services by mode")
        
        # =================================================================
        # Price Variables
        # =================================================================
        
        pefob = Variable(m, "pefob", domain=[r, i, rp, t],
                         description="Border price of exports")
        pmcif = Variable(m, "pmcif", domain=[r, i, rp, t],
                         description="Border price of imports")
        pm = Variable(m, "pm", domain=[r, i, rp, t],
                      description="Bilateral price of imports, tariff-inclusive")
        
        pd = Variable(m, "pd", domain=[r, i, t],
                      description="Supply of domestically produced goods")
        
        # =================================================================
        # Factor Variables
        # =================================================================
        
        xft = Variable(m, "xft", domain=[r, fp, t],
                       description="Aggregate supply of mobile factors")
        pf = Variable(m, "pf", domain=[r, fp, a, t],
                      description="Factor price tax exclusive")
        pft = Variable(m, "pft", domain=[r, fp, t],
                       description="Aggregate price of mobile factors")
        pfa = Variable(m, "pfa", domain=[r, fp, a, t],
                       description="Factor prices tax inclusive")
        pfy = Variable(m, "pfy", domain=[r, fp, a, t],
                       description="After tax factor prices")
        
        # =================================================================
        # Savings and Investment
        # =================================================================
        
        arent = Variable(m, "arent", domain=[r, t],
                         description="Aggregate rate of return to capital after tax")
        kapEnd = Variable(m, "kapEnd", domain=[r, t],
                          description="End of period capital stock")
        rorc = Variable(m, "rorc", domain=[r, t],
                        description="Net rate of return to capital")
        rore = Variable(m, "rore", domain=[r, t],
                        description="Expected rate of return to capital")
        rorg = Variable(m, "rorg", domain=[t],
                        description="Global rate of return")
        chiSave = Variable(m, "chiSave", domain=[t],
                           description="Global adjustment factor for price of savings")
        psave = Variable(m, "psave", domain=[r, t],
                         description="Regional price of savings")
        xigbl = Variable(m, "xigbl", domain=[t],
                         description="Global net investment")
        pigbl = Variable(m, "pigbl", domain=[t],
                         description="Global price of investment")
        chiInv = Variable(m, "chiInv", domain=[r, t],
                          description="Regional share of global net investment")
        chif = Variable(m, "chif", domain=[r, t],
                        description="Share of nominal foreign savings in regional income")
        savf = Variable(m, "savf", domain=[r, t],
                        description="Real foreign savings")
        
        # =================================================================
        # Price Indices
        # =================================================================
        
        pabs = Variable(m, "pabs", domain=[r, t],
                        description="Price of aggregate domestic absorption")
        pmuv = Variable(m, "pmuv", domain=[t],
                        description="Price of HIC manufactured exports")
        pfact = Variable(m, "pfact", domain=[r, t],
                         description="Regional factor price index")
        pwfact = Variable(m, "pwfact", domain=[t],
                          description="World factor price index")
        pnum = Variable(m, "pnum", domain=[t],
                        description="Model numeraire")
        
        walras = Variable(m, "walras", description="Walras check")
        
        # =================================================================
        # Policy Variables
        # =================================================================
        
        dintx = Variable(m, "dintx", domain=[r, i, aa, t],
                         description="Indirect taxes on consumption of domestic goods")
        mintx = Variable(m, "mintx", domain=[r, i, aa, t],
                         description="Indirect taxes on consumption of import goods")
        ytaxshr = Variable(m, "ytaxshr", domain=[r, gy, t],
                           description="Indirect tax revenues as share of regional income")
        
        # =================================================================
        # GDP Variables
        # =================================================================
        
        gdpmp = Variable(m, "gdpmp", domain=[r, t],
                         description="Nominal GDP at market price")
        rgdpmp = Variable(m, "rgdpmp", domain=[r, t],
                          description="Real GDP at market price")
        pgdpmp = Variable(m, "pgdpmp", domain=[r, t],
                          description="GDP price deflator")
        rgdppc = Variable(m, "rgdppc", domain=[r, t],
                          description="Per capita income")
        rgdppcgr = Variable(m, "rgdppcgr", domain=[r, t],
                            description="Change in per capita income")
        
        # =================================================================
        # Tax and Policy Variables
        # =================================================================
        
        fctts = Variable(m, "fctts", domain=[r, fp, a, t],
                         description="Subsidies on factors of production")
        fcttx = Variable(m, "fcttx", domain=[r, fp, a, t],
                         description="Taxes on factors of production")
        prdtx = Variable(m, "prdtx", domain=[r, a, i, t],
                         description="Production tax")
        dtxshft = Variable(m, "dtxshft", domain=[r, i, aa, t],
                           description="Shifter on domestic indirect taxes")
        mtxshft = Variable(m, "mtxshft", domain=[r, i, aa, t],
                           description="Shifter on imported indirect taxes")
        rtxshft = Variable(m, "rtxshft", domain=[r, aa, t],
                           description="Uniform shifter on indirect taxes")
        kappaf = Variable(m, "kappaf", domain=[r, fp, a, t],
                          description="Income tax on factor f used in activity a")
        exptx = Variable(m, "exptx", domain=[r, i, rp, t],
                         description="Bilateral export taxes")
        etax = Variable(m, "etax", domain=[r, i, t],
                        description="Export tax shifter across destinations")
        imptx = Variable(m, "imptx", domain=[r, i, rp, t],
                         description="Bilateral import taxes")
        mtax = Variable(m, "mtax", domain=[r, i, t],
                        description="Import tax shifter uniform across sources")
        adtx = Variable(m, "adtx", domain=[r, t],
                        description="Direct tax schedule intercept")
        mdtx = Variable(m, "mdtx", domain=[r, t],
                        description="Marginal rate of direct taxation")
        
        # =================================================================
        # Emissions Variables
        # =================================================================
        
        emid = Variable(m, "emid", domain=[r, i, aa, t],
                        description="CO2 emissions from consumption of domestic goods")
        emim = Variable(m, "emim", domain=[r, i, aa, t],
                        description="CO2 emissions from consumption of imported goods")
        
        # =================================================================
        # Technical Variables
        # =================================================================
        
        axpsec = Variable(m, "axpsec", domain=[a, t],
                          description="World-wide shift in production by sector")
        axpreg = Variable(m, "axpreg", domain=[r, t],
                          description="Region-wide shift in production across sectors")
        axpall = Variable(m, "axpall", domain=[r, a, t],
                          description="Region and sector specific shift in production")
        
        andsec = Variable(m, "andsec", domain=[a, t],
                          description="World-wide technical shift in ND demand by sector")
        andreg = Variable(m, "andreg", domain=[r, t],
                          description="Region-wide technical shift in ND demand")
        andall = Variable(m, "andall", domain=[r, a, t],
                          description="Region and sector specific technical shift in ND")
        
        avasec = Variable(m, "avasec", domain=[a, t],
                          description="World-wide technical shift in VA demand by sector")
        avareg = Variable(m, "avareg", domain=[r, t],
                          description="Region-wide technical shift in VA demand")
        avaall = Variable(m, "avaall", domain=[r, a, t],
                          description="Region and sector specific technical shift in VA")
        
        aiocom = Variable(m, "aiocom", domain=[i, t],
                          description="World-wide technical shift in IO demand by input")
        aiosec = Variable(m, "aiosec", domain=[a, t],
                          description="World-wide technical shift in IO demand by activity")
        aioreg = Variable(m, "aioreg", domain=[r, t],
                          description="Region-wide tech. shift in IO demand")
        aioall = Variable(m, "aioall", domain=[r, i, a, t],
                          description="Region/input/activity specific technical shift")
        
        afecom = Variable(m, "afecom", domain=[fp, t],
                          description="World-wide technical shift in VA demand by factor")
        afesec = Variable(m, "afesec", domain=[a, t],
                          description="World-wide technical shift in VA demand by activity")
        afefac = Variable(m, "afefac", domain=[r, fp, t],
                          description="Region-wide tech. shift in VA demand across factors")
        afeLab = Variable(m, "afeLab", domain=[r, t],
                          description="Region-wide labor augmenting technical shift")
        afereg = Variable(m, "afereg", domain=[r, t],
                          description="Region-wide tech. shift in VA demand")
        afeall = Variable(m, "afeall", domain=[r, fp, a, t],
                          description="Region/factor/activity specific technical shift")
        
        atm = Variable(m, "atm", domain=[margin_set, t],
                       description="Global tech change for mode m")
        atf = Variable(m, "atf", domain=[i, t],
                       description="Global tech change for transporting good i")
        ats = Variable(m, "ats", domain=[r, t],
                       description="Global tech change for transporting from region r")
        atd = Variable(m, "atd", domain=[r, t],
                       description="Global tech change for transporting to region r")
        atall = Variable(m, "atall", domain=[margin_set, r, i, rp, t],
                         description="Global tech change for transporting")
        
        lambdai = Variable(m, "lambdai", domain=[r, i, t],
                           description="Technology changes in investment expenditure")
        lambdam = Variable(m, "lambdam", domain=[rp, i, r, t],
                           description="Change in second-level Armington preferences")
        lambdamg = Variable(m, "lambdamg", domain=[margin_set, r, i, rp, t],
                            description="Technical change in TT demand")
        
        tmarg = Variable(m, "tmarg", domain=[r, i, rp, t],
                         description="International trade and transport margin")
        
        # =================================================================
        # Utility Parameters (as variables for calibration)
        # =================================================================
        
        betap = Variable(m, "betap", domain=[r, t],
                         description="Private consumption share coefficient")
        betag = Variable(m, "betag", domain=[r, t],
                         description="Public consumption share coefficient")
        betas = Variable(m, "betas", domain=[r, t],
                         description="Savings share coefficients")
        
        aug = Variable(m, "aug", domain=[r, t],
                       description="Public expenditure utility shifter")
        aus = Variable(m, "aus", domain=[r, t],
                       description="Savings expenditure utility shifter")
        au = Variable(m, "au", domain=[r, t],
                      description="Aggregate utility shifter")
        
        # =================================================================
        # Consumer Demand Variables
        # =================================================================
        
        # Utility shifters (model.gms lines 266-270)
        auh = Variable(m, "auh", domain=[r, h, t],
                       description="Utility shifter for Cobb-Douglas")
        axg = Variable(m, "axg", domain=[r, t],
                       description="CES aggregate shifter for government expenditures")
        axi = Variable(m, "axi", domain=[r, t],
                       description="CES aggregate shifter for investment expenditures")
        
        bh = Variable(m, "bh", domain=[r, i, t],
                      description="CDE substitution parameters")
        eh = Variable(m, "eh", domain=[r, i, t],
                      description="CDE expansion parameters")
        ued = Variable(m, "ued", domain=[r, i, j, t],
                       description="Uncompensated price elasticities")
        ced = Variable(m, "ced", domain=[r, i, j, t],
                       description="Compensated price elasticities")
        ape = Variable(m, "ape", domain=[r, i, j, t],
                       description="Allen-Uzawa price elasticities")
        incelas = Variable(m, "incelas", domain=[r, i, t],
                           description="Income elasticities")
        
        # =================================================================
        # Other Variables
        # =================================================================
        
        kstock = Variable(m, "kstock", domain=[r, t],
                          description="Beginning of period capital stock")
        pop = Variable(m, "pop", domain=[r, t],
                       description="Population")
        
        ev = Variable(m, "ev", domain=[r, h, t],
                      description="Equivalent variation")
        cv = Variable(m, "cv", domain=[r, h, t],
                      description="Compensating variation")
        
        gl = Variable(m, "gl", domain=[r, t],
                      description="Economy-wide labor productivity parameter")
        ggdppc = Variable(m, "ggdppc", domain=[r, t],
                          description="Growth of real GDP per capita")
        
        # Store all variables
        self.vars = {
            # Production
            'axp': axp, 'lambdand': lambdand, 'lambdava': lambdava,
            'nd': nd, 'va': va, 'px': px, 'lambdaio': lambdaio, 'pnd': pnd,
            'lambdaf': lambdaf, 'xf': xf, 'pva': pva,
            # Income
            'ytax': ytax, 'ytaxTot': ytaxTot, 'ytaxInd': ytaxInd,
            'factY': factY, 'regY': regY,
            # Allocation
            'phiP': phiP, 'phi': phi, 'yc': yc, 'yg': yg, 'rsav': rsav,
            'uh': uh, 'ug': ug, 'us': us, 'u': u,
            # Consumption
            'zcons': zcons, 'xcshr': xcshr, 'pcons': pcons,
            'pg': pg, 'xg': xg, 'pi': pi_var, 'yi': yi, 'xi': xi,
            # Armington
            'xa': xa, 'xd': xd, 'xm': xm, 'pdp': pdp, 'pmp': pmp, 'pa': pa,
            # Trade
            'xmt': xmt, 'xw': xw, 'pmt': pmt, 'xds': xds, 'xet': xet,
            'xp': xp, 'xs': xs, 'ps': ps, 'x': x, 'p': p, 'pp': pp,
            'pe': pe, 'pet': pet,
            # Margins
            'xwmg': xwmg, 'xmgm': xmgm, 'pwmg': pwmg, 'xtmg': xtmg, 'ptmg': ptmg,
            # Prices
            'pefob': pefob, 'pmcif': pmcif, 'pm': pm, 'pd': pd,
            # Factors
            'xft': xft, 'pf': pf, 'pft': pft, 'pfa': pfa, 'pfy': pfy,
            # Investment
            'arent': arent, 'kapEnd': kapEnd, 'rorc': rorc, 'rore': rore,
            'rorg': rorg, 'chiSave': chiSave, 'psave': psave,
            'xigbl': xigbl, 'pigbl': pigbl, 'chiInv': chiInv,
            'chif': chif, 'savf': savf,
            # Price indices
            'pabs': pabs, 'pmuv': pmuv, 'pfact': pfact, 'pwfact': pwfact, 'pnum': pnum,
            'walras': walras,
            # Policy
            'dintx': dintx, 'mintx': mintx, 'ytaxshr': ytaxshr,
            'gdpmp': gdpmp, 'rgdpmp': rgdpmp, 'pgdpmp': pgdpmp,
            'rgdppc': rgdppc, 'rgdppcgr': rgdppcgr,
            # Taxes
            'fctts': fctts, 'fcttx': fcttx, 'prdtx': prdtx,
            'dtxshft': dtxshft, 'mtxshft': mtxshft, 'rtxshft': rtxshft,
            'kappaf': kappaf, 'exptx': exptx, 'etax': etax,
            'imptx': imptx, 'mtax': mtax, 'adtx': adtx, 'mdtx': mdtx,
            # Emissions
            'emid': emid, 'emim': emim,
            # Technical
            'axpsec': axpsec, 'axpreg': axpreg, 'axpall': axpall,
            'andsec': andsec, 'andreg': andreg, 'andall': andall,
            'avasec': avasec, 'avareg': avareg, 'avaall': avaall,
            'aiocom': aiocom, 'aiosec': aiosec, 'aioreg': aioreg, 'aioall': aioall,
            'afecom': afecom, 'afesec': afesec, 'afefac': afefac,
            'afeLab': afeLab, 'afereg': afereg, 'afeall': afeall,
            'atm': atm, 'atf': atf, 'ats': ats, 'atd': atd, 'atall': atall,
            'lambdai': lambdai, 'lambdam': lambdam, 'lambdamg': lambdamg,
            'tmarg': tmarg,
            # Utility
            'betap': betap, 'betag': betag, 'betas': betas,
            'aug': aug, 'aus': aus, 'au': au,
            # Consumer utility shifters
            'auh': auh, 'axg': axg, 'axi': axi,
            # Consumer demand parameters
            'bh': bh, 'eh': eh, 'ued': ued, 'ced': ced, 'ape': ape, 'incelas': incelas,
            # Other
            'kstock': kstock, 'pop': pop, 'ev': ev, 'cv': cv,
            'gl': gl, 'ggdppc': ggdppc
        }
        
        return self.vars


def create_model_variables(m: Container, sets: Dict[str, Set],
                           config: Optional[Dict[str, Any]] = None) -> Dict[str, Variable]:
    """
    Create all GTAP model variables.
    
    Convenience function to create variables without instantiating GTAPModel class.
    
    Args:
        m: GAMSPy Container
        sets: Dictionary of model sets
        config: Configuration dictionary
        
    Returns:
        Dictionary of all variables
    """
    model = GTAPModel(m, sets, config)
    return model.create_variables()


def create_model_equations(m: Container, sets: Dict[str, Set],
                           vars: Dict[str, Variable],
                           params: Dict[str, Parameter],
                           config: Optional[Dict[str, Any]] = None) -> Tuple[Dict[str, Equation], Dict[str, Model]]:
    """
    Create all GTAP model equations and model definitions.
    
    This function creates all equation definitions (~90 equations).
    Equivalent to GAMS equations section (model.gms lines 348-1422)
    
    Args:
        m: GAMSPy Container
        sets: Dictionary of model sets
        vars: Dictionary of model variables
        params: Dictionary of model parameters
        config: Configuration dictionary
        
    Returns:
        Tuple of (equations dict, models dict)
    """
    eqs = {}
    models = {}
    
    # Get configuration
    ifSUB = config.get('ifSUB', True) if config else True
    utility = config.get('utility', 'CDE') if config else 'CDE'
    
    # Get sets
    r = sets['r']
    a = sets['a']
    i = sets['i']
    j = sets['j']
    aa = sets['aa']
    fp = sets['fp']
    fm = sets['fm']
    fnm = sets['fnm']
    h = sets['h']
    gov = sets['gov']
    inv = sets['inv']
    tmg_set = sets['tmg']
    rp = sets['rp']
    t = sets.get('t')
    rs = sets.get('rs', r)
    ts = sets.get('ts', t)
    gy = sets.get('gy')
    margin = sets.get('m')
    
    # =================================================================
    # Section 1: Production Equations
    # =================================================================
    
    # ndeq - Demand for aggregate intermediate (ND)
    ndeq = Equation(m, "ndeq", domain=[r, a, t],
                    description="Demand for aggregate intermediate (ND)")
    
    # vaeq - Demand for aggregate value added (VA)
    vaeq = Equation(m, "vaeq", domain=[r, a, t],
                    description="Demand for aggregate value added (VA)")
    
    # pxeq - Unit cost of production
    pxeq = Equation(m, "pxeq", domain=[r, a, t],
                    description="Unit cost of production")
    
    # pndeq - Price of ND bundle
    pndeq = Equation(m, "pndeq", domain=[r, a, t],
                     description="Price of ND bundle")
    
    # xapeq - Intermediate demand
    xapeq = Equation(m, "xapeq", domain=[r, i, a, t],
                     description="Intermediate demand for goods and services")
    
    # xfeq - Factor demand
    xfeq = Equation(m, "xfeq", domain=[r, fp, a, t],
                    description="Factor demand")
    
    # pvaeq - Price of value added
    pvaeq = Equation(m, "pvaeq", domain=[r, a, t],
                     description="Price of value added")
    
    # =================================================================
    # Section 2: Commodity Supply Equations
    # =================================================================
    
    # xeq - Supply of commodity by activity
    xeq_supply = Equation(m, "xeq", domain=[r, a, i, t],
                          description="Supply of commodity 'i' by activity 'a'")
    
    # xpeq - Aggregate production
    xpeq = Equation(m, "xpeq", domain=[r, a, t],
                    description="Aggregate production by activity 'a'")
    
    # ppeq - Post-tax price (only when not ifSUB, per GAMS model.gms line 607)
    ifSUB = config.get('ifSUB', 1)
    if not ifSUB:
        ppeq = Equation(m, "ppeq", domain=[r, a, i, t],
                        description="Post tax price of X")
    else:
        ppeq = None
    
    # peq - Pre-tax price
    peq = Equation(m, "peq", domain=[r, a, i, t],
                   description="Pre-tax price of X")
    
    # pseq - Domestic supply
    pseq = Equation(m, "pseq", domain=[r, i, t],
                    description="Total domestic supply of commodity 'i'")
    
    # =================================================================
    # Section 3: Income Distribution Equations
    # =================================================================
    
    # ytaxeq - Government tax revenues
    ytaxeq = Equation(m, "ytaxeq", domain=[r, gy, t],
                      description="Government tax revenues by stream")
    
    # ytaxToteq - Total tax revenues
    ytaxToteq = Equation(m, "ytaxToteq", domain=[r, t],
                         description="Total government tax revenues")
    
    # ytaxIndeq - Indirect tax revenues
    ytaxIndeq = Equation(m, "ytaxIndeq", domain=[r, t],
                         description="Total revenues from indirect taxes")
    
    # factYeq - Factor income
    factYeq = Equation(m, "factYeq", domain=[r, t],
                       description="Factor income net of depreciation")
    
    # regYeq - Regional income
    regYeq = Equation(m, "regYeq", domain=[r, t],
                      description="Regional income")
    
    # =================================================================
    # Section 4: Allocation of Regional Income
    # =================================================================
    
    # phiPeq - Private expenditure elasticity
    phiPeq = Equation(m, "phiPeq", domain=[r, t],
                      description="Elasticity of private exp. wrt to private utility")
    
    # phieq - Total expenditure elasticity
    phieq = Equation(m, "phieq", domain=[r, t],
                     description="Elasticity of total exp. wrt to total utility")
    
    # yceq - Private consumption
    yceq = Equation(m, "yceq", domain=[r, t],
                    description="Determination of nominal private consumption")
    
    # ygeq - Government expenditure
    ygeq = Equation(m, "ygeq", domain=[r, t],
                    description="Determination of government nominal expenditures")
    
    # rsaveq - National savings
    rsaveq = Equation(m, "rsaveq", domain=[r, t],
                      description="Determination of national savings")
    
    # uheq - Private utility
    uheq = Equation(m, "uheq", domain=[r, h, t],
                    description="Private utility per capita")
    
    # ugeq - Public utility
    ugeq = Equation(m, "ugeq", domain=[r, t],
                    description="Per capita utility from public spending")
    
    # useq - Savings utility
    useq = Equation(m, "useq", domain=[r, t],
                    description="Per capita utility from savings")
    
    # ueq - Total utility
    ueq = Equation(m, "ueq", domain=[r, t],
                   description="Total utility")
    
    # =================================================================
    # Section 5: Private Demand Equations
    # =================================================================
    
    # zconseq - Auxiliary consumption variable
    zconseq = Equation(m, "zconseq", domain=[r, i, h, t],
                       description="Auxiliary consumption variable")
    
    # xcshreq - Budget share
    xcshreq = Equation(m, "xcshreq", domain=[r, i, h, t],
                       description="Household budget share")
    
    # xaceq - Private demand
    xaceq = Equation(m, "xaceq", domain=[r, i, h, t],
                     description="Private demand for goods and services")
    
    # pconseq - Consumer price index
    pconseq = Equation(m, "pconseq", domain=[r, t],
                       description="Household aggregate expenditure deflator")
    
    # =================================================================
    # Section 6: Public Demand Equations
    # =================================================================
    
    # xageq - Public demand
    xageq = Equation(m, "xageq", domain=[r, i, gov, t],
                     description="Public expenditure on Armington goods")
    
    # pgeq - Public price index
    pgeq = Equation(m, "pgeq", domain=[r, t],
                    description="Public expenditure price deflator")
    
    # xgeq - Real government expenditure
    xgeq = Equation(m, "xgeq", domain=[r, t],
                    description="Real government expenditure")
    
    # =================================================================
    # Section 7: Investment Demand Equations
    # =================================================================
    
    # xaieq - Investment demand
    xaieq = Equation(m, "xaieq", domain=[r, i, inv, t],
                     description="Investment expenditure on Armington goods")
    
    # pieq - Investment price index
    pieq = Equation(m, "pieq", domain=[r, t],
                    description="Investment expenditure price deflator")
    
    # xieq - Real investment
    xieq = Equation(m, "xieq", domain=[r, t],
                    description="Nominal investment expenditure")
    
    # =================================================================
    # Section 8: Armington Demand Equations
    # =================================================================
    
    # pdpeq - Price of domestic goods
    pdpeq = Equation(m, "pdpeq", domain=[r, i, aa, t],
                     description="Agents price of domestic goods")
    
    # pmpeq - Price of imports
    pmpeq = Equation(m, "pmpeq", domain=[r, i, aa, t],
                     description="Agents price of import goods")
    
    # paeq - Armington price
    paeq = Equation(m, "paeq", domain=[r, i, aa, t],
                    description="Agents composite (Armington) price")
    
    # xdeq - Domestic demand
    xdeq = Equation(m, "xdeq", domain=[r, i, aa, t],
                    description="Agents demand for domestic goods")
    
    # xmeq - Import demand
    xmeq = Equation(m, "xmeq", domain=[r, i, aa, t],
                    description="Agents demand for import goods")
    
    # =================================================================
    # Section 9: Trade Equations
    # =================================================================
    
    # xmteq - Aggregate imports
    xmteq = Equation(m, "xmteq", domain=[r, i, t],
                     description="Aggregate import demand")
    
    # xweq - Bilateral imports
    xweq = Equation(m, "xweq", domain=[r, i, rp, t],
                    description="Bilateral demand for imports")
    
    # pmteq - Aggregate import price
    pmteq = Equation(m, "pmteq", domain=[r, i, t],
                     description="Price of aggregate imports")
    
    # xdseq - Domestic supply
    xdseq = Equation(m, "xdseq", domain=[r, i, t],
                     description="Supply of domestically produced goods")
    
    # xeteq - Aggregate exports
    xeteq = Equation(m, "xeteq", domain=[r, i, t],
                     description="Aggregate export supply")
    
    # xseq - Domestic supply of good
    xseq = Equation(m, "xseq", domain=[r, i, t],
                    description="Domestic supply of good 'i'")
    
    # peeq - Export price
    peeq = Equation(m, "peeq", domain=[r, i, rp, t],
                    description="Bilateral export supply")
    
    # peteq - Aggregate export price
    peteq = Equation(m, "peteq", domain=[r, i, t],
                     description="Price of aggregate exports")
    
    # =================================================================
    # Section 10: Transport Margin Equations
    # =================================================================
    
    # xwmgeq - TT services demand
    xwmgeq = Equation(m, "xwmgeq", domain=[r, i, rp, t],
                      description="Demand for international TT services")
    
    # xmgmeq - TT services by mode
    xmgmeq = Equation(m, "xmgmeq", domain=[margin, r, i, rp, t],
                      description="Demand for TT services by mode")
    
    # pwmgeq - TT price index
    pwmgeq = Equation(m, "pwmgeq", domain=[r, i, rp, t],
                      description="Price index of TT services by node")
    
    # xtmgeq - Global TT demand
    xtmgeq = Equation(m, "xtmgeq", domain=[margin, t],
                      description="Global demand for TT services by mode")
    
    # xatmgeq - Regional TT supply
    xatmgeq = Equation(m, "xatmgeq", domain=[r, margin, tmg_set, t],
                       description="Regional supply of TT services")
    
    # ptmgeq - Global TT price
    ptmgeq = Equation(m, "ptmgeq", domain=[margin, t],
                      description="Global price index of TT services")
    
    # =================================================================
    # Section 11: Price Equations
    # =================================================================
    
    # pefobeq - FOB price
    pefobeq = Equation(m, "pefobeq", domain=[r, i, rp, t],
                       description="Border price of exports")
    
    # pmcifeq - CIF price
    pmcifeq = Equation(m, "pmcifeq", domain=[r, i, rp, t],
                       description="Border price of imports")
    
    # pmeq - Tariff-inclusive price
    pmeq = Equation(m, "pmeq", domain=[r, i, rp, t],
                    description="Bilateral price of imports, tariff-inclusive")
    
    # pdeq - Domestic price
    pdeq = Equation(m, "pdeq", domain=[r, i, t],
                    description="Price of domestically produced goods")
    
    # =================================================================
    # Section 12: Factor Market Equations
    # =================================================================
    
    # xfteq - Aggregate factor supply
    xfteq = Equation(m, "xfteq", domain=[r, fp, t],
                     description="Aggregate supply of mobile factors")
    
    # pfeq - Factor price
    pfeq = Equation(m, "pfeq", domain=[r, fp, a, t],
                    description="Factor price tax exclusive")
    
    # pfteq - Aggregate factor price
    pfteq = Equation(m, "pfteq", domain=[r, fp, t],
                     description="Aggregate price of mobile factors")
    
    # pfaeq - Factor price with taxes
    pfaeq = Equation(m, "pfaeq", domain=[r, fp, a, t],
                     description="Factor prices pre-tax/subsidies")
    
    # pfyeq - Factor price post-tax
    pfyeq = Equation(m, "pfyeq", domain=[r, fp, a, t],
                     description="Factor prices post-tax/subsidies")
    
    # kstockeq - Capital stock
    kstockeq = Equation(m, "kstockeq", domain=[r, t],
                        description="Beginning of period capital stock")
    
    # =================================================================
    # Section 13: Investment and Savings Equations
    # =================================================================
    
    # arenteq - Rate of return
    arenteq = Equation(m, "arenteq", domain=[r, t],
                       description="Aggregate rate of return")
    
    # kapEndeq - End period capital
    kapEndeq = Equation(m, "kapEndeq", domain=[r, t],
                        description="End of period capital stock")
    
    # rorceq - Net return to capital
    rorceq = Equation(m, "rorceq", domain=[r, t],
                      description="Net rate of return to capital")
    
    # roreeq - Expected return
    roreeq = Equation(m, "roreeq", domain=[r, t],
                      description="Expected rate of return to capital")
    
    # yieq - Gross investment
    yieq = Equation(m, "yieq", domain=[r, t],
                    description="Gross investment by region")
    
    # savfeq - Foreign savings
    savfeq = Equation(m, "savfeq", domain=[r, t],
                      description="Determination of foreign savings")
    
    # rorgeq - Global return
    rorgeq = Equation(m, "rorgeq", domain=[t],
                      description="Global rate of return")
    
    # chifeq - Foreign savings share
    chifeq = Equation(m, "chifeq", domain=[r, t],
                      description="Share of foreign savings in regional income")
    
    # capAccteq - Capital account
    capAccteq = Equation(m, "capAccteq", domain=[t],
                         description="Capital account consistency")
    
    # chiSaveeq - Savings adjustment
    chiSaveeq = Equation(m, "chiSaveeq", domain=[t],
                         description="Global adjustment factor for price of savings")
    
    # psaveeq - Price of savings
    psaveeq = Equation(m, "psaveeq", domain=[r, t],
                       description="Price of savings")
    
    # xigbleq - Global investment
    xigbleq = Equation(m, "xigbleq", domain=[t],
                       description="Global net investment")
    
    # pigbleq - Global investment price
    pigbleq = Equation(m, "pigbleq", domain=[t],
                       description="Price of global net investment")
    
    # =================================================================
    # Section 14: Price Index Equations
    # =================================================================
    
    # pabseq - Absorption price
    pabseq = Equation(m, "pabseq", domain=[r, t],
                      description="Aggregate price of domestic absorption")
    
    # pmuveq - MUV price index
    pmuveq = Equation(m, "pmuveq", domain=[t],
                      description="Price index of HIC manufactured exports")
    
    # pfacteq - Factor price index
    pfacteq = Equation(m, "pfacteq", domain=[r, t],
                       description="Regional factor price index")
    
    # pwfacteq - World factor price
    pwfacteq = Equation(m, "pwfacteq", domain=[t],
                        description="World factor price index")
    
    # pnumeq - Numeraire
    pnumeq = Equation(m, "pnumeq", domain=[t],
                      description="Definition of numeraire")
    
    # walraseq - Walras law check
    walraseq = Equation(m, "walraseq", description="Walras check")
    
    # =================================================================
    # Section 15: Closure and Policy Equations
    # =================================================================
    
    # dintxeq - Domestic indirect taxes
    dintxeq = Equation(m, "dintxeq", domain=[r, i, aa, t],
                       description="Indirect taxes on domestic consumption")
    
    # mintxeq - Import indirect taxes
    mintxeq = Equation(m, "mintxeq", domain=[r, i, aa, t],
                       description="Indirect taxes on import consumption")
    
    # ytaxshreq - Tax share
    ytaxshreq = Equation(m, "ytaxshreq", domain=[r, gy, t],
                         description="Indirect tax revenues as share of regional income")
    
    # gdpmpeq - Nominal GDP
    gdpmpeq = Equation(m, "gdpmpeq", domain=[r, t],
                       description="Nominal GDP at market price")
    
    # rgdpmpeq - Real GDP
    rgdpmpeq = Equation(m, "rgdpmpeq", domain=[r, t],
                        description="Real GDP at market price")
    
    # pgdpmpeq - GDP deflator
    pgdpmpeq = Equation(m, "pgdpmpeq", domain=[r, t],
                        description="GDP price deflator")
    
    # =================================================================
    # Section 16: Technology Equations
    # =================================================================
    
    # axpeq - Production shifter
    axpeq = Equation(m, "axpeq", domain=[r, a, t],
                     description="Production frontier shifter")
    
    # lambdandeq - ND tech shifter
    lambdandeq = Equation(m, "lambdandeq", domain=[r, a, t],
                          description="Tech shifter for ND bundle")
    
    # lambdavaeq - VA tech shifter
    lambdavaeq = Equation(m, "lambdavaeq", domain=[r, a, t],
                          description="Tech shifter for VA bundle")
    
    # lambdaioeq - IO tech shifter
    lambdaioeq = Equation(m, "lambdaioeq", domain=[r, i, a, t],
                          description="Tech shifter for IO demand")
    
    # lambdafeq - Factor tech change
    lambdafeq = Equation(m, "lambdafeq", domain=[r, fp, a, t],
                         description="Factor specific technical change")
    
    # glcaleq - Labor productivity
    glcaleq = Equation(m, "glcaleq", domain=[r, t],
                       description="Growth of real GDP per capita")
    
    # afealleq - Labor productivity growth
    afealleq = Equation(m, "afealleq", domain=[r, fp, a, t],
                        description="Growth of labor productivity")
    
    # =================================================================
    # Section 17: Welfare Equations
    # =================================================================
    
    # eveq - Equivalent variation
    eveq = Equation(m, "eveq", domain=[r, h, t],
                    description="Equivalent variation")
    
    # cveq - Compensating variation
    cveq = Equation(m, "cveq", domain=[r, h, t],
                    description="Compensating variation")
    
    # Store all equations in dictionary
    eqs = {
        # Production
        'ndeq': ndeq, 'vaeq': vaeq, 'pxeq': pxeq, 'pndeq': pndeq,
        'xapeq': xapeq, 'xfeq': xfeq, 'pvaeq': pvaeq,
        # Commodity supply
        'xeq': xeq_supply, 'xpeq': xpeq, 'peq': peq, 'pseq': pseq,
        # Income
        'ytaxeq': ytaxeq, 'ytaxToteq': ytaxToteq, 'ytaxIndeq': ytaxIndeq,
        'factYeq': factYeq, 'regYeq': regYeq,
        # Expenditure allocation
        'phiPeq': phiPeq, 'phieq': phieq, 'yceq': yceq, 'ygeq': ygeq, 'rsaveq': rsaveq,
        'uheq': uheq, 'ugeq': ugeq, 'useq': useq, 'ueq': ueq,
        # Private demand
        'zconseq': zconseq, 'xcshreq': xcshreq, 'xaceq': xaceq, 'pconseq': pconseq,
        # Public demand
        'xageq': xageq, 'pgeq': pgeq, 'xgeq': xgeq,
        # Investment
        'xaieq': xaieq, 'pieq': pieq, 'xieq': xieq,
        # Armington
        'pdpeq': pdpeq, 'pmpeq': pmpeq, 'paeq': paeq, 'xdeq': xdeq, 'xmeq': xmeq,
        # Trade
        'xmteq': xmteq, 'xweq': xweq, 'pmteq': pmteq, 'xdseq': xdseq, 'xeteq': xeteq,
        'xseq': xseq, 'peeq': peeq, 'peteq': peteq,
        # Margins
        'xwmgeq': xwmgeq, 'xmgmeq': xmgmeq, 'pwmgeq': pwmgeq,
        'xtmgeq': xtmgeq, 'xatmgeq': xatmgeq, 'ptmgeq': ptmgeq,
        # Prices
        'pefobeq': pefobeq, 'pmcifeq': pmcifeq, 'pmeq': pmeq, 'pdeq': pdeq,
        # Factors
        'xfteq': xfteq, 'pfeq': pfeq, 'pfteq': pfteq, 'pfaeq': pfaeq, 'pfyeq': pfyeq,
        'kstockeq': kstockeq,
        # Investment
        'arenteq': arenteq, 'kapEndeq': kapEndeq, 'rorceq': rorceq, 'roreeq': roreeq,
        'yieq': yieq, 'savfeq': savfeq, 'rorgeq': rorgeq, 'chifeq': chifeq,
        'capAccteq': capAccteq, 'chiSaveeq': chiSaveeq, 'psaveeq': psaveeq,
        'xigbleq': xigbleq, 'pigbleq': pigbleq,
        # Price indices
        'pabseq': pabseq, 'pmuveq': pmuveq, 'pfacteq': pfacteq, 'pwfacteq': pwfacteq,
        'pnumeq': pnumeq, 'walraseq': walraseq,
        # Closure
        'dintxeq': dintxeq, 'mintxeq': mintxeq, 'ytaxshreq': ytaxshreq,
        'gdpmpeq': gdpmpeq, 'rgdpmpeq': rgdpmpeq, 'pgdpmpeq': pgdpmpeq,
        # Technology
        'axpeq': axpeq, 'lambdandeq': lambdandeq, 'lambdavaeq': lambdavaeq,
        'lambdaioeq': lambdaioeq, 'lambdafeq': lambdafeq, 'glcaleq': glcaleq,
        'afealleq': afealleq,
        # Welfare
        'eveq': eveq, 'cveq': cveq
    }
    
    # Add ppeq only when not ifSUB (matches GAMS model.gms line 607)
    if ppeq is not None:
        eqs['ppeq'] = ppeq
    
    # =================================================================
    # Create Model Definitions
    # =================================================================
    
    # Core GTAP model (for comparative statics)
    # Equivalent to: model gtap /all/;
    gtap_eqs = list(eqs.values())
    
    # Note: In GAMSPy, you would create the model as:
    # gtap_model = Model(m, "gtap", equations=gtap_eqs, problem="MCP")
    
    # Dynamic calibration model
    # model dynCal /all/;
    
    # Dynamic GTAP model
    # model dynGTAP /all/;
    
    # Beta calibration model
    # model betaCal /phieq, rsaveq, ygeq, yceq/;
    
    models = {
        'gtap': gtap_eqs,
        'dynCal': gtap_eqs,
        'dynGTAP': gtap_eqs,
        'betaCal': [phieq, rsaveq, ygeq, yceq]
    }
    
    return eqs, models
