# V3.9.9.1 修复清单

## 问题摘要

**错误**: MCP 求解器方程-变量不匹配
- 方程数量: 72,768
- 自由变量数量: 76,371
- **差距: 3,603 个多余变量**

**根本原因**: `iter_loop.py` 中的变量固定逻辑**完全未实现**

---

## 修复清单

### 优先级 1: 滞后变量固定 [最重要]

**文件**: `gtap/iter_loop.py`
**函数**: `fix_lagged_variables()` (行 356-411)
**当前状态**: 只有 `pass` 占位符

#### 需要修复的代码

```python
def fix_lagged_variables(vars: Dict[str, Variable],
                         sets: Dict[str, Set],
                         tsim: str) -> None:
    """
    Fix lagged variables at their level values.
    
    GAMS iterloop.gms lines 148-179:
        axp.fx(r,a,tsim-1) = axp.l(r,a,tsim-1) ;
        lambdand.fx(r,a,tsim-1) = lambdand.l(r,a,tsim-1) ;
        ...
    """
    lagged_vars = [
        'axp', 'lambdand', 'lambdava', 'lambdaio', 'lambdaf',
        'pf', 'xf', 'pa', 'xa', 'pe', 'xw', 'ps', 'xs',
        'psave', 'pi', 'uh', 'ug', 'us', 'u', 'pop',
        'pabs', 'pmuv', 'pfact', 'pwfact',
        'gdpmp', 'rgdpmp', 'pgdpmp',
        'kstock', 'kapEnd', 'arent', 'rorc', 'rore'
    ]
    
    # 获取时间集
    t = sets.get('t')
    if t is None or t.records is None:
        return
    
    t_list = t.records.iloc[:, 0].tolist()
    if tsim not in t_list:
        return
    
    tsim_idx = t_list.index(tsim)
    if tsim_idx == 0:
        return  # 基期没有滞后期
    
    tsim_prev = t_list[tsim_idx - 1]
    
    for var_name in lagged_vars:
        var = vars.get(var_name)
        if var is not None:
            try:
                # 固定滞后期的变量值
                # GAMSPy: var.fx[domain, tsim_prev] = var.l[domain, tsim_prev]
                if var.records is not None and len(var.records) > 0:
                    # 获取变量的域（除了时间）
                    cols = [c for c in var.records.columns if c not in ['level', 'marginal', 'lower', 'upper', 'scale']]
                    time_col = cols[-1] if cols else None
                    
                    if time_col:
                        # 筛选 tsim_prev 时间点的记录
                        mask = var.records[time_col] == tsim_prev
                        if mask.any():
                            # 固定这些变量
                            var.lo[var.records[mask].index] = var.records.loc[mask, 'level']
                            var.up[var.records[mask].index] = var.records.loc[mask, 'level']
            except Exception as e:
                print(f"Warning: Could not fix lagged variable {var_name}: {e}")
```

**受影响变量** (约 2000+):
- `axp(r,a,t)` - 全要素生产率
- `lambdand(r,a,t)` - 中间投入技术
- `lambdava(r,a,t)` - 增加值技术
- `lambdaio(r,i,a,t)` - 投入产出技术
- `lambdaf(r,fp,a,t)` - 要素技术
- `pf`, `xf`, `pa`, `xa`, `pe`, `xw`, `ps`, `xs` 等价格和数量变量
- `kstock`, `kapEnd`, `arent`, `rorc`, `rore` 等资本变量

---

### 优先级 2: 策略变量固定

**文件**: `gtap/iter_loop.py`
**函数**: `fix_policy_variables()` (行 126-159)
**当前状态**: 只有 `pass` 占位符

#### 需要修复的代码

