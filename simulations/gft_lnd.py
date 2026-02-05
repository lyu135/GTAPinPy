"""
Global Free Trade with Upward Sloping Land Supply Curves

This module implements Global Free Trade simulation with endogenous
land supply that responds to rental rates.

Equivalent to GFTLnd.gms in the original GAMS implementation.
"""

import os
import sys
from typing import Dict, Any, Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from simulations.gft import run_gft


def run_gft_lnd(config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Run Global Free Trade with upward sloping land supply.
    
    This variant allows land supply to respond elastically to
    changes in land rental rates, rather than treating land
    as a fixed factor.
    
    Args:
        config: Optional configuration dictionary
        
    Returns:
        Dictionary containing simulation results
    """
    if config is None:
        config = {
            'simType': 'CompStat',
            'simName': 'GFTLND',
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
            # Land supply elasticity
            'etaf_land': 0.5  # Positive supply elasticity for land
        }
    
    return run_gft(config)


if __name__ == "__main__":
    results = run_gft_lnd()
    print("\nGFT with upward sloping land supply completed!")
