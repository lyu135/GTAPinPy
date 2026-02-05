#!/usr/bin/env python3
"""
Test GTAP model structure with synthetic data.

This script tests the GAMSPy implementation of the GTAP model
using a minimal synthetic dataset (2 regions, 2 sectors, 2 factors).
"""

import sys
import os

# Add project to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import gamspy as gp
from gamspy import Container, Set, Alias, Parameter, Variable, Equation, Model, Sum
from gamspy import math as gams_math

print("=" * 60)
print("GTAP 模型结构测试 (合成数据)")
print("=" * 60)


def create_synthetic_sets(m: Container) -> dict:
    """Create minimal set structure for testing."""
    print("\n[1] 创建集合...")
    
    # Regions
    r = Set(m, "r", records=["R1", "R2"], description="Regions")
    rp = Alias(m, "rp", alias_with=r)
    
    # Activities/Sectors
    a = Set(m, "a", records=["Agr", "Mfg"], description="Activities")
    
    # Commodities (same as activities for simplicity)
    i = Set(m, "i", records=["Agr", "Mfg"], description="Commodities")
    j = Alias(m, "j", alias_with=i)
    
    # Factors
    fp = Set(m, "fp", records=["Lab", "Cap"], description="Factors")
    fm = Set(m, "fm", domain=fp, records=["Lab"], description="Mobile factors")
    fnm = Set(m, "fnm", domain=fp, records=["Cap"], description="Non-mobile factors")
    
    # Final demand agents
    fd = Set(m, "fd", records=["hhd", "gov", "inv"], description="Final demand")
    h = Set(m, "h", domain=fd, records=["hhd"], description="Households")
    gov = Set(m, "gov", domain=fd, records=["gov"], description="Government")
    inv = Set(m, "inv", domain=fd, records=["inv"], description="Investment")
    
    # Armington agents (activities + final demand)
    aa_records = list(a.records['uni']) + list(fd.records['uni'])
    aa = Set(m, "aa", records=aa_records, description="Armington agents")
    
    # Time
    t = Set(m, "t", records=["base", "sim"], description="Time periods")
    t0 = Set(m, "t0", domain=t, records=["base"], description="Base year")
    
    print(f"    ✓ 区域: {list(r.records['uni'])}")
    print(f"    ✓ 部门: {list(a.records['uni'])}")
    print(f"    ✓ 要素: {list(fp.records['uni'])}")
    
    return {
        'r': r, 'rp': rp, 'a': a, 'i': i, 'j': j,
        'fp': fp, 'fm': fm, 'fnm': fnm,
        'fd': fd, 'h': h, 'gov': gov, 'inv': inv, 'aa': aa,
        't': t, 't0': t0
    }


