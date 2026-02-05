"""
Global Free Trade with CET Implementation for Domestic Output

This module implements Global Free Trade simulation with CET (Constant
Elasticity of Transformation) specification for domestic output allocation.

Equivalent to GFTCET.gms in the original GAMS implementation.
"""

import os
import sys
from typing import Dict, Any, Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from simulations.gft import run_gft


def run_gft_cet(config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Run Global Free Trade with CET domestic output.
    
    This variant uses finite CET elasticities for the domestic-export
    allocation, allowing imperfect transformation between domestic
    sales and exports.
    
    Args:
        config: Optional configuration dictionary
        
    Returns:
        Dictionary containing simulation results
    """
    if config is None:
        config = {
            'simType': 'CompStat',
            'simName': 'GFTCET',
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
            # CET specification
            'omegax_override': 4.0,  # Finite CET elasticity for domestic/export
            'omegaw_override': 8.0   # Finite CET elasticity for bilateral exports
        }
    
    return run_gft(config)


if __name__ == "__main__":
    results = run_gft_cet()
    print("\nGFT with CET implementation completed!")
