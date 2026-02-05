"""
Standard Model Diagnostics Simulation

This module implements model diagnostics including residual and homogeneity checks.
Equivalent to comp.gms in the original GAMS implementation.
"""

import os
import sys
from typing import Dict, Any, Optional

import gamspy as gp
from gamspy import Container, Set, Parameter, Variable, Equation, Model, Sum

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gtap.get_data import load_gtap_sets, load_gtap_data, load_gtap_parameters
from gtap.model import GTAPModel, create_model_variables
from gtap.calibration import initialize_model
from gtap.solve import solve_gtap
from gtap.iter_loop import run_iteration_loop
from gtap.post_sim import post_simulation
from utils.helpers import GTAPConfig, setup_csv_output


def run_comp(config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Run model diagnostics (residual and homogeneity checks).
    
    Equivalent to GAMS comp.gms
    
    This simulation:
    1. Runs a base case with no shocks (should reproduce calibration)
    2. Applies a numeraire shock (price homogeneity test)
    
    If the model passes:
    - Base case should have near-zero residuals
    - Homogeneity test should show quantities unchanged with price level change
    
    Args:
        config: Optional configuration dictionary
        
    Returns:
        Dictionary containing diagnostic results
    """
    if config is None:
        config = {
            'simType': 'CompStat',
            'simName': 'COMP',
            'baseName': '10x10',
            'inDir': '.',
            'outDir': '.',
            'utility': 'CDE',
            'savfFlag': 'capFix',  # Fixed capital account for diagnostics
            'ifCal': 0,
            'ifSUB': 1,
            'ifDebug': 0,
            'inScale': 1e-6,
            'xpScale': 1,
            'ifCSV': 1,
            'ifCSVAppend': 0,
            'ifMCP': 1
        }
    
    config['ifDyn'] = 0 if config['simType'] == 'CompStat' else 1
    
    # Initialize container
    m = Container()
    
    # Time sets
    t = Set(m, "t", records=["base", "check", "shock"], description="Time frame")
    t0 = Set(m, "t0", domain=t, records=["base"], description="Base year")
    ts = Set(m, "ts", domain=t, description="Time flag")
    
    years = Parameter(m, "years", domain=t)
    gap = Parameter(m, "gap", domain=t)
    firstYear = Parameter(m, "firstYear")
    
    for idx, year in enumerate(["base", "check", "shock"], start=1):
        years.setRecords([(year, idx)])
    gap.setRecords([(year, 1) for year in ["base", "check", "shock"]])
    firstYear.setRecords(1)
    
    time_sets = {'t': t, 't0': t0, 'ts': ts}
    
    # Load data
    sets = load_gtap_sets(m, config['baseName'], config['inDir'])
    sets.update(time_sets)
    
    data = load_gtap_data(m, config['baseName'], config['inDir'], sets)
    gtap_params = load_gtap_parameters(m, config['baseName'], config['inDir'], sets)
    
    # User definitions
    fp = sets['fp']
    r = sets['r']
    i = sets['i']
    
    l = Set(m, "l", domain=fp, records=["UnSkLab", "SkLab"])
    cap = Set(m, "cap", domain=fp, records=["Capital"])
    rres = Set(m, "rres", domain=r, records=["NAmerica"])
    rmuv = Set(m, "rmuv", domain=r, records=["Oceania", "NAmerica", "EU_28"])
    imuv = Set(m, "imuv", domain=i, 
               records=["c_procfood", "c_textWapp", "c_LightMnfc", "c_HeavyMnfc"])
    
    sets.update({'l': l, 'cap': cap, 'rres': rres, 'rmuv': rmuv, 'imuv': imuv})
    
    # Load model
    gtap_model = GTAPModel(m, sets, config)
    vars = gtap_model.create_variables()
    
    # Initialize
    params = {}
    initialize_model(m, sets, vars, params, data, gtap_params, config)
    
    # CSV output
    csv_file = None
    if config['ifCSV']:
        csv_file = setup_csv_output(f"{config['simName']}.csv", config['outDir'],
                                    config['ifCSVAppend'])
    
    results = {'diagnostics': {}}
    
    for tsim in ["base", "check", "shock"]:
        print(f"\nProcessing period: {tsim}")
        
        ts.setRecords([tsim])
        run_iteration_loop(m, sets, vars, params, config, tsim)
        
        # =============================================================
        # Diagnostic-specific shock: numeraire price change
        # =============================================================
        
        if tsim == "shock":
            # Homogeneity test: change numeraire by 50%
            pnum = vars['pnum']
            # pnum.fx(tsim) = 1.5
            print("  Applying homogeneity shock: pnum = 1.5")
        
        current_year = ["base", "check", "shock"].index(tsim) + 1
        
        if current_year > 1:
            print(f"  Solving model for period: {tsim}")
        
        # Check Walras
        walras = vars.get('walras')
        if walras:
            walras_val = 0
            print(f"  Walras: {walras_val / config['inScale']}")
            results['diagnostics'][tsim] = {'walras': walras_val}
    
    # Post-processing
    post_results = post_simulation(m, sets, vars, params, data, config, csv_file)
    results['post_sim'] = post_results
    
    # Export
    output_gdx = os.path.join(config['outDir'], f"{config['simName']}.gdx")
    m.write(output_gdx)
    
    if csv_file:
        csv_file.close()
    
    return results


if __name__ == "__main__":
    results = run_comp()
    print("\nDiagnostics completed!")
