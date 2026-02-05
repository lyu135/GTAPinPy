"""
GTAP Utility Functions

This package contains utility functions for the GTAP model:
    - merge: Merge simulation results into CSV cube
    - helpers: Common helper functions
"""

# Lazy imports
def merge_results(*args, **kwargs):
    from .merge import merge_results as _merge
    return _merge(*args, **kwargs)

def setup_csv_output(*args, **kwargs):
    from .helpers import setup_csv_output as _setup
    return _setup(*args, **kwargs)

def write_to_csv(*args, **kwargs):
    from .helpers import write_to_csv as _write
    return _write(*args, **kwargs)

def GTAPConfig(*args, **kwargs):
    from .helpers import GTAPConfig as _config
    return _config(*args, **kwargs)

__all__ = [
    'merge_results',
    'setup_csv_output',
    'write_to_csv'
]
