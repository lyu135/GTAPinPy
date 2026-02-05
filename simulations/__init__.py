"""
GTAP Simulation Scripts

This package contains various simulation scenarios for the GTAP model:
    - comp: Model diagnostics (residual and homogeneity checks)
    - gft: Global free trade with standard specification
    - gft_cap_fix: Global free trade with exogenous capital account
    - gft_cet: Global free trade with CET implementation for domestic output
    - gft_lnd: Global free trade with upward sloping land supply curves
    - gft_flx_ff: Global free trade with upward sloping natural resource supply curves
"""

# Lazy imports
def run_comp(*args, **kwargs):
    from .comp import run_comp as _run
    return _run(*args, **kwargs)

def run_gft(*args, **kwargs):
    from .gft import run_gft as _run
    return _run(*args, **kwargs)

def run_gft_cap_fix(*args, **kwargs):
    from .gft_cap_fix import run_gft_cap_fix as _run
    return _run(*args, **kwargs)

def run_gft_cet(*args, **kwargs):
    from .gft_cet import run_gft_cet as _run
    return _run(*args, **kwargs)

def run_gft_lnd(*args, **kwargs):
    from .gft_lnd import run_gft_lnd as _run
    return _run(*args, **kwargs)

def run_gft_flx_ff(*args, **kwargs):
    from .gft_flx_ff import run_gft_flx_ff as _run
    return _run(*args, **kwargs)

__all__ = [
    'run_comp',
    'run_gft',
    'run_gft_cap_fix',
    'run_gft_cet',
    'run_gft_lnd',
    'run_gft_flx_ff'
]
