"""
GTAP Model - GAMSPy Version

This package contains the GAMSPy implementation of the GTAP (Global Trade Analysis Project)
Computable General Equilibrium model.

Original GAMS version by: GTAP Center, Purdue University
GAMSPy conversion maintains 1:1 functional correspondence with the original GAMS code.

Modules:
    - get_data: Data loading from GDX files
    - model: Core model variables, parameters, and equations
    - calibration: Model initialization and parameter calibration
    - solve: Model solution routines
    - iter_loop: Iteration loop for dynamic simulations
    - post_sim: Post-simulation processing and output
"""

# Lazy imports to avoid circular dependencies
def load_gtap_sets(*args, **kwargs):
    from .get_data import load_gtap_sets as _load
    return _load(*args, **kwargs)

def load_gtap_data(*args, **kwargs):
    from .get_data import load_gtap_data as _load
    return _load(*args, **kwargs)

def load_gtap_parameters(*args, **kwargs):
    from .get_data import load_gtap_parameters as _load
    return _load(*args, **kwargs)

def create_model_variables(*args, **kwargs):
    from .model import create_model_variables as _create
    return _create(*args, **kwargs)

def create_model_equations(*args, **kwargs):
    from .model import create_model_equations as _create
    return _create(*args, **kwargs)

def initialize_model(*args, **kwargs):
    from .calibration import initialize_model as _init
    return _init(*args, **kwargs)

def calibrate_parameters(*args, **kwargs):
    from .calibration import calibrate_parameters as _cal
    return _cal(*args, **kwargs)

def solve_gtap(*args, **kwargs):
    from .solve import solve_gtap as _solve
    return _solve(*args, **kwargs)

def run_iteration_loop(*args, **kwargs):
    from .iter_loop import run_iteration_loop as _run
    return _run(*args, **kwargs)

def post_simulation(*args, **kwargs):
    from .post_sim import post_simulation as _post
    return _post(*args, **kwargs)

# Direct class import
from .model import GTAPModel

__version__ = "1.0.0"
__author__ = "GAMSPy Conversion"

# Model type constants (equivalent to GAMS acronyms)
class UtilityType:
    CDE = "CDE"
    CD = "CD"

class CapitalClosure:
    CAP_FLEX = "capFlex"
    CAP_SHRFIX = "capShrFix"
    CAP_FIX = "capFix"
    CAP_SFIX = "capSFix"

class SimType:
    COMP_STAT = "CompStat"
    DYNAMIC = "Dynamic"
