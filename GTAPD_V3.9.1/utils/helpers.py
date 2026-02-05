"""
Helper functions for GTAP model

This module provides common utility functions used across the GTAP model.
"""

import os
from typing import Optional, TextIO, Union
import pandas as pd


def setup_csv_output(filename: str, output_dir: str = ".", append: bool = False) -> TextIO:
    """
    Setup CSV output file for results.
    
    Equivalent to GAMS:
        file csv / "%outDir%/%simName%.csv" /
        if(ifCSVAppend, csv.ap = 1; else csv.ap = 0;)
        put csv ;
        put "Variable,Region,Sector,Qualifier,Year,Value" / ;
    
    Args:
        filename: Name of the CSV file
        output_dir: Directory for output files
        append: Whether to append to existing file
        
    Returns:
        File handle for CSV output
    """
    filepath = os.path.join(output_dir, filename)
    mode = 'a' if append else 'w'
    
    f = open(filepath, mode)
    
    if not append:
        f.write("Variable,Region,Sector,Qualifier,Year,Value\n")
    
    return f


def write_to_csv(f: TextIO, variable: str, region: str, sector: str, 
                 qualifier: str, year: Union[str, int], value: float) -> None:
    """
    Write a single record to CSV file.
    
    Args:
        f: File handle
        variable: Variable name
        region: Region identifier
        sector: Sector identifier
        qualifier: Additional qualifier
        year: Time period
        value: Numeric value
    """
    f.write(f"{variable},{region},{sector},{qualifier},{year},{value:.9f}\n")


def create_debug_file(filename: str, output_dir: str = ".") -> TextIO:
    """
    Create debug output file.
    
    Equivalent to GAMS:
        file debug / "%outDir%/%simName%DBG.csv" /
    """
    filepath = os.path.join(output_dir, filename)
    f = open(filepath, 'w')
    f.write("Var,Region,Sector,Qual,Year,Value\n")
    return f


class GTAPConfig:
    """
    Configuration class for GTAP model simulation.
    
    Equivalent to GAMS scalar declarations and $setGlobal directives.
    """
    
    def __init__(self,
                 sim_type: str = "CompStat",
                 sim_name: str = "GTAP",
                 base_name: str = "10x10",
                 in_dir: str = ".",
                 out_dir: str = ".",
                 utility: str = "CDE",
                 savf_flag: str = "capFlex",
                 if_cal: int = 0,
                 if_sub: int = 1,
                 if_debug: int = 0,
                 in_scale: float = 1e-6,
                 xp_scale: float = 1,
                 if_csv: int = 1,
                 if_csv_append: int = 0,
                 if_mcp: int = 1):
        """
        Initialize GTAP configuration.
        
        Args:
            sim_type: Simulation type ("CompStat" or "Dynamic")
            sim_name: Name of the simulation
            base_name: Base name for data files (e.g., "10x10")
            in_dir: Input directory
            out_dir: Output directory
            utility: Utility function type ("CDE" or "CD")
            savf_flag: Capital account closure ("capFlex", "capFix", etc.)
            if_cal: Set to 1 to calibrate dynamically
            if_sub: Set to 1 to reduce model size
            if_debug: Set to 1 to debug calibration
            in_scale: Scale for input data
            xp_scale: Scale factor for output
            if_csv: Flag for CSV file output
            if_csv_append: Flag to append to existing CSV file
            if_mcp: Set to 1 to solve using MCP
        """
        self.sim_type = sim_type
        self.sim_name = sim_name
        self.base_name = base_name
        self.in_dir = in_dir
        self.out_dir = out_dir
        self.utility = utility
        self.savf_flag = savf_flag
        self.if_cal = if_cal
        self.if_sub = bool(if_sub)
        self.if_debug = bool(if_debug)
        self.in_scale = in_scale
        self.xp_scale = xp_scale
        self.if_csv = bool(if_csv)
        self.if_csv_append = bool(if_csv_append)
        self.if_mcp = bool(if_mcp)
        
        # Derived flags
        self.if_dyn = 0 if sim_type == "CompStat" else 1
    
    def get_data_path(self, suffix: str) -> str:
        """Get full path for data file."""
        return os.path.join(self.in_dir, f"{self.base_name}{suffix}.gdx")
    
    def get_output_path(self, suffix: str = "") -> str:
        """Get full path for output file."""
        ext = suffix if suffix else ".gdx"
        return os.path.join(self.out_dir, f"{self.sim_name}{ext}")


def kronecker_delta(i: str, j: str) -> int:
    """
    Kronecker delta function.
    
    Equivalent to GAMS: kron(is,is) = 1
    
    Returns 1 if i == j, 0 otherwise.
    """
    return 1 if i == j else 0


def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """
    Safe division that handles zero denominators.
    
    Args:
        numerator: The numerator
        denominator: The denominator
        default: Value to return if denominator is zero
        
    Returns:
        numerator/denominator or default if denominator is zero
    """
    if denominator == 0:
        return default
    return numerator / denominator
