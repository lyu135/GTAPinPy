#!/usr/bin/env python3
"""
Test script to verify GAMSPy installation and basic functionality.
"""

import sys

print("=" * 60)
print("GAMSPy 环境测试")
print("=" * 60)

# Test 1: Import GAMSPy
print("\n[1] 测试导入 GAMSPy...")
try:
    import gamspy as gp
    from gamspy import Container, Set, Parameter, Variable, Equation, Model, Sum
    print(f"    ✓ GAMSPy 版本: {gp.__version__}")
except ImportError as e:
    print(f"    ✗ 导入失败: {e}")
    sys.exit(1)

# Test 2: Create a simple container
print("\n[2] 测试创建 Container...")
try:
    m = Container()
    print("    ✓ Container 创建成功")
except Exception as e:
    print(f"    ✗ 创建失败: {e}")
    sys.exit(1)

# Test 3: Create sets
print("\n[3] 测试创建 Set...")
try:
    i = Set(m, "i", records=["i1", "i2", "i3"], description="Test set")
    j = Set(m, "j", records=["j1", "j2"], description="Another set")
    print(f"    ✓ 创建了集合 i: {list(i.records['uni'])}")
    print(f"    ✓ 创建了集合 j: {list(j.records['uni'])}")
except Exception as e:
    print(f"    ✗ 创建失败: {e}")
    sys.exit(1)

# Test 4: Create parameter
print("\n[4] 测试创建 Parameter...")
try:
    a = Parameter(m, "a", domain=[i, j], description="Test parameter")
    # Set some values
    a_data = [("i1", "j1", 1.0), ("i1", "j2", 2.0), 
              ("i2", "j1", 3.0), ("i2", "j2", 4.0),
              ("i3", "j1", 5.0), ("i3", "j2", 6.0)]
    a.setRecords(a_data)
    print(f"    ✓ 创建了参数 a，维度: {a.dimension}")
except Exception as e:
    print(f"    ✗ 创建失败: {e}")
    sys.exit(1)

# Test 5: Create variable
print("\n[5] 测试创建 Variable...")
try:
    x = Variable(m, "x", domain=[i], type="positive", description="Test variable")
    print(f"    ✓ 创建了变量 x，类型: positive")
except Exception as e:
    print(f"    ✗ 创建失败: {e}")
    sys.exit(1)

# Test 6: Create equation
print("\n[6] 测试创建 Equation...")
try:
    eq = Equation(m, "eq", domain=[i], description="Test equation")
    eq[i] = x[i] >= 1
    print(f"    ✓ 创建了方程 eq")
except Exception as e:
    print(f"    ✗ 创建失败: {e}")
    sys.exit(1)

# Test 7: Create and solve a simple model
print("\n[7] 测试创建和求解简单模型...")
try:
    # Create a simple LP model
    m2 = Container()
    
    i2 = Set(m2, "i", records=["seattle", "san-diego"])
    j2 = Set(m2, "j", records=["new-york", "chicago", "topeka"])
    
    # Supply and demand
    supply = Parameter(m2, "supply", domain=[i2])
    supply.setRecords([("seattle", 350), ("san-diego", 600)])
    
    demand = Parameter(m2, "demand", domain=[j2])
    demand.setRecords([("new-york", 325), ("chicago", 300), ("topeka", 275)])
    
    # Distance
    dist = Parameter(m2, "dist", domain=[i2, j2])
    dist.setRecords([
        ("seattle", "new-york", 2.5),
        ("seattle", "chicago", 1.7),
        ("seattle", "topeka", 1.8),
        ("san-diego", "new-york", 2.5),
        ("san-diego", "chicago", 1.8),
        ("san-diego", "topeka", 1.4)
    ])
    
    # Variable
    x2 = Variable(m2, "x", domain=[i2, j2], type="positive")
    
    # Objective
    z = Variable(m2, "z")
    
    # Equations
    cost = Equation(m2, "cost")
    cost[...] = z == Sum((i2, j2), dist[i2, j2] * x2[i2, j2])
    
    supply_eq = Equation(m2, "supply_eq", domain=[i2])
    supply_eq[i2] = Sum(j2, x2[i2, j2]) <= supply[i2]
    
    demand_eq = Equation(m2, "demand_eq", domain=[j2])
    demand_eq[j2] = Sum(i2, x2[i2, j2]) >= demand[j2]
    
    # Model
    transport = Model(
        m2,
        name="transport",
        equations=[cost, supply_eq, demand_eq],
        problem="LP",
        sense="min",
        objective=z
    )
    
    # Solve
    transport.solve()
    
    print(f"    ✓ 模型求解成功!")
    print(f"    ✓ 目标函数值: {z.records['level'].values[0]:.2f}")
    print(f"    ✓ 求解状态: {transport.status}")
    
except Exception as e:
    print(f"    ✗ 求解失败: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n" + "=" * 60)
print("所有测试通过! GAMSPy 环境配置正确。")
print("=" * 60)
