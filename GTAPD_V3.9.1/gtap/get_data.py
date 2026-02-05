"""
GTAP Data Loading Module

This module handles loading GTAP data from GDX files.
Equivalent to getData.gms in the original GAMS implementation.

Functions:
    - load_gtap_sets: Load set definitions from GDX
    - load_gtap_data: Load base data from GDX
    - load_gtap_parameters: Load model parameters from GDX
"""

import os
from typing import Dict, Any, Tuple, Optional
import gamspy as gp
from gamspy import Container, Set, Alias, Parameter


def load_gtap_sets(m: Container, base_name: str, in_dir: str = ".") -> Dict[str, Set]:
    """
    Load GTAP sets from GDX file.
    
    Equivalent to GAMS:
        $gdxin "%inDir%/%BaseName%Sets.gdx"
        $load acts, comm, marg, reg, endw, endwf, endwm, endws
        $gdxin
    
    Args:
        m: GAMSPy Container
        base_name: Base name for data files (e.g., "10x10")
        in_dir: Input directory
        
    Returns:
        Dictionary containing all loaded sets
    """
    sets_file = os.path.join(in_dir, f"{base_name}Sets.gdx")
    
    # Load sets from GDX
    m.read(sets_file, ["acts", "comm", "marg", "reg", "endw", "endwf", "endwm", "endws"])
    
    # Get references to loaded sets
    acts = m["acts"]      # Activities
    comm = m["comm"]      # Commodities
    marg = m["marg"]      # Margin commodities (subset of comm)
    reg = m["reg"]        # Regions
    endw = m["endw"]      # Endowments
    endwf = m["endwf"]    # Fixed factors
    endwm = m["endwm"]    # Mobile factors
    endws = m["endws"]    # Sluggish factors
    
    # =========================================================================
    # Create SAM sets (equivalent to GAMS set definitions in getData.gms)
    # =========================================================================
    
    # Standard SAM labels
    stdlab = Set(m, "stdlab", records=[
        "TRD",      # Trade account
        "hhd",      # Household
        "gov",      # Government
        "inv",      # Investment
        "deprY",    # Depreciation
        "tmg",      # Trade margins
        "itax",     # Indirect tax
        "ptax",     # Production tax
        "mtax",     # Import tax
        "etax",     # Export tax
        "vtax",     # Taxes on factors of production
        "vsub",     # Subsidies on factors of production
        "dtax",     # Direct taxation
        "ctax",     # Carbon tax
        "bop",      # Balance of payments account
        "tot"       # Total for row/column sums
    ], description="Standard SAM labels")
    
    # Final demand accounts (subset of stdlab)
    findem = Set(m, "findem", records=["hhd", "gov", "inv", "tmg"], 
                 description="Final demand accounts")
    
    # Create combined SAM accounts set 'is'
    # Combines: acts, comm, endw, stdlab, reg
    is_records = []
    for s in [acts, comm, endw, stdlab, reg]:
        if s.records is not None:
            is_records.extend(s.records[s.records.columns[0]].tolist())
    is_set = Set(m, "is", records=list(set(is_records)), description="SAM accounts")
    
    # Create alias js
    js = Alias(m, "js", alias_with=is_set)
    
    # Armington agents: activities + final demand
    aa_records = []
    if acts.records is not None:
        aa_records.extend(acts.records[acts.records.columns[0]].tolist())
    aa_records.extend(["hhd", "gov", "inv", "tmg"])
    aa = Set(m, "aa", records=aa_records, description="Armington agents")
    
    # Activities set (subset of aa)
    a = Set(m, "a", domain=aa, description="Activities")
    if acts.records is not None:
        a.setRecords(acts.records[acts.records.columns[0]].tolist())
    
    # Commodities set
    i = Set(m, "i", domain=is_set, description="Commodities")
    if comm.records is not None:
        i.setRecords(comm.records[comm.records.columns[0]].tolist())
    j = Alias(m, "j", alias_with=i)
    
    # Regions set
    r = Set(m, "r", domain=is_set, description="Regions")
    if reg.records is not None:
        r.setRecords(reg.records[reg.records.columns[0]].tolist())
    s = Alias(m, "s", alias_with=r)
    d = Alias(m, "d", alias_with=r)
    rp = Alias(m, "rp", alias_with=r)
    
    # Factors of production
    fp = Set(m, "fp", domain=is_set, description="Factors of production")
    if endw.records is not None:
        fp.setRecords(endw.records[endw.records.columns[0]].tolist())
    
    # Non-mobile factors (fnm)
    fnm = Set(m, "fnm", domain=fp, description="Non-mobile factors")
    if endwf.records is not None:
        fnm.setRecords(endwf.records[endwf.records.columns[0]].tolist())
    
    # Mobile factors (fm)
    fm = Set(m, "fm", domain=fp, description="Mobile factors")
    # fm = fp - fnm
    if fp.records is not None and fnm.records is not None:
        fp_list = set(fp.records[fp.records.columns[0]].tolist())
        fnm_list = set(fnm.records[fnm.records.columns[0]].tolist())
        fm.setRecords(list(fp_list - fnm_list))
    
    # Capital factor subset (GAMS gft.gms line 105: set cap(fp) "Capital factor" / Capital /)
    cap = Set(m, "cap", domain=fp, description="Capital factor")
    # Set capital to "Capital" if it exists in fp, otherwise use first mobile factor
    if fp.records is not None:
        fp_list = fp.records[fp.records.columns[0]].tolist()
        if "Capital" in fp_list:
            cap.setRecords(["Capital"])
        elif "capital" in fp_list:
            cap.setRecords(["capital"])
        elif fm.records is not None and len(fm.records) > 0:
            # Use first mobile factor as capital proxy
            cap.setRecords([fm.records[fm.records.columns[0]].iloc[0]])
    
    # Final demand sets
    fd = Set(m, "fd", domain=aa, records=["hhd", "gov", "inv", "tmg"],
             description="Domestic final demand agents")
    
    h = Set(m, "h", domain=fd, records=["hhd"], description="Households")
    gov_set = Set(m, "gov", domain=fd, records=["gov"], description="Government")
    inv_set = Set(m, "inv", domain=fd, records=["inv"], description="Investment")
    tmg_set = Set(m, "tmg", domain=fd, records=["tmg"], 
                  description="Domestic supply of trade margins services")
    
    # FDC: Final demand accounts with CES expenditure function
    fdc = Set(m, "fdc", domain=fd, records=["gov", "inv"],
              description="Final demand accounts with CES expenditure function")
    
    # Residual region for Walras check (GAMS gft.gms: set rres(r) "Residual region" / NAmerica /)
    rres = Set(m, "rres", domain=r, description="Residual region for Walras check")
    # Use first region as residual by default
    if r.records is not None and len(r.records) > 0:
        first_region = r.records[r.records.columns[0]].iloc[0]
        rres.setRecords([first_region])
    
    # Create mapping sets for aggregation (identity maps for this version)
    i0 = Alias(m, "i0", alias_with=i)
    a0 = Alias(m, "a0", alias_with=a)
    j0 = Alias(m, "j0", alias_with=i0)
    m0 = Alias(m, "m0", alias_with=i0)
    
    # Margin commodities (m is an alias for margin goods in trade)
    margin = Set(m, "m", domain=i, description="Margin commodities")
    if marg.records is not None:
        margin.setRecords(marg.records[marg.records.columns[0]].tolist())
    
    # Create mapping parameters (identity mappings)
    mapa0 = Set(m, "mapa0", domain=[a, a0], description="Activity mapping")
    mapi0 = Set(m, "mapi0", domain=[i, i0], description="Commodity mapping")
    
    # For non-aggregated version, these are identity maps
    if a.records is not None:
        mapa0_records = [(x, x) for x in a.records[a.records.columns[0]].tolist()]
        mapa0.setRecords(mapa0_records)
    if i.records is not None:
        mapi0_records = [(x, x) for x in i.records[i.records.columns[0]].tolist()]
        mapi0.setRecords(mapi0_records)
    
    return {
        'acts': acts, 'comm': comm, 'marg': marg, 'reg': reg,
        'endw': endw, 'endwf': endwf, 'endwm': endwm, 'endws': endws,
        'stdlab': stdlab, 'findem': findem, 'is': is_set, 'js': js,
        'aa': aa, 'a': a, 'i': i, 'j': j, 'r': r, 's': s, 'd': d, 'rp': rp,
        'fp': fp, 'fnm': fnm, 'fm': fm, 'cap': cap,
        'fd': fd, 'h': h, 'gov': gov_set, 'inv': inv_set, 'tmg': tmg_set, 'fdc': fdc, 'rres': rres,
        'i0': i0, 'a0': a0, 'j0': j0, 'm0': m0, 'm': margin,
        'mapa0': mapa0, 'mapi0': mapi0
    }


