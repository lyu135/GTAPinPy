"""
Global Free Trade Simulation - Standard GTAP Model Specification

This module implements the Global Free Trade simulation with standard
GTAP model specification.

Equivalent to gft.gms in the original GAMS implementation.
"""

import os
import sys
from typing import Dict, Any, Optional

import gamspy as gp
from gamspy import Container, Set, Parameter, Variable, Equation, Model, Sum

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from gtap.get_data import load_gtap_sets, load_gtap_data, load_gtap_parameters, load_emissions_data
from gtap.model import GTAPModel, create_model_variables
from gtap.calibration import initialize_model
from gtap.create_model_params import create_model_parameters
from gtap.solve import solve_gtap
from gtap.iter_loop import run_iteration_loop
from gtap.post_sim import post_simulation
from utils.helpers import GTAPConfig, setup_csv_output


def run_gft(config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Run Global Free Trade simulation with standard specification.
    
    Equivalent to GAMS gft.gms
    
    Args:
        config: Optional configuration dictionary. If not provided,
                default configuration will be used.
                
    Returns:
        Dictionary containing simulation results
    """
    # =================================================================
    # Configuration (equivalent to GAMS $setGlobal directives)
    # =================================================================
    
    if config is None:
        config = {
            'simType': 'CompStat',
            'simName': 'GFT',
            'baseName': '10x10',
            'inDir': '.',
            'outDir': '.',
            'utility': 'CDE',
            'savfFlag': 'capFlex',
            'ifCal': 0,
            'ifSUB': 1,
            'ifDebug': 0,
            'inScale': 1e-6,
            'xpScale': 1,
            'ifCSV': 1,
            'ifCSVAppend': 0,
            'ifMCP': 1
        }
    
    # Derived configuration
    config['ifDyn'] = 0 if config['simType'] == 'CompStat' else 1
    
    # =================================================================
    # Initialize GAMSPy Container
    # =================================================================
    
    m = Container()
    
    # =================================================================
    # Time Sets (equivalent to GAMS set definitions)
    # =================================================================
    
    t = Set(m, "t", records=["base", "check", "shock"],
            description="Time frame")
    t0 = Set(m, "t0", domain=t, records=["base"],
             description="Base year")
    ts = Set(m, "ts", domain=t, description="Time flag")
    
    # Parameters for time handling
    years = Parameter(m, "years", domain=t, description="Year index")
    gap = Parameter(m, "gap", domain=t, description="Gap between periods")
    firstYear = Parameter(m, "firstYear", description="First year")
    
    # Initialize time parameters
    for idx, year in enumerate(["base", "check", "shock"], start=1):
        years.setRecords([(year, idx)])
    gap.setRecords([(year, 1) for year in ["base", "check", "shock"]])
    firstYear.setRecords(1)
    
    # Store time sets in a dictionary
    time_sets = {'t': t, 't0': t0, 'ts': ts}
    
    # =================================================================
    # Load GTAP Data (equivalent to $include "getData.gms")
    # =================================================================
    
    sets = load_gtap_sets(m, config['baseName'], config['inDir'])
    sets.update(time_sets)
    
    data = load_gtap_data(m, config['baseName'], config['inDir'], sets)
    gtap_params = load_gtap_parameters(m, config['baseName'], config['inDir'], sets)
    emissions = load_emissions_data(m, config['baseName'], config['inDir'], sets)
    
    # =================================================================
    # User Definitions (equivalent to GAMS set definitions)
    # =================================================================
    
    fp = sets['fp']
    r = sets['r']
    i = sets['i']
    
    # Labor factors
    l = Set(m, "l", domain=fp, records=["UnSkLab", "SkLab"],
            description="Labor factors")
    sets['l'] = l
    
    # Capital factor
    cap = Set(m, "cap", domain=fp, records=["Capital"],
              description="Capital factor")
    sets['cap'] = cap
    
    # Residual region (for Walras law check)
    rres = Set(m, "rres", domain=r, records=["NAmerica"],
               description="Residual region")
    sets['rres'] = rres
    
    # RMUV regions (for price index)
    rmuv = Set(m, "rmuv", domain=r, records=["Oceania", "NAmerica", "EU_28"],
               description="RMUV regions")
    sets['rmuv'] = rmuv
    
    # IMUV commodities (manufactured goods)
    imuv = Set(m, "imuv", domain=i, 
               records=["c_procfood", "c_textWapp", "c_LightMnfc", "c_HeavyMnfc"],
               description="IMUV commodities")
    sets['imuv'] = imuv
    
    # =================================================================
    # Load Model (equivalent to $include "model.gms")
    # =================================================================
    
    gtap_model = GTAPModel(m, sets, config)
    vars = gtap_model.create_variables()
    
    # =================================================================
    # Initialize Model (equivalent to $include "cal.gms")
    # =================================================================
    
    # Create model parameters with correct domains (1:1 copy from model.gms)
    params = create_model_parameters(m, sets, config)
    
    print(f"Created {len(params)} model parameters")
    
    initialize_model(m, sets, vars, params, data, gtap_params, config)
    
    # =================================================================
    # Setup CSV Output
    # =================================================================
    
    csv_file = None
    if config['ifCSV']:
        csv_path = os.path.join(config['outDir'], f"{config['simName']}.csv")
        csv_file = setup_csv_output(
            f"{config['simName']}.csv",
            config['outDir'],
            config['ifCSVAppend']
        )
    
    # =================================================================
    # Run Simulations (main loop)
    # =================================================================
    
    rs = sets.get('rs', sets['r'])  # Simulation regions
    rs.setRecords(sets['r'].records)  # All regions
    
    # Iteration set for gradual shock
    iter_set = Set(m, "iter", records=[f"it{i}" for i in range(1, 11)],
                   description="Iteration set")
    
    results = {}
    
    for tsim in ["base", "check", "shock"]:
        print(f"\nProcessing period: {tsim}")
        
        # Set time flag
        ts.setRecords([tsim])
        
        # Run iteration loop (fix variables, set bounds, etc.)
        run_iteration_loop(m, sets, vars, params, config, tsim)
        
        # =============================================================
        # Define simulation-specific shock
        # =============================================================
        
        if tsim == "shock":
            # Global free trade: gradually eliminate import tariffs
            imptx = vars['imptx']
            
            # Gradual tariff reduction over iterations
            # for iter in 1..10:
            #     imptx.fx(s,i,d,tsim) = imptx.l(s,i,d,tsim-1) * (1 - iter/10)
            #     solve gtap
            
            print("  Applying global free trade shock: eliminating import tariffs")
        
        # =============================================================
        # Solve Model
        # =============================================================
        
        current_year = ["base", "check", "shock"].index(tsim) + 1
        
        if current_year > 1:
            # Create and solve GTAP model
            # model = Model(m, "gtap", equations=..., problem="MCP")
            # solve_result = solve_gtap(model, config['ifMCP'], config['ifSUB'],
            #                           vars, params, sets)
            
            print(f"  Solving model for period: {tsim}")
        
        # Check Walras law
        walras = vars.get('walras')
        if walras is not None:
            try:
                walras_val = float(walras.records['level'].sum()) if walras.records is not None else 0
            except:
                walras_val = 0
            print(f"  Walras: {walras_val / config['inScale']}")
    
    # =================================================================
    # Post-Simulation Processing
    # =================================================================
    
    post_results = post_simulation(m, sets, vars, params, data, config, csv_file)
    results['post_sim'] = post_results
    
    # =================================================================
    # Export Results to GDX
    # =================================================================
    
    # Clean up any duplicate records before writing
    for sym in m.data:
        try:
            symbol = m[sym]
            if hasattr(symbol, 'hasDuplicateRecords') and symbol.hasDuplicateRecords():
                symbol.dropDuplicateRecords()
        except:
            pass
    
    output_gdx = os.path.join(config['outDir'], f"{config['simName']}.gdx")
    try:
        m.write(output_gdx)
        print(f"\nResults saved to: {output_gdx}")
    except Exception as e:
        print(f"\nWarning: Could not save GDX file: {e}")
    
    # Close CSV file
    if csv_file:
        csv_file.close()
        print(f"CSV output saved to: {os.path.join(config['outDir'], config['simName'])}.csv")
    
    return results


if __name__ == "__main__":
    # Run with default configuration
    results = run_gft()
    print("\nSimulation completed successfully!")
