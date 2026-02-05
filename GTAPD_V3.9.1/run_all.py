#!/usr/bin/env python3
"""
Run All GTAP Simulations

This script runs all global free trade simulations and merges results.
Equivalent to runall.cmd in the original GAMS implementation.

Usage:
    python run_all.py [--base-name BASE_NAME] [--in-dir IN_DIR] [--out-dir OUT_DIR]
"""

import os
import sys
import argparse
from typing import List, Dict, Any

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from simulations.gft import run_gft
from simulations.gft_cap_fix import run_gft_cap_fix
from simulations.gft_cet import run_gft_cet
from simulations.gft_lnd import run_gft_lnd
from simulations.gft_flx_ff import run_gft_flx_ff
from utils.merge import merge_results


def run_all_simulations(base_name: str = "10x10",
                        in_dir: str = ".",
                        out_dir: str = ".") -> Dict[str, Any]:
    """
    Run all global free trade simulations.
    
    Equivalent to GAMS runall.cmd:
        call gams gft       -pw=140 -ps=999999
        call gams gftCapFix -pw=140 -ps=999999
        call gams gftCET    -pw=140 -ps=999999
        call gams gftFlxFF  -pw=140 -ps=999999
        call gams gftLnd    -pw=140 -ps=999999
        merge
    
    Args:
        base_name: Base name for data files (e.g., "10x10")
        in_dir: Input directory for data files
        out_dir: Output directory for results
        
    Returns:
        Dictionary containing results from all simulations
    """
    # Common configuration
    base_config = {
        'baseName': base_name,
        'inDir': in_dir,
        'outDir': out_dir,
        'simType': 'CompStat',
        'utility': 'CDE',
        'ifCal': 0,
        'ifSUB': 1,
        'ifDebug': 0,
        'inScale': 1e-6,
        'xpScale': 1,
        'ifCSV': 1,
        'ifCSVAppend': 0,
        'ifMCP': 1
    }
    
    results = {}
    simulations = [
        ('GFT', run_gft, 'capFlex'),
        ('GFTCAPFIX', run_gft_cap_fix, 'capFix'),
        ('GFTCET', run_gft_cet, 'capFlex'),
        ('GFTFLXFF', run_gft_flx_ff, 'capFlex'),
        ('GFTLND', run_gft_lnd, 'capFlex'),
    ]
    
    print("=" * 60)
    print("GTAP Global Free Trade Simulations")
    print("=" * 60)
    
    for sim_name, sim_func, savf_flag in simulations:
        print(f"\n{'=' * 60}")
        print(f"Running: {sim_name}")
        print("=" * 60)
        
        config = base_config.copy()
        config['simName'] = sim_name
        config['savfFlag'] = savf_flag
        
        try:
            result = sim_func(config)
            results[sim_name] = result
            print(f"\n{sim_name} completed successfully!")
        except Exception as e:
            print(f"\nError in {sim_name}: {str(e)}")
            results[sim_name] = {'error': str(e)}
    
    # Merge results
    print(f"\n{'=' * 60}")
    print("Merging Results")
    print("=" * 60)
    
    sim_names = [name for name, _, _ in simulations]
    merge_results(sim_names, "AllGFT.csv", out_dir, out_dir)
    
    return results


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Run all GTAP global free trade simulations"
    )
    parser.add_argument(
        "--base-name", "-b",
        default="10x10",
        help="Base name for data files (default: 10x10)"
    )
    parser.add_argument(
        "--in-dir", "-i",
        default=".",
        help="Input directory for data files (default: current directory)"
    )
    parser.add_argument(
        "--out-dir", "-o",
        default=".",
        help="Output directory for results (default: current directory)"
    )
    
    args = parser.parse_args()
    
    results = run_all_simulations(
        base_name=args.base_name,
        in_dir=args.in_dir,
        out_dir=args.out_dir
    )
    
    print(f"\n{'=' * 60}")
    print("All Simulations Complete!")
    print("=" * 60)
    
    # Summary
    for sim_name, result in results.items():
        if 'error' in result:
            print(f"  {sim_name}: FAILED - {result['error']}")
        else:
            print(f"  {sim_name}: SUCCESS")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