def load_gtap_data(m: Container, base_name: str, in_dir: str = ".",
                   sets: Optional[Dict[str, Set]] = None) -> Dict[str, Parameter]:
    """
    Load GTAP base data from GDX file.
    
    Equivalent to GAMS:
        execute_load "%inDir%/%BaseName%Dat.gdx",
            vdfb, vdfp, vmfb, vmfp, ...
    
    Args:
        m: GAMSPy Container
        base_name: Base name for data files
        in_dir: Input directory
        sets: Dictionary of sets (optional, loaded if not provided)
        
    Returns:
        Dictionary containing all loaded parameters
    """
    if sets is None:
        sets = load_gtap_sets(m, base_name, in_dir)
    
    data_file = os.path.join(in_dir, f"{base_name}Dat.gdx")
    
    # Get set references
    i0 = sets['i0']
    a0 = sets['a0']
    r = sets['r']
    fp = sets['fp']
    rp = sets['rp']
    
    # IMPORTANT: First load data from GDX (this will auto-create symbols)
    # Then get references to the loaded symbols
    symbols_to_load = [
        "vdfb", "vdfp", "vmfb", "vmfp",
        "vdpb", "vdpp", "vmpb", "vmpp",
        "vdgb", "vdgp", "vmgb", "vmgp",
        "vdib", "vdip", "vmib", "vmip",
        "evfb", "evfp", "evos",
        "vxsb", "vfob", "vcif", "vmsb",
        "vst", "vtwr",
        "save", "vdep", "vkb",
        "maks", "makb"
    ]
    
    # Load all symbols from GDX (auto-creates them in container)
    m.read(data_file, symbols_to_load)
    
    # Get references to loaded parameters
    vdfb = m["vdfb"]
    vdfp = m["vdfp"]
    vmfb = m["vmfb"]
    vmfp = m["vmfp"]
    vdpb = m["vdpb"]
    vdpp = m["vdpp"]
    vmpb = m["vmpb"]
    vmpp = m["vmpp"]
    vdgb = m["vdgb"]
    vdgp = m["vdgp"]
    vmgb = m["vmgb"]
    vmgp = m["vmgp"]
    vdib = m["vdib"]
    vdip = m["vdip"]
    vmib = m["vmib"]
    vmip = m["vmip"]
    evfb = m["evfb"]
    evfp = m["evfp"]
    evos = m["evos"]
    vxsb = m["vxsb"]
    vfob = m["vfob"]
    vcif = m["vcif"]
    vmsb = m["vmsb"]
    vst = m["vst"]
    vtwr = m["vtwr"]
    save = m["save"]
    vdep = m["vdep"]
    vkb = m["vkb"]
    maks = m["maks"]
    makb = m["makb"]
    
    # Handle pop -> pop0 rename: create pop0 as a new parameter
    pop0 = Parameter(m, "pop0", domain=[r], description="Population")
    try:
        m.loadRecordsFromGdx(data_file, symbol_names={"pop": "pop0"})
    except Exception:
        # pop might not exist in GDX, leave pop0 empty
        pass
    
    # Derived parameters
    # fbep(fp,a0,r) = 0 (factor subsidies - set to zero)
    fbep = Parameter(m, "fbep", domain=[fp, a0, r], description="Factor subsidies")
    
    # ftrv(fp,a0,r) = evfp(fp,a0,r) - evfb(fp,a0,r) (tax on factor use)
    ftrv = Parameter(m, "ftrv", domain=[fp, a0, r], description="Tax on factor use")
    ftrv[fp, a0, r] = evfp[fp, a0, r] - evfb[fp, a0, r]
    
    # ptax(i0,a0,r) = makb(i0,a0,r) - maks(i0,a0,r) (production tax)
    ptax = Parameter(m, "ptax", domain=[i0, a0, r], description="Output taxes")
    ptax[i0, a0, r] = makb[i0, a0, r] - maks[i0, a0, r]
    
    # Value of output
    tvom = Parameter(m, "tvom", domain=[a0, r], description="Value of output")
    
    return {
        'vdfb': vdfb, 'vdfp': vdfp, 'vmfb': vmfb, 'vmfp': vmfp,
        'vdpb': vdpb, 'vdpp': vdpp, 'vmpb': vmpb, 'vmpp': vmpp,
        'vdgb': vdgb, 'vdgp': vdgp, 'vmgb': vmgb, 'vmgp': vmgp,
        'vdib': vdib, 'vdip': vdip, 'vmib': vmib, 'vmip': vmip,
        'evfb': evfb, 'evfp': evfp, 'evos': evos,
        'vxsb': vxsb, 'vfob': vfob, 'vcif': vcif, 'vmsb': vmsb,
        'vst': vst, 'vtwr': vtwr,
        'save': save, 'vdep': vdep, 'vkb': vkb, 'pop0': pop0,
        'maks': maks, 'makb': makb,
        'fbep': fbep, 'ftrv': ftrv, 'ptax': ptax, 'tvom': tvom
    }


