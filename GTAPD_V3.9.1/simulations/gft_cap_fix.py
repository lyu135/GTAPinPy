"""
Global Free Trade with Exogenous Capital Account

This module implements Global Free Trade simulation with fixed capital account.
Equivalent to gftCapFix.gms in the original GAMS implementation.
"""

import os
import sys
from typing import Dict, Any, Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from simulations.gft import run_gft


def run_gft_cap_fix(config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Run Global Free Trade with exogenous capital account.
    
    This variant fixes foreign savings at base year levels, preventing
    capital flows from adjusting to trade liberalization.
    
    Args:
        config: Optional configuration dictionary
        
    Returns:
        Dictionary containing simulation results
    """
    if config is None:
        config = {
            'simType': 'CompStat',
            'simName': 'GFTCAPFIX',
            'baseName': '10x10',
            'inDir': '.',
            'outDir': '.',
            'utility': 'CDE',
            'savfFlag': 'capFix',  # Fixed capital account
            'ifCal': 0,
            'ifSUB': 1,
            'ifDebug': 0,
            'inScale': 1e-6,
            'xpScale': 1,
            'ifCSV': 1,
            'ifCSVAppend': 0,
            'ifMCP': 1
        }
    
    return run_gft(config)


if __name__ == "__main__":
    results = run_gft_cap_fix()
    print("\nGFT with fixed capital account completed!")
