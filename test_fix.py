#!/usr/bin/env python3
"""
Test script to verify the GTAP parameter dimension fix.
Using the new create_model_params.py module.
"""

import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from gamspy import Container, Set, Alias

# Log function
def log_debug(location, message, data):
    log_path = "/Users/lvyou/Downloads/War/.cursor/debug.log"
    log_data = {
        "sessionId": "debug-session",
        "runId": "run1",
        "hypothesisId": "ALL",
        "location": location,
        "message": message,
        "data": data,
        "timestamp": __import__('time').time()
    }
    with open(log_path, "a") as f:
        f.write(json.dumps(log_data) + "\n")

print("=" * 70)
print("GTAP 参数维度修复测试 (使用 create_model_params)")
print("=" * 70)

try:
    # Step 1: Load sets
    from gtap.get_data import load_gtap_sets, load_gtap_data, load_gtap_parameters
    from gtap.create_model_params import create_model_parameters
    
    m = Container()
    
    log_debug("test_fix:step1", "Loading sets", {})
    print("\n[1] 加载集合...")
    
    sets = load_gtap_sets(m, "10x10", ".")
    
    # Create time set
    t = Set(m, "t", records=["base", "sim"], description="Time")
    t0 = Set(m, "t0", domain=t, records=["base"], description="Base year")
    sets['t'] = t
    sets['t0'] = t0
    
    # Ensure rp alias exists
    if 'rp' not in sets:
        sets['rp'] = Alias(m, "rp", alias_with=sets['r'])
    
    log_debug("test_fix:step2", "Sets loaded", {
        "set_keys": list(sets.keys()),
        "has_t": 't' in sets,
        "r_count": len(sets['r'].records) if sets['r'].records is not None else 0
    })
    
    print(f"  ✓ 集合加载完成: {len(sets)} 个集合")
    print(f"    - 区域 (r): {len(sets['r'].records) if sets['r'].records is not None else 0}")
    print(f"    - 商品 (i): {len(sets['i'].records) if sets['i'].records is not None else 0}")
    print(f"    - 活动 (a): {len(sets['a'].records) if sets['a'].records is not None else 0}")
    
    # Step 2: Create model parameters using the new function
    print("\n[2] 创建模型参数 (使用 create_model_parameters)...")
    
    params = create_model_parameters(m, sets, {})
    
    log_debug("test_fix:step3", "Model params created", {
        "num_params": len(params),
        "params_keys": list(params.keys())[:20]  # First 20 keys
    })
    
    print(f"  ✓ 创建了 {len(params)} 个参数")
    
    # Step 3: Verify key parameters have correct domains
    print("\n[3] 验证关键参数的域...")
    
    key_params = ['io', 'af', 'alphad', 'alpham', 'alphaa', 'sigmam', 'and_', 'ava']
    for pname in key_params:
        if pname in params:
            p = params[pname]
            domain_str = ', '.join([d.name if hasattr(d, 'name') else str(d) for d in p.domain])
            print(f"  ✓ {pname}: [{domain_str}]")
            log_debug(f"test_fix:param_{pname}", f"Parameter {pname} domain", {
                "domain": domain_str
            })
        else:
            print(f"  ✗ {pname}: 不存在!")
    
    # Step 4: Try equation definition with new parameters
    print("\n[4] 尝试创建方程...")
    
    from gamspy import Variable, Equation, Sum
    
    r = sets['r']
    i = sets['i']
    a = sets['a']
    aa = sets['aa']
    fp = sets['fp']
    
    # Get parameters
    io = params['io']
    af = params['af']
    sigmand = params['sigmand']
    sigmav = params['sigmav']
    
    # Create test variables
    xa = Variable(m, "xa_test", domain=[r, i, aa, t], description="Armington demand")
    nd = Variable(m, "nd_test", domain=[r, a, t], description="ND demand")
    pa = Variable(m, "pa_test", domain=[r, i, aa, t], description="Armington price")
    pnd = Variable(m, "pnd_test", domain=[r, a, t], description="ND price")
    va = Variable(m, "va_test", domain=[r, a, t], description="VA demand")
    xf = Variable(m, "xf_test", domain=[r, fp, a, t], description="Factor demand")
    pva = Variable(m, "pva_test", domain=[r, a, t], description="VA price")
    pfa = Variable(m, "pfa_test", domain=[r, fp, a, t], description="Factor price")
    
    # Initialize
    xa.l[r, i, aa, t] = 1.0
    nd.l[r, a, t] = 1.0
    pa.l[r, i, aa, t] = 1.0
    pnd.l[r, a, t] = 1.0
    
    # Test xapeq equation (this was failing before)
    # GAMS: xa(r,i,a,t) =e= io(r,i,a,t)*nd(r,a,t)*(pnd(r,a,t)/pa(r,i,a,t))**sigmand(r,a)
    print("  测试 xapeq 方程 (io 使用 4 维)...")
    
    xapeq = Equation(m, "xapeq_test", domain=[r, i, a, t], description="Intermediate demand")
    
    try:
        xapeq[r, i, a, t] = (
            xa[r, i, a, t] == io[r, i, a, t] * nd[r, a, t] 
            * (pnd[r, a, t] / pa[r, i, a, t]) ** sigmand[r, a]
        )
        print(f"  ✓ xapeq 方程定义成功!")
        log_debug("test_fix:xapeq", "xapeq equation SUCCESS", {"status": "success"})
    except Exception as e:
        print(f"  ✗ xapeq 方程定义失败: {e}")
        log_debug("test_fix:xapeq", "xapeq equation FAILED", {"error": str(e)})
        raise
    
    # Test xfeq equation (af uses 4 dimensions)
    # GAMS: xf(r,fp,a,t) =e= af(r,fp,a,t)*va(r,a,t)*(pva(r,a,t)/pfa(r,fp,a,t))**sigmav(r,a)
    print("  测试 xfeq 方程 (af 使用 4 维)...")
    
    xfeq = Equation(m, "xfeq_test", domain=[r, fp, a, t], description="Factor demand")
    
    try:
        xfeq[r, fp, a, t] = (
            xf[r, fp, a, t] == af[r, fp, a, t] * va[r, a, t]
            * (pva[r, a, t] / pfa[r, fp, a, t]) ** sigmav[r, a]
        )
        print(f"  ✓ xfeq 方程定义成功!")
        log_debug("test_fix:xfeq", "xfeq equation SUCCESS", {"status": "success"})
    except Exception as e:
        print(f"  ✗ xfeq 方程定义失败: {e}")
        log_debug("test_fix:xfeq", "xfeq equation FAILED", {"error": str(e)})
        raise
    
    # Test Armington equation with alphad, alpham
    print("  测试 Armington 方程 (alphad, alpham 使用 4 维)...")
    
    alphad = params['alphad']
    alpham = params['alpham']
    sigmam = params['sigmam']
    
    xd = Variable(m, "xd_test", domain=[r, i, aa, t], description="Domestic demand")
    pdp = Variable(m, "pdp_test", domain=[r, i, aa, t], description="Domestic price")
    
    xdeq = Equation(m, "xdeq_test", domain=[r, i, aa, t], description="Domestic demand")
    
    try:
        xdeq[r, i, aa, t] = (
            xd[r, i, aa, t] == alphad[r, i, aa, t] * xa[r, i, aa, t]
            * (pa[r, i, aa, t] / pdp[r, i, aa, t]) ** sigmam[r, i, aa]
        )
        print(f"  ✓ xdeq 方程定义成功!")
        log_debug("test_fix:xdeq", "xdeq equation SUCCESS", {"status": "success"})
    except Exception as e:
        print(f"  ✗ xdeq 方程定义失败: {e}")
        log_debug("test_fix:xdeq", "xdeq equation FAILED", {"error": str(e)})
        raise
    
    print("\n" + "=" * 70)
    print("✓ 所有测试通过!")
    print("=" * 70)
    
    log_debug("test_fix:complete", "All tests passed", {"status": "success"})

except Exception as e:
    import traceback
    log_debug("test_fix:error", "Test failed", {
        "error": str(e),
        "traceback": traceback.format_exc()
    })
    print(f"\n✗ 错误: {e}")
    traceback.print_exc()