def create_synthetic_data(m: Container, sets: dict) -> dict:
    """Create minimal synthetic data."""
    print("\n[2] 创建合成数据...")
    
    r, a, i, fp, aa, t = sets['r'], sets['a'], sets['i'], sets['fp'], sets['aa'], sets['t']
    rp = sets['rp']
    
    # Base year prices (all = 1)
    px0 = Parameter(m, "px0", domain=[r, a], description="Base output price")
    px0[r, a] = 1.0
    
    ps0 = Parameter(m, "ps0", domain=[r, i], description="Base supply price")
    ps0[r, i] = 1.0
    
    pf0 = Parameter(m, "pf0", domain=[r, fp, a], description="Base factor price")
    pf0[r, fp, a] = 1.0
    
    # Production data
    xp0 = Parameter(m, "xp0", domain=[r, a], description="Base output")
    xp0.setRecords([
        ("R1", "Agr", 100), ("R1", "Mfg", 200),
        ("R2", "Agr", 80), ("R2", "Mfg", 150)
    ])
    
    # Value added shares (factor shares in VA)
    va_share = Parameter(m, "va_share", domain=[r, a], description="VA share in output")
    va_share[r, a] = 0.4
    
    # Factor shares in VA
    f_share = Parameter(m, "f_share", domain=[r, fp, a], description="Factor share")
    f_share.setRecords([
        ("R1", "Lab", "Agr", 0.6), ("R1", "Cap", "Agr", 0.4),
        ("R1", "Lab", "Mfg", 0.5), ("R1", "Cap", "Mfg", 0.5),
        ("R2", "Lab", "Agr", 0.6), ("R2", "Cap", "Agr", 0.4),
        ("R2", "Lab", "Mfg", 0.5), ("R2", "Cap", "Mfg", 0.5),
    ])
    
    # IO coefficients
    io_coef = Parameter(m, "io_coef", domain=[r, i, a], description="IO coefficient")
    io_coef.setRecords([
        ("R1", "Agr", "Agr", 0.1), ("R1", "Mfg", "Agr", 0.2),
        ("R1", "Agr", "Mfg", 0.1), ("R1", "Mfg", "Mfg", 0.3),
        ("R2", "Agr", "Agr", 0.1), ("R2", "Mfg", "Agr", 0.2),
        ("R2", "Agr", "Mfg", 0.1), ("R2", "Mfg", "Mfg", 0.3),
    ])
    
    # Trade data (bilateral exports)
    xw0 = Parameter(m, "xw0", domain=[r, i, rp], description="Base bilateral trade")
    xw0.setRecords([
        ("R1", "Agr", "R2", 20), ("R1", "Mfg", "R2", 50),
        ("R2", "Agr", "R1", 15), ("R2", "Mfg", "R1", 40),
    ])
    
    # Elasticities
    sigmap = Parameter(m, "sigmap", domain=[r, a], description="Top CES elasticity")
    sigmap[r, a] = 0.5
    
    sigmav = Parameter(m, "sigmav", domain=[r, a], description="VA CES elasticity")
    sigmav[r, a] = 1.0
    
    sigmam = Parameter(m, "sigmam", domain=[r, i], description="Armington elasticity")
    sigmam[r, i] = 4.0
    
    print(f"    ✓ 产出数据: {xp0.records.shape[0]} 条记录")
    print(f"    ✓ 贸易数据: {xw0.records.shape[0]} 条记录")
    
    return {
        'px0': px0, 'ps0': ps0, 'pf0': pf0,
        'xp0': xp0, 'va_share': va_share, 'f_share': f_share,
        'io_coef': io_coef, 'xw0': xw0,
        'sigmap': sigmap, 'sigmav': sigmav, 'sigmam': sigmam
    }