```python
def fix_policy_variables(vars: Dict[str, Variable],
                         sets: Dict[str, Set],
                         tsim: str) -> None:
    """
    Fix policy and tax variables at their current level values.
    
    GAMS iterloop.gms lines 23-41:
        fctts.fx(r,fp,a,tsim) = fctts.l(r,fp,a,tsim) ;
        fcttx.fx(r,fp,a,tsim) = fcttx.l(r,fp,a,tsim) ;
        prdtx.fx(r,a,i,tsim) = prdtx.l(r,a,i,tsim) ;
        exptx.fx(r,i,rp,tsim) = exptx.l(r,i,rp,tsim) ;
        imptx.fx(r,i,rp,tsim) = imptx.l(r,i,rp,tsim) ;
        pnum.fx(t) = pnum.l(t) ;
    """
    policy_vars = ['fctts', 'fcttx', 'prdtx', 'exptx', 'imptx', 
                   'etax', 'mtax', 'dtxshft', 'mtxshft', 'rtxshft',
                   'kappaf', 'tmarg', 'pnum']
    
    for var_name in policy_vars:
        var = vars.get(var_name)
        if var is not None:
            try:
                # 固定变量在当前 level 值
                # var.fx[...] = var.l[...]
                if var.records is not None and len(var.records) > 0:
                    var.lo[...] = var.l[...]
                    var.up[...] = var.l[...]
            except Exception as e:
                print(f"Warning: Could not fix policy variable {var_name}: {e}")
```

**受影响变量** (约 1000+):
- `fctts(r,fp,a,t)` - 要素税率补贴
- `fcttx(r,fp,a,t)` - 要素税率
- `prdtx(r,a,i,t)` - 生产税
- `exptx(r,i,rp,t)` - 出口税
- `imptx(r,i,rp,t)` - 进口税
- `kappaf(r,fp,a,t)` - 资本所得税率
- `pnum(t)` - 计价物

---

### 优先级 3: 零变量/单位变量固定

**文件**: `gtap/iter_loop.py`
**函数**: `fix_zero_variables()` (行 245-353)
**当前状态**: 只有 `pass` 占位符

#### 需要修复的代码

```python
def fix_zero_variables(vars: Dict[str, Variable],
                       sets: Dict[str, Set],
                       params: Dict[str, Parameter],
                       tsim: str) -> None:
    """
    Fix variables at zero/one where no activity.
    
    GAMS iterloop.gms lines 92-144:
        lambdand.fx(r,a,tsim)$(not ndFlag(r,a)) = 1 ;
        nd.fx(r,a,tsim)$(not ndFlag(r,a)) = 0 ;
        axp.fx(r,a,tsim)$(not xpFlag(r,a)) = 1 ;
        xp.fx(r,a,tsim)$(not xpFlag(r,a)) = 0 ;
        ...
    """
    # 获取标志参数
    ndFlag = params.get('ndFlag')
    vaFlag = params.get('vaFlag')
    xpFlag = params.get('xpFlag')
    xaFlag = params.get('xaFlag')
    xfFlag = params.get('xfFlag')
    xFlag = params.get('xFlag')
    xsFlag = params.get('xsFlag')
    xmtFlag = params.get('xmtFlag')
    xwFlag = params.get('xwFlag')
    tmgFlag = params.get('tmgFlag')
    xdFlag = params.get('xdFlag')
    xetFlag = params.get('xetFlag')
    xftFlag = params.get('xftFlag')
    mFlag = params.get('mFlag')
    alphad = params.get('alphad')
    alpham = params.get('alpham')
    
    # 技术变量固定为 1 (无活动时)
    tech_fix_one = [
        ('lambdand', ndFlag), ('lambdava', vaFlag), ('axp', xpFlag),
        ('lambdaio', xaFlag), ('lambdaf', xfFlag)
    ]
    
    for var_name, flag in tech_fix_one:
        var = vars.get(var_name)
        if var is not None and flag is not None:
            try:
                # var.fx[...].where[flag == 0] = 1
                var.lo[...].where[flag == 0] = 1
                var.up[...].where[flag == 0] = 1
            except Exception as e:
                print(f"Warning: Could not fix {var_name}: {e}")
    
    # 数量变量固定为 0 (无活动时)
    qty_fix_zero = [
        ('nd', ndFlag), ('va', vaFlag), ('xp', xpFlag),
        ('xa', xaFlag), ('xf', xfFlag), ('x', xFlag),
        ('xs', xsFlag), ('xmt', xmtFlag), ('xet', xetFlag),
        ('xds', xdFlag), ('xw', xwFlag), ('xwmg', tmgFlag),
        ('xtmg', mFlag), ('xft', xftFlag)
    ]
    
    for var_name, flag in qty_fix_zero:
        var = vars.get(var_name)
        if var is not None and flag is not None:
            try:
                # var.fx[...].where[flag == 0] = 0
                var.lo[...].where[flag == 0] = 0
                var.up[...].where[flag == 0] = 0
            except Exception as e:
                print(f"Warning: Could not fix {var_name}: {e}")
    
    # 价格变量固定为 1 (无活动时)
    price_fix_one = [
        ('p', xFlag), ('ps', xsFlag), ('pmt', xmtFlag),
        ('pet', xetFlag), ('pd', xdFlag), ('pe', xwFlag),
        ('pwmg', tmgFlag), ('pm', xwFlag), ('ptmg', mFlag)
    ]
    
    for var_name, flag in price_fix_one:
        var = vars.get(var_name)
        if var is not None and flag is not None:
            try:
                # var.fx[...].where[flag == 0] = 1
                var.lo[...].where[flag == 0] = 1
                var.up[...].where[flag == 0] = 1
            except Exception as e:
                print(f"Warning: Could not fix {var_name}: {e}")
```

