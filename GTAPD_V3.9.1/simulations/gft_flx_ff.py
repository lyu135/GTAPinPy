"""
Global Free Trade with Upward Sloping Natural Resource Supply Curves

This module implements Global Free Trade simulation with endogenous
natural resource supply that responds to factor prices.

Equivalent to GFTFlxFF.gms in the original GAMS implementation.
"""

import os
import sys
from typing import Dict, Any, Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from simulations.gft import run_gft


def run_gft_flx_ff(config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Run Global Free Trade with upward sloping natural resource supply.
    
    This variant allows natural resource (fixed factor) supply to
    respond elastically to changes in factor prices, modeling
    extensive margin adjustments in resource extraction.
    
    Args:
        config: Optional configuration dictionary
        
    Returns:
        Dictionary containing simulation results
    """
    if config is None:
        config = {
            'simType': 'CompStat',
            'simName': 'GFTFLXFF',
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
            'ifMCP': 1,
            # Natural resource supply elasticity
            'etaff_natres': 1.0  # Positive supply elasticity for natural resources
        }
    
    return run_gft(config)


if __name__ == "__main__":
    results = run_gft_flx_ff()
    print("\nGFT with flexible fixed factors completed!")