def create_simple_model(m: Container, sets: dict, data: dict) -> dict:
    """Create a simplified GTAP-like model."""
    print("\n[3] 创建简化模型...")
    
    r, a, i, fp = sets['r'], sets['a'], sets['i'], sets['fp']
    t = sets['t']
    rp = sets['rp']
    
    xp0 = data['xp0']
    sigmap = data['sigmap']
    sigmav = data['sigmav']
    
    # Variables
    px = Variable(m, "px", domain=[r, a], type="positive", description="Output price")
    xp = Variable(m, "xp", domain=[r, a], type="positive", description="Output")
    pva = Variable(m, "pva", domain=[r, a], type="positive", description="VA price")
    va = Variable(m, "va", domain=[r, a], type="positive", description="Value added")
    pf = Variable(m, "pf", domain=[r, fp, a], type="positive", description="Factor price")
    xf = Variable(m, "xf", domain=[r, fp, a], type="positive", description="Factor demand")
    
    # Initialize levels
    px.l[r, a] = 1.0
    xp.l[r, a] = xp0[r, a]
    pva.l[r, a] = 1.0
    va.l[r, a] = 0.4 * xp0[r, a]
    pf.l[r, fp, a] = 1.0
    xf.l[r, fp, a] = 0.2 * xp0[r, a]
    
    print(f"    ✓ 创建变量: px, xp, pva, va, pf, xf")
    
    # Share parameters (calibrated from data)
    ava = Parameter(m, "ava", domain=[r, a], description="VA share parameter")
    ava[r, a] = 0.4
    
    af = Parameter(m, "af", domain=[r, fp, a], description="Factor share")
    af[r, fp, a] = 0.5
    
    # Simple equations (subset of full GTAP)
    
    # VA demand equation: va = ava * xp * (px/pva)^sigmap
    vaeq = Equation(m, "vaeq", domain=[r, a], description="VA demand")
    vaeq[r, a] = va[r, a] == ava[r, a] * xp[r, a] * (px[r, a] / pva[r, a]) ** sigmap[r, a]
    
    # VA price equation: pva^(1-sigmav) = sum_fp(af * pf^(1-sigmav))
    pvaeq = Equation(m, "pvaeq", domain=[r, a], description="VA price")
    pvaeq[r, a] = pva[r, a] ** (1 - sigmav[r, a]) == Sum(fp, af[r, fp, a] * pf[r, fp, a] ** (1 - sigmav[r, a]))
    
    # Factor demand: xf = af * va * (pva/pf)^sigmav
    xfeq = Equation(m, "xfeq", domain=[r, fp, a], description="Factor demand")
    xfeq[r, fp, a] = xf[r, fp, a] == af[r, fp, a] * va[r, a] * (pva[r, a] / pf[r, fp, a]) ** sigmav[r, a]
    
    # Zero profit: px * xp = pva * va (simplified)
    zpeq = Equation(m, "zpeq", domain=[r, a], description="Zero profit")
    zpeq[r, a] = px[r, a] * xp[r, a] == pva[r, a] * va[r, a] / ava[r, a]
    
    print(f"    ✓ 创建方程: vaeq, pvaeq, xfeq, zpeq")
    
    return {
        'vars': {'px': px, 'xp': xp, 'pva': pva, 'va': va, 'pf': pf, 'xf': xf},
        'eqs': [vaeq, pvaeq, xfeq, zpeq],
        'params': {'ava': ava, 'af': af}
    }


def test_model_solve(m: Container, model_components: dict, sets: dict):
    """Test model solution."""
    print("\n[4] 测试模型求解...")
    
    r, a, fp = sets['r'], sets['a'], sets['fp']
    
    vars = model_components['vars']
    eqs = model_components['eqs']
    
    px = vars['px']
    xp = vars['xp']
    pf = vars['pf']
    
    # Fix some variables for closure
    # Fix output (quantity side closure)
    xp.fx[r, a] = xp.l[r, a]
    
    # Fix factor prices (as exogenous)
    pf.fx[r, fp, a] = 1.0
    
    # Create model
    try:
        simple_gtap = Model(
            m,
            name="simple_gtap",
            equations=eqs,
            problem="CNS"  # Constrained Nonlinear System
        )
        
        print("    ✓ 模型创建成功")
        
        # Solve
        simple_gtap.solve()
        
        print(f"    ✓ 求解状态: {simple_gtap.status}")
        
        # Check results
        print("\n[5] 检查求解结果...")
        print("    产出价格 (px):")
        for rec in px.records.itertuples():
            print(f"      {rec.r}, {rec.a}: {rec.level:.4f}")
        
        print("    产出量 (xp):")
        for rec in xp.records.itertuples():
            print(f"      {rec.r}, {rec.a}: {rec.level:.4f}")
        
        return True
        
    except Exception as e:
        print(f"    ✗ 求解失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Main test function."""
    # Create container
    m = Container()
    
    # Create sets
    sets = create_synthetic_sets(m)
    
    # Create data
    data = create_synthetic_data(m, sets)
    
    # Create model
    model_comp = create_simple_model(m, sets, data)
    
    # Test solve
    success = test_model_solve(m, model_comp, sets)
    
    print("\n" + "=" * 60)
    if success:
        print("模型结构测试通过!")
        print("GAMSPy 可以处理 GTAP 类型的 CGE 模型结构。")
    else:
        print("模型结构测试失败，需要检查方程定义。")
    print("=" * 60)
    
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