**受影响变量** (约 500+):
- 所有无活动的技术变量固定为 1
- 所有无活动的数量变量固定为 0
- 所有无活动的价格变量固定为 1

---

### 优先级 4: 价格下界设置

**文件**: `gtap/iter_loop.py`
**函数**: `set_price_bounds()` (行 162-242)
**当前状态**: 只有 `pass` 占位符

#### 需要修复的代码

```python
def set_price_bounds(vars: Dict[str, Variable],
                     sets: Dict[str, Set],
                     params: Dict[str, Parameter],
                     tsim: str) -> None:
    """
    Set lower bounds on prices to prevent numerical issues.
    
    GAMS iterloop.gms lines 61-88:
        px.lo(r,a,tsim)$xpFlag(r,a) = 0.001*px.l(r,a,tsim-1) ;
        ...
    """
    bound_factor = 0.001
    
    # 获取时间集和滞后期
    t = sets.get('t')
    if t is None or t.records is None:
        return
    
    t_list = t.records.iloc[:, 0].tolist()
    if tsim not in t_list:
        return
    
    tsim_idx = t_list.index(tsim)
    if tsim_idx == 0:
        return  # 基期没有滞后期
    
    tsim_prev = t_list[tsim_idx - 1]
    
    # 需要设置下界的价格变量
    price_vars = ['px', 'pva', 'pnd', 'p', 'ps', 'pdp', 'pmp',
                  'pmt', 'pet', 'pd', 'pe', 'pwmg', 'pm', 'pa',
                  'pf', 'pfa', 'pft', 'pg', 'pi', 'psave', 'pcons',
                  'pabs', 'pfact', 'pgdpmp', 'ptmg', 'pigbl', 'pwfact', 'pmuv']
    
    for var_name in price_vars:
        var = vars.get(var_name)
        if var is not None:
            try:
                # 获取滞后期的值，设置下界为 0.1%
                # var.lo[..., tsim] = bound_factor * var.l[..., tsim_prev]
                if var.records is not None and len(var.records) > 0:
                    # 实现滞后期值的获取和下界设置
                    pass  # 需要具体实现
            except Exception as e:
                print(f"Warning: Could not set bounds for {var_name}: {e}")
```

---

### 优先级 5: 动态变量更新

**文件**: `gtap/iter_loop.py`
**函数**: `update_dynamic_variables()` (行 72-123)
**当前状态**: 只有 `pass` 占位符

#### 需要修复的代码