def load_gtap_parameters(m: Container, base_name: str, in_dir: str = ".",
                         sets: Optional[Dict[str, Set]] = None) -> Dict[str, Parameter]:
    """
    Load GTAP behavioral parameters from GDX file.
    
    Equivalent to GAMS:
        execute_loaddc "%inDir%/%BaseName%Prm.gdx"
            esubt=esubt, esubc=esubc, esubva=esubva, ...
    
    Args:
        m: GAMSPy Container
        base_name: Base name for data files
        in_dir: Input directory
        sets: Dictionary of sets
        
    Returns:
        Dictionary containing all loaded parameters
    """
    if sets is None:
        sets = load_gtap_sets(m, base_name, in_dir)
    
    prm_file = os.path.join(in_dir, f"{base_name}Prm.gdx")
    
    # Get set references
    a0 = sets['a0']
    i0 = sets['i0']
    r = sets['r']
    fp = sets['fp']
    
    # Load only parameters that exist in GDX file
    # Based on actual file contents: esubva, etraq, incpar, subpar, esubg, 
    # esubd, esubm, esubs, etrae
    # NOTE: rorflex is 1-D in GDX but model needs 2-D [r,t], so we skip loading it here
    # and let create_model_params.py create the correct 2-D version
    existing_params = [
        "esubva", "etraq", "incpar", "subpar", "esubg",
        "esubd", "esubm", "esubs", "etrae"
    ]
    m.read(prm_file, existing_params)
    
    # Load rorflex separately to create rorFlex0 (base year values only)
    rorflex_records = None
    try:
        import gamspy as gp
        temp_m = gp.Container()
        temp_m.read(prm_file, ["rorflex"])
        rorflex_records = temp_m["rorflex"].records
    except:
        pass
    
    # Get references to loaded parameters
    esubva = m["esubva"]
    etraq = m["etraq"]
    incpar = m["incpar"]
    subpar = m["subpar"]
    esubg = m["esubg"]
    esubd = m["esubd"]
    esubm = m["esubm"]
    esubs = m["esubs"]
    etrae = m["etrae"]
    
    # Create missing parameters with default values
    # esubt - Top level CES (ND/VA): default 0.5
    esubt = Parameter(m, "esubt", domain=[a0, r],
                      description="Top level CES substitution elasticity")
    esubt[a0, r] = 0.5
    
    # esubc - ND nest CES: default 0.5 (same as sigmand)
    esubc = Parameter(m, "esubc", domain=[a0, r],
                      description="ND nest CES substitution elasticity")
    esubc[a0, r] = 0.5
    
    # esubq - CES make elasticity: default 5.0
    esubq = Parameter(m, "esubq", domain=[i0, r],
                      description="CES make elasticity")
    esubq[i0, r] = 5.0
    
    # esubi - Investment elasticity: default 1.0
    esubi = Parameter(m, "esubi", domain=[r],
                      description="CES investment expenditure elasticity")
    esubi[r] = 1.0
    
    # rorFlex0 - base year values from rorflex in GDX (1-D)
    rorFlex0 = Parameter(m, "rorFlex0", domain=[r],
                         description="Flexibility of foreign capital (base year)")
    if rorflex_records is not None and len(rorflex_records) > 0:
        rorFlex0.setRecords(rorflex_records)
    else:
        rorFlex0[r] = 0.5
    
    return {
        'esubt': esubt, 'esubc': esubc, 'esubva': esubva,
        'etraq': etraq, 'esubq': esubq,
        'incpar': incpar, 'subpar': subpar,
        'esubg': esubg, 'esubi': esubi,
        'esubd': esubd, 'esubm': esubm, 'esubs': esubs,
        'etrae': etrae, 'rorFlex0': rorFlex0
    }


