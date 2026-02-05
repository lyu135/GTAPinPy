# GTAP Model - GAMSPy Version

This directory contains a GAMSPy implementation of the GTAP (Global Trade Analysis Project) 
Computable General Equilibrium model.

## Overview

The GAMSPy version maintains a 1:1 functional correspondence with the original GAMS code,
providing the same model structure, equations, and simulation capabilities in a Python
environment.

## Directory Structure

```
.
├── gtap/                    # Core GTAP model modules
│   ├── __init__.py          # Package initialization
│   ├── get_data.py          # Data loading (getData.gms)
│   ├── model.py             # Model definition (model.gms)
│   ├── calibration.py       # Calibration (cal.gms)
│   ├── solve.py             # Solver interface (solve.gms)
│   ├── iter_loop.py         # Iteration loop (iterloop.gms)
│   └── post_sim.py          # Post-simulation (postsim.gms)
├── simulations/             # Simulation scripts
│   ├── __init__.py
│   ├── comp.py              # Model diagnostics (comp.gms)
│   ├── gft.py               # Global free trade (gft.gms)
│   ├── gft_cap_fix.py       # GFT with fixed capital (gftCapFix.gms)
│   ├── gft_cet.py           # GFT with CET (GFTCET.gms)
│   ├── gft_lnd.py           # GFT with land supply (GFTLnd.gms)
│   └── gft_flx_ff.py        # GFT with flexible factors (GFTFlxFF.gms)
├── utils/                   # Utility functions
│   ├── __init__.py
│   ├── helpers.py           # Helper functions
│   └── merge.py             # Results merging (merge.gms)
├── run_all.py               # Run all simulations (runall.cmd)
└── requirements.txt         # Python dependencies
```

## Installation

1. Install GAMSPy and dependencies:
```bash
pip install -r requirements.txt
```

2. Ensure you have a valid GAMS license (required by GAMSPy).

## Data Requirements

Before running simulations, convert HAR files to GDX format using the original
GAMS tools or provide pre-converted GDX files:

- `{baseName}Sets.gdx` - Set definitions
- `{baseName}Dat.gdx` - Base data
- `{baseName}Prm.gdx` - Parameters
- `{baseName}Emiss.gdx` - Emissions data (optional)

## Usage

### Run All Simulations

```bash
python run_all.py --base-name 10x10
```

### Run Individual Simulation

```python
from simulations.gft import run_gft

results = run_gft({
    'baseName': '10x10',
    'simName': 'MyGFT',
    'utility': 'CDE',
    'savfFlag': 'capFlex'
})
```

### Run Model Diagnostics

```python
from simulations.comp import run_comp

results = run_comp()
```

## Module Mapping (GAMS → Python)

| GAMS File      | Python Module           | Description                      |
|----------------|-------------------------|----------------------------------|
| getData.gms    | gtap/get_data.py        | Data loading from GDX            |
| model.gms      | gtap/model.py           | Model variables and equations    |
| cal.gms        | gtap/calibration.py     | Model initialization             |
| solve.gms      | gtap/solve.py           | MCP/NLP solver interface         |
| iterloop.gms   | gtap/iter_loop.py       | Iteration loop control           |
| postsim.gms    | gtap/post_sim.py        | Post-simulation processing       |
| comp.gms       | simulations/comp.py     | Model diagnostics                |
| gft.gms        | simulations/gft.py      | Global free trade simulation     |

## Configuration Options

| Option       | Description                                | Default    |
|--------------|--------------------------------------------|------------|
| simType      | Simulation type (CompStat/Dynamic)         | CompStat   |
| simName      | Output file name                           | GTAP       |
| baseName     | Base data file prefix                      | 10x10      |
| utility      | Utility function (CDE/CD)                  | CDE        |
| savfFlag     | Capital closure (capFlex/capFix/etc.)      | capFlex    |
| ifMCP        | Use MCP solver (True/False)                | True       |
| ifSUB        | Use substituted variables                  | True       |
| inScale      | Input data scale factor                    | 1e-6       |

## Model Structure

The GTAP model consists of:

1. **Production Module**: CES/Leontief production functions with value-added and 
   intermediate nests
2. **Consumption Module**: CDE/Cobb-Douglas utility for households, CES for government
   and investment
3. **Trade Module**: Armington assumption for imports, CET for domestic-export allocation
4. **Factor Markets**: Mobile (labor) and sector-specific (capital, land, natural resources)
5. **Income Distribution**: Factor income, taxes, transfers, and savings

## Notes

- This implementation requires GAMSPy which in turn requires a valid GAMS license
- The model solves as a Mixed Complementarity Problem (MCP) or Nonlinear Program (NLP)
- Results are exported to GDX files and optionally to CSV format

## Original GAMS Version

The original GAMS files are retained in the root directory for reference:
- `model.gms`, `getData.gms`, `cal.gms`, `solve.gms`, `iterloop.gms`, `postsim.gms`
- `comp.gms`, `gft.gms`, `gftCapFix.gms`, `GFTCET.gms`, `GFTLnd.gms`, `GFTFlxFF.gms`

## License

See the GTAP license terms at https://www.gtap.agecon.purdue.edu/
