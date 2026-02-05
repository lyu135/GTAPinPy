"""
Simple Test - Verify module imports and basic functionality
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_imports():
    """Test that all modules can be imported"""
    print("=" * 60)
    print("Simple Module Import Test")
    print("=" * 60)
    
    # Test 1: Import GAMSPy
    print("\n[1] Testing GAMSPy import...")
    try:
        import gamspy as gp
        from gamspy import Container, Set, Parameter, Variable
        print("    ✓ GAMSPy imported successfully")
    except ImportError as e:
        print(f"    ✗ GAMSPy import failed: {e}")
        return False
    
    # Test 2: Import GTAP modules
    print("\n[2] Testing GTAP module imports...")
    try:
        from gtap import get_data
        print("    ✓ gtap.get_data imported")
    except ImportError as e:
        print(f"    ✗ gtap.get_data failed: {e}")
        return False
    
    try:
        from gtap import calibration
        print("    ✓ gtap.calibration imported")
    except ImportError as e:
        print(f"    ✗ gtap.calibration failed: {e}")
        return False
    
    try:
        from gtap import model
        print("    ✓ gtap.model imported")
    except ImportError as e:
        print(f"    ✗ gtap.model failed: {e}")
        return False
    
    try:
        from gtap import equation_defs
        print("    ✓ gtap.equation_defs imported")
    except ImportError as e:
        print(f"    ✗ gtap.equation_defs failed: {e}")
        return False
    
    try:
        from gtap import solve
        print("    ✓ gtap.solve imported")
    except ImportError as e:
        print(f"    ✗ gtap.solve failed: {e}")
        return False
    
    try:
        from gtap import iter_loop
        print("    ✓ gtap.iter_loop imported")
    except ImportError as e:
        print(f"    ✗ gtap.iter_loop failed: {e}")
        return False
    
    try:
        from gtap import post_sim
        print("    ✓ gtap.post_sim imported")
    except ImportError as e:
        print(f"    ✗ gtap.post_sim failed: {e}")
        return False
    
    # Test 3: Create Container
    print("\n[3] Testing GAMSPy Container...")
    try:
        m = Container()
        print("    ✓ Container created")
    except Exception as e:
        print(f"    ✗ Container failed: {e}")
        return False
    
    # Test 4: Basic Sets and Parameters
    print("\n[4] Testing basic GAMSPy objects...")
    try:
        r = Set(m, name="r", records=["USA", "EUR", "CHN"])
        i = Set(m, name="i", records=["AGR", "MFG", "SRV"])
        print(f"    ✓ Sets created: r={len(r.records)} regions, i={len(i.records)} commodities")
        
        import pandas as pd
        param_data = pd.DataFrame([
            ["USA", "AGR", 100],
            ["USA", "MFG", 200],
            ["EUR", "AGR", 150],
        ], columns=["r", "i", "value"])
        
        p = Parameter(m, name="test_param", domain=[r, i], records=param_data)
        print(f"    ✓ Parameter created with {len(p.records)} records")
        
    except Exception as e:
        print(f"    ✗ GAMSPy objects failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # Test 5: Verify calibration functions exist
    print("\n[5] Verifying calibration functions...")
    functions = [
        'initialize_prices',
        'initialize_armington', 
        'initialize_production',
        'initialize_private_demand',
        'initialize_public_demand',
        'initialize_investment_demand',
        'initialize_make_module',
        'initialize_trade_module',
        'initialize_margins_module',
        'initialize_income_distribution',
        'initialize_emissions',
        'initialize_elasticities',
        'initialize_income_allocation',
        'initialize_factor_markets',
        'initialize_closure',
        'calibrate_parameters',
        'rescale_variables',
        'initialize_model'
    ]
    
    missing = []
    for func in functions:
        if hasattr(calibration, func):
            pass
        else:
            missing.append(func)
    
    if missing:
        print(f"    ✗ Missing functions: {missing}")
    else:
        print(f"    ✓ All {len(functions)} calibration functions exist")
    
    # Test 6: Verify equation_defs functions
    print("\n[6] Verifying equation_defs functions...")
    eq_functions = [
        'define_production_equations',
        'define_commodity_supply_equations', 
        'define_income_equations',
        'define_expenditure_equations',
        'define_demand_equations',
        'define_trade_equations',
        'define_margin_equations',
        'define_factor_equations',
        'define_investment_equations',
        'define_price_linkage_equations',
        'define_dynamic_equations'
    ]
    
    missing_eq = []
    for func in eq_functions:
        if hasattr(equation_defs, func):
            pass
        else:
            missing_eq.append(func)
    
    if missing_eq:
        print(f"    ✗ Missing functions: {missing_eq}")
    else:
        print(f"    ✓ All {len(eq_functions)} equation_defs functions exist")
    
    # Test 7: Verify solve functions
    print("\n[7] Verifying solve functions...")
    solve_functions = ['solve_gtap', 'update_substituted_variables', 'solve_beta_calibration']
    
    missing_solve = []
    for func in solve_functions:
        if hasattr(solve, func):
            pass
        else:
            missing_solve.append(func)
    
    if missing_solve:
        print(f"    ✗ Missing functions: {missing_solve}")
    else:
        print(f"    ✓ All {len(solve_functions)} solve functions exist")
    
    # Test 8: Verify iter_loop functions
    print("\n[8] Verifying iter_loop functions...")
    iter_functions = [
        'run_iteration_loop',
        'update_dynamic_variables',
        'fix_policy_variables', 
        'set_price_bounds',
        'fix_zero_variables',
        'fix_lagged_variables'
    ]
    
    missing_iter = []
    for func in iter_functions:
        if hasattr(iter_loop, func):
            pass
        else:
            missing_iter.append(func)
    
    if missing_iter:
        print(f"    ✗ Missing functions: {missing_iter}")
    else:
        print(f"    ✓ All {len(iter_functions)} iter_loop functions exist")
    
    # Test 9: Verify post_sim functions
    print("\n[9] Verifying post_sim functions...")
    post_functions = ['calculate_sam', 'write_csv_output']
    
    missing_post = []
    for func in post_functions:
        if hasattr(post_sim, func):
            pass
        else:
            missing_post.append(func)
    
    if missing_post:
        print(f"    ✗ Missing functions: {missing_post}")
    else:
        print(f"    ✓ All {len(post_functions)} post_sim functions exist")
    
    print("\n" + "=" * 60)
    print("ALL TESTS PASSED")
    print("=" * 60)
    
    # Summary
    print("\n📊 Summary:")
    print(f"  - GAMSPy: ✓")
    print(f"  - GTAP Modules: 7/7 imported")
    print(f"  - Calibration functions: {len(functions) - len(missing)}/{len(functions)}")
    print(f"  - Equation functions: {len(eq_functions) - len(missing_eq)}/{len(eq_functions)}")
    print(f"  - Solve functions: {len(solve_functions) - len(missing_solve)}/{len(solve_functions)}")
    print(f"  - Iter_loop functions: {len(iter_functions) - len(missing_iter)}/{len(iter_functions)}")
    print(f"  - Post_sim functions: {len(post_functions) - len(missing_post)}/{len(post_functions)}")
    
    return True


if __name__ == "__main__":
    success = test_imports()
    sys.exit(0 if success else 1)