def load_emissions_data(m: Container, base_name: str, in_dir: str = ".",
                        sets: Optional[Dict[str, Set]] = None) -> Dict[str, Parameter]:
    """
    Load CO2 emissions data from GDX file (if available).
    
    Equivalent to GAMS:
        $ifthen exist "%inDir%/%BaseName%Emiss.gdx"
            execute_load "%inDir%/%BaseName%Emiss.gdx", mdf, mmf, ...
        $else
            mdf(i0,a0,r) = 0 ; ...
        $endif
    
    Args:
        m: GAMSPy Container
        base_name: Base name for data files
        in_dir: Input directory
        sets: Dictionary of sets
        
    Returns:
        Dictionary containing emissions parameters (zeros if file doesn't exist)
    """
    if sets is None:
        sets = load_gtap_sets(m, base_name, in_dir)
    
    emiss_file = os.path.join(in_dir, f"{base_name}Emiss.gdx")
    
    i0 = sets['i0']
    a0 = sets['a0']
    r = sets['r']
    
    # Define emissions parameters
    mdf = Parameter(m, "mdf", domain=[i0, a0, r],
                    description="CO2 emissions from domestic intermediate demand")
    mmf = Parameter(m, "mmf", domain=[i0, a0, r],
                    description="CO2 emissions from imported intermediate demand")
    mdp = Parameter(m, "mdp", domain=[i0, r],
                    description="CO2 emissions from domestic private demand")
    mmp = Parameter(m, "mmp", domain=[i0, r],
                    description="CO2 emissions from imported private demand")
    mdg = Parameter(m, "mdg", domain=[i0, r],
                    description="CO2 emissions from domestic public demand")
    mmg = Parameter(m, "mmg", domain=[i0, r],
                    description="CO2 emissions from imported public demand")
    mdi = Parameter(m, "mdi", domain=[i0, r],
                    description="CO2 emissions from investment demand (domestic)")
    mmi = Parameter(m, "mmi", domain=[i0, r],
                    description="CO2 emissions from investment demand (imported)")
    
    # Try to load from GDX if file exists
    if os.path.exists(emiss_file):
        m.read(emiss_file, ["mdf", "mmf", "mdp", "mmp", "mdg", "mmg", "mdi", "mmi"])
    # Otherwise parameters remain at default (zero)
    
    return {
        'mdf': mdf, 'mmf': mmf,
        'mdp': mdp, 'mmp': mmp,
        'mdg': mdg, 'mmg': mmg,
        'mdi': mdi, 'mmi': mmi
    }