```python
def update_dynamic_variables(m: Container, sets: Dict[str, Set],
                             vars: Dict[str, Variable],
                             params: Dict[str, Parameter],
                             config: Dict[str, Any],
                             tsim: str) -> None:
    """
    Update variables for dynamic simulations.
    
    GAMS iterloop.gms lines 7-17:
        rwork(r) = power(1 + ggdppcT(r,tsim), gap(tsim))*pop.l(r,tsim)/pop.l(r,tsim-1);
        gl.l(r,tsim) = lfwork(r)**(1/gap(tsim)) - 1 ;
        xfts.l(r,"UnSkLab",tsim) = lfwork(r) * xfts.l(r,"UnSkLab",tsim-1) ;
    """
    r = sets['r']
    
    pop = vars.get('pop')
    gl = vars.get('gl')
    xfts = vars.get('xfts')
    ggdppcT = params.get('ggdppcT')
    gap = params.get('gap')
    lfpr = params.get('lfpr')
    
    if gap is None:
        return
    
    # 获取 gap 值
    gap_val = 1
    if gap.records is not None:
        gap_df = gap.records[gap.records['t'] == tsim]
        if len(gap_df) > 0:
            gap_val = gap_df['value'].values[0]
    
    # 计算区域增长因子
    # rwork(r) = power(1 + ggdppcT(r,tsim), gap(tsim)) * pop.l(r,tsim)/pop.l(r,tsim-1)
    
    # 更新劳动增长率
    if gl is not None:
        try:
            # gl.l[r, tsim] = (lfwork ** (1/gap_val)) - 1
            pass  # 需要具体实现
        except Exception:
            pass
    
    # 更新劳动供给
    if xfts is not None:
        try:
            # xfts.l[r, "UnSkLab", tsim] = lfwork * xfts.l[r, "UnSkLab", tsim_prev]
            pass  # 需要具体实现
        except Exception:
            pass
```

---

## 实现注意事项

### GAMSPy 变量固定语法

```python
# 方法 1: 使用 fx 属性 (如果支持)
var.fx[domain] = value

# 方法 2: 设置 lo = up = level
var.lo[domain] = value
var.up[domain] = value

# 方法 3: 使用 records DataFrame
var.records.loc[mask, 'lower'] = value
var.records.loc[mask, 'upper'] = value
```

### 时间索引处理

```python
# 获取时间列表
t_list = t.records.iloc[:, 0].tolist()

# 获取滞后期
tsim_idx = t_list.index(tsim)
tsim_prev = t_list[tsim_idx - 1] if tsim_idx > 0 else None

# 按时间筛选记录
mask = var.records['t'] == tsim_prev
lagged_values = var.records.loc[mask, 'level']
```

### Where 条件处理

```python
# GAMSPy where 条件
var.fx[...].where[condition] = value

# 或使用 records DataFrame
mask = flag.records['value'] == 0
var.records.loc[mask, 'lower'] = value
var.records.loc[mask, 'upper'] = value
```

---

## 修复优先级总结

| 优先级 | 修复项 | 函数 | 影响变量数 |
|--------|--------|------|-----------|
| **1** | 滞后变量固定 | `fix_lagged_variables()` | ~2000+ |
| **2** | 策略变量固定 | `fix_policy_variables()` | ~1000+ |
| **3** | 零/单位变量固定 | `fix_zero_variables()` | ~500+ |
| **4** | 价格下界 | `set_price_bounds()` | 数值稳定性 |
| **5** | 动态变量更新 | `update_dynamic_variables()` | 动态模拟 |

---

## 验证方法

修复后运行以下检查：

```python
# 检查方程-变量匹配
model.checkEquationBalance()

# 或在 GAMS 输出中验证
# Expected: "Equations in model: N, Variables in model: N"
```

**目标**: 方程数 = 自由变量数 (消除 3,603 差距)

---

## 相关文件

- `gtap/iter_loop.py` - 主要修复文件
- `gtap/calibration.py` - 校准逻辑（已有部分实现）
- `gtap/solve.py` - 求解逻辑
- `GTAP/iterloop.gms` - GAMS 参考实现

---

*审计日期: 2026-02-03*
*审计版本: V3.9.9.1*