def initialize_model_parameters(m: Container, sets: Dict[str, Set],
                                gtap_params: Dict[str, Parameter],
                                base_data: Dict[str, Parameter]) -> Dict[str, Parameter]:
    """
    Initialize model parameters with GTAP defaults or overrides.
    
    Equivalent to GAMS parameter initialization section in getData.gms (lines 300-379)
    
    Args:
        m: GAMSPy Container
        sets: Dictionary of sets
        gtap_params: Dictionary of loaded GTAP parameters
        base_data: Dictionary of base data
        
    Returns:
        Dictionary of initialized model parameters
    """
    from gamspy import Parameter, Number
    import math
    
    r = sets['r']
    a = sets['a']
    i = sets['i']
    aa = sets['aa']
    fp = sets['fp']
    fm = sets['fm']
    
    # Get GTAP parameters
    esubt = gtap_params['esubt']
    esubc = gtap_params['esubc']
    esubva = gtap_params['esubva']
    etraq = gtap_params['etraq']
    esubq = gtap_params['esubq']
    incpar = gtap_params['incpar']
    subpar = gtap_params['subpar']
    esubg = gtap_params['esubg']
    esubi = gtap_params['esubi']
    esubd = gtap_params['esubd']
    esubm = gtap_params['esubm']
    esubs = gtap_params['esubs']
    etrae = gtap_params['etrae']
    rorFlex0 = gtap_params['rorFlex0']
    
    # Initialize model parameters
    # sigmap: Top level CES production elasticity (ND/VA)
    sigmap = Parameter(m, "sigmap", domain=[r, a],
                       description="Top level CES production elasticity")
    
    # sigmand: CES elasticity across intermediate inputs
    sigmand = Parameter(m, "sigmand", domain=[r, a],
                        description="CES elasticity across intermediate inputs")
    
    # sigmav: CES elasticity across factors of production
    sigmav = Parameter(m, "sigmav", domain=[r, a],
                       description="CES elasticity across factors of production")
    
    # omegas: Commodity supply CET elasticity (negative of etraq)
    omegas = Parameter(m, "omegas", domain=[r, a],
                       description="Commodity supply CET elasticity")
    omegas[r, a] = -etraq[a, r]
    
    # sigmas: Commodity supply CES elasticity
    sigmas = Parameter(m, "sigmas", domain=[r, i],
                       description="Commodity supply CES elasticity")
    # sigmas = inf if esubq == 0, else 1/esubq
    # This needs conditional handling in GAMSPy
    
    # eh0 and bh0: CDE parameters
    eh0 = Parameter(m, "eh0", domain=[r, i],
                    description="CDE expansion parameter")
    bh0 = Parameter(m, "bh0", domain=[r, i],
                    description="CDE substitution parameter")
    
    # sigmag: CES government expenditure elasticity
    sigmag = Parameter(m, "sigmag", domain=[r],
                       description="CES government expenditure elasticity")
    
    # sigmai: CES investment expenditure elasticity
    sigmai_param = Parameter(m, "sigmai", domain=[r],
                             description="CES investment expenditure elasticity")
    
    # sigmam: Top level Armington elasticity
    sigmam = Parameter(m, "sigmam", domain=[r, i, aa],
                       description="Top level Armington elasticity")
    
    # sigmaw: Second level Armington elasticity
    sigmaw = Parameter(m, "sigmaw", domain=[r, i],
                       description="Second level Armington elasticity")
    
    # sigmamg: CES expenditure elasticity for margin services
    sigmamg = Parameter(m, "sigmamg", domain=[i],
                        description="CES expenditure elasticity for margin services")
    
    # omegaf: CET mobility elasticity for mobile factors
    omegaf = Parameter(m, "omegaf", domain=[r, fp],
                       description="CET mobility elasticity for mobile factors")
    
    # Additional parameters
    omegax = Parameter(m, "omegax", domain=[r, i],
                       description="Top level output CET elasticity")
    # Default: omegax = inf (perfect transformation)
    
    omegaw = Parameter(m, "omegaw", domain=[r, i],
                       description="Second level export CET elasticity")
    # Default: omegaw = inf
    
    etaf = Parameter(m, "etaf", domain=[r, fp],
                     description="Aggregate factor supply elasticity")
    # Default: etaf = 0
    
    etaff = Parameter(m, "etaff", domain=[r, fp, a],
                      description="Sector specific supply elasticity")
    # Default: etaff = 0
    
    mdtx0 = Parameter(m, "mdtx0", domain=[r],
                      description="Initial marginal tax rate")
    
    return {
        'sigmap': sigmap, 'sigmand': sigmand, 'sigmav': sigmav,
        'omegas': omegas, 'sigmas': sigmas,
        'eh0': eh0, 'bh0': bh0,
        'sigmag': sigmag, 'sigmai': sigmai_param,
        'sigmam': sigmam, 'sigmaw': sigmaw, 'sigmamg': sigmamg,
        'omegaf': omegaf, 'omegax': omegax, 'omegaw': omegaw,
        'etaf': etaf, 'etaff': etaff, 'mdtx0': mdtx0
    }
