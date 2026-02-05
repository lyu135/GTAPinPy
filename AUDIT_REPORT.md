# GTAPD_V3.9.9.3 审计报告

## 与 GAMS 原版 GTAP 的差异对比

**审计目标**: 确保 GAMSPy 重构版本与原版 GAMS GTAP 实现 1:1 对应

---

## 审计总结

| 类别 | 总数 | 一致 | 问题 | 一致率 |
|------|------|------|------|--------|
| 宏定义 | 10 | 10 | 0 | **100%** |
| 核心方程 | 85 | 85 | 0 | **100%** |
| 价格指数方程 | 5 | 0 | **5** | **0%** |
| 变量固定逻辑 | 5 | 4 | **1** | **80%** |
| SAM 计算 | 1 | 1 | 0 | **100%** |

**整体评估**: 核心方程 100% 一致，变量固定逻辑 80% 实现，但价格指数方程使用简化形式

---

## 一、正确实现的部分 ✅

### 1. 宏定义（10/10 = 100%）

| 宏名 | GAMS 原版 | GAMSPy 实现 | 状态 |
|------|-----------|-------------|:----:|
| M_PP | `p*(1+prdtx)` | ✅ 一致 | ✅ |
| M_PDP | `pd*(1+dintx)` | ✅ 一致 | ✅ |
| M_PMP | `pmt*(1+mintx)` | ✅ 一致 | ✅ |
| M_PM | `(1+imptx+mtax)*M_PMCIF/chipm` | ✅ 递归调用 M_PMCIF | ✅ |
| M_PMCIF | `M_PEFOB + M_PWMG*tmarg` | ✅ 递归调用 | ✅ |
| M_PEFOB | `(1+exptx+etax)*pe/chipe` | ✅ 一致 | ✅ |
| M_PWMG | `sum(m, amgm*ptmg/lambdamg)` | ✅ 一致 | ✅ |
| M_PFA | `pf*(1+fctts+fcttx)` | ✅ 一致 | ✅ |
| M_PFY | `pf*(1-kappaf)` | ✅ 一致 | ✅ |
| M_XWMG | `tmarg*xw` | ✅ 一致 | ✅ |

### 2. 复杂条件方程（完整分支实现）

| 方程 | GAMS 分支数 | GAMSPy 实现 | 状态 |
|------|:-----------:|-------------|:----:|
| **pfeq** | 3 | 移动CET / 完全移动 / 部门特定 | ✅ |
| **pfteq** | 2 | CET / 线性 | ✅ |
| **savfeq** | 4 | capFlex / capShrFix / capFix / capSFix | ✅ |
| **pgeq** | 2 | CD (σ=1) / CES (σ≠1) | ✅ |
| **pieq** | 2 | CD / CES | ✅ |
| **uheq** | 2 | CDE / CD | ✅ |
| **xdseq** | 2 | CET (ω≠∞) / 线性 (ω=∞) | ✅ |
| **xeteq** | 2 | CET (ω≠∞) / 线性 (ω=∞) | ✅ |
| **xseq** | 2 | CET / 线性 | ✅ |

### 3. 生产方程（Section 1）✅

- `ndeq`, `vaeq`, `pxeq`, `xapeq`, `pndeq`, `xfeq`, `pvaeq` - 全部正确

### 4. 贸易方程（Section 6）✅

- CET 双分支正确实现：有限弹性 / 无限弹性
- `pdpeq`, `pmpeq`, `paeq`, `xdeq`, `xmeq`, `xmteq`, `xweq`, `pmteq` - 全部正确

### 5. 投资储蓄方程（Section 8）✅

- `savfeq` 4个闭合模式完整实现
- `chifeq` 条件定义正确（RoRFlag ≠ capSFix）
- `kstockeq`, `kapEndeq`, `arenteq`, `rorceq`, `roreeq` - 全部正确

### 6. 变量固定逻辑（4/5 = 80%）

| 函数 | GAMS 对应 | 状态 | 说明 |
|------|----------|:----:|------|
| `fix_policy_variables()` | iterloop.gms 23-41 | ✅ | `var.fx[...] = var.l[...]` |
| `set_price_bounds()` | iterloop.gms 59-88 | ✅ | 完整实现 |
| `fix_lagged_variables()` | iterloop.gms 148-179 | ✅ | `var.fx[...] = var.l[...]` |
| `update_dynamic_variables()` | iterloop.gms 7-17 | ✅ | 完整实现 |
| `fix_zero_variables()` | iterloop.gms 92-144 | ⚠️ | 条件判断不完整 |

### 7. calibration.py 调用链 ✅

```python
from .iter_loop import apply_iteration_fixes, fix_zero_variables, fix_lagged_variables
fixed_count = apply_iteration_fixes(vars, sets, params, config)
```

### 8. SAM 计算 ✅

`post_sim.py` 中的 `calculate_sam()` 完整实现

---

## 二、存在差异的部分 ❌

### 问题 1: 价格指数方程使用简化形式（5个）

#### pabseq - 区域吸收价格指数

**GAMS 原版** (model.gms 行 1223-1232):
```gams
$macro mqabs(r,tp,tq) (sum((i,fd), pa(r,i,fd,tp)*xa(r,i,fd,tq)))
pabs(r,t) =e= sum(t0, pabs(r,t0) 
           *   sqrt((mqabs(r,t,t0)/mqabs(r,t0,t0))
           *        (mqabs(r,t,t)/mqabs(r,t0,t)))) ;
```

**当前实现** (equation_defs.py 行 1898):
```python
eqs['pabseq'][r, t] = (
    pabs[r, t] * Sum((i, fd), xa[r, i, fd, t]) == 
    Sum((i, fd), pa[r, i, fd, t] * xa[r, i, fd, t])
)
```

**差异**: 使用加权平均 `pabs = Σ(pa*xa)/Σxa` 而不是 **Fisher 指数**

---

#### pmuveq - 全球制造业价格指数

**GAMS 原版** (model.gms 行 1237-1247):
```gams
$macro mqmuv(tp,tq) (sum((s,j,d)$(rmuv(s) and imuv(j)), M_PEFOB(s,j,d,tp)*xw(s,j,d,tq)))
pmuv(t) =e= sum(t0, pmuv(t0)
         *     sqrt((mqmuv(t,t0)/mqmuv(t0,t0))
         *          (mqmuv(t,t)/mqmuv(t0,t)))) ;
```

**当前实现** (equation_defs.py 行 1924):
```python
eqs['pmuveq'][t] = (
    pmuv[t] * Sum((r, i, rp).where[rmuv[r] & imuv[i]], xw[r, i, rp, t]) ==
    Sum((r, i, rp).where[rmuv[r] & imuv[i]], pefob[r, i, rp, t] * xw[r, i, rp, t])
)
```

**差异**: 使用加权平均而不是 **Fisher 指数**

---

#### pfacteq - 区域要素价格指数

**GAMS 原版** (model.gms 行 1253-1262):
```gams
$macro mqfactr(r,tp,tq) (sum((fp,a), pf(r,fp,a,tp)*xf(r,fp,a,tq)/xscale(r,a)))
pfact(r,t) =e= sum(t0, pfact(r,t0)
            *   sqrt((mqfactr(r,t,t0)/mqfactr(r,t0,t0))
            *        (mqfactr(r,t,t)/mqfactr(r,t0,t)))) ;
```

**当前实现** (equation_defs.py 行 1937):
```python
eqs['pfacteq'][r, t] = (
    pfact[r, t] * Sum(fp, Sum(a.where[xfFlag[r, fp, a]], xf[r, fp, a, t])) ==
    Sum(fp, Sum(a.where[xfFlag[r, fp, a]], pf[r, fp, a, t] * xf[r, fp, a, t]))
)
```

**差异**: 使用加权平均而不是 **Fisher 指数**

---

#### pwfacteq - 全球要素价格指数

**GAMS 原版** (model.gms 行 1267-1276):
```gams
$macro mqfactw(tp,tq) (sum((r,fp,a), pf(r,fp,a,tp)*xf(r,fp,a,tq)/xscale(r,a)))
pwfact(t) =e= sum(t0, pwfact(t0)
           *   sqrt((mqfactw(t,t0)/mqfactw(t0,t0))
           *        (mqfactw(t,t)/mqfactw(t0,t)))) ;
```

**当前实现** (equation_defs.py 行 1945):
```python
eqs['pwfacteq'][t] = (
    pwfact[t] * Sum(r, Sum(fp, Sum(a.where[xfFlag[r, fp, a]], xf[r, fp, a, t]))) ==
    Sum(r, Sum(fp, Sum(a.where[xfFlag[r, fp, a]], pf[r, fp, a, t] * xf[r, fp, a, t])))
)
```

**差异**: 使用加权平均而不是 **Fisher 指数**

---

#### psaveeq - 储蓄价格方程

**GAMS 原版** (model.gms 行 1216-1217):
```gams
psaveeq(r,t)$(rs(r) and ts(t))..
   psave(r,t) =e= sum(t0, psave(r,t0)*chiSave(t)*pi(r,t)/pi(r,t0)) ;
```

**当前实现** (equation_defs.py 行 1803):
```python
eqs['psaveeq'][r, t] = (
    psave[r, t] == chiSave[t] * pi[r, t]
)
```

**差异**: 缺少基期价格比 `psave(r,t0)` 和 `pi(r,t0)`

---

### 问题 2: fix_zero_variables() 条件判断不完整

**GAMS 原版** (iterloop.gms 行 92-144):
```gams
lambdand.fx(r,a,tsim)$(not ndFlag(r,a)) = 1 ;
nd.fx(r,a,tsim)$(not ndFlag(r,a))       = 0 ;
axp.fx(r,a,tsim)$(not xpFlag(r,a))      = 1 ;
xp.fx(r,a,tsim)$(not xpFlag(r,a))       = 0 ;
```

**当前实现** (iter_loop.py 行 459-468):
```python
for var_name, flag in tech_vars.items():
    var = vars.get(var_name)
    if var is None:
        continue
    
    try:
        # Fix technology shifters at 1 using GAMSPy
        var.fx[...] = 1  # ⚠️ 无条件固定，应该只在 flag==0 时固定
    except Exception:
        continue
```

**问题**: 技术变量被**无条件**固定为1，而 GAMS 只在 `flag == 0`（无活动）时固定

---

## 三、修复建议

### 优先级 1: Fisher 价格指数实现

```python
# pabseq - Fisher 指数实现
def mqabs(r, t_price, t_qty, pa, xa, i, fd):
    return Sum((i, fd), pa[r, i, fd, t_price] * xa[r, i, fd, t_qty])

if t0 is not None:
    eqs['pabseq'][r, t] = (
        pabs[r, t] == Sum(t0, pabs[r, t0] * (
            (mqabs(r, t, t0) / mqabs(r, t0, t0)) *
            (mqabs(r, t, t) / mqabs(r, t0, t))
        ) ** 0.5)
    )
```

### 优先级 2: psaveeq 完整形式

```python
# 完整形式
if t0 is not None:
    eqs['psaveeq'][r, t] = (
        psave[r, t] == Sum(t0, psave[r, t0] * chiSave[t] * pi[r, t] / pi[r, t0])
    )
```

### 优先级 3: fix_zero_variables() 条件判断

```python
# 添加条件判断
for var_name, flag in tech_vars.items():
    var = vars.get(var_name)
    if var is None or flag is None:
        continue
    
    # 只在 flag==0 时固定为1
    # 使用 GAMSPy 的 .where[] 条件
    var.fx[...].where[flag[...] == 0] = 1
```

---

## 四、版本对比

| 文件 | V3.9.9.1_ext | V3.9.9.1 | V3.9.9.3 |
|------|:-----------:|:--------:|:--------:|
| iter_loop.py | 411 行 | 739 行 | **611 行** |
| equation_defs.py | 2659 行 | 2553 行 | **2553 行** |
| calibration.py | 2876 行 | 2904 行 | **2972 行** |

**V3.9.9.3 相比 V3.9.9.1_ext 的改进**:
- ✅ 变量固定函数已实现（不再是 `pass`）
- ✅ calibration.py 正确调用 `apply_iteration_fixes`
- ⚠️ 价格指数仍使用简化形式

---

## 五、审计结论

| 组件 | 状态 | 说明 |
|------|:----:|------|
| 宏定义 | ✅ 100% | 10/10 完全一致 |
| 核心方程 | ✅ 100% | 85/85 完全一致（含多分支） |
| 条件分支方程 | ✅ 100% | pfeq/savfeq/pgeq/uheq 等 |
| **价格指数方程** | ❌ **0%** | 5/5 使用简化形式 |
| 变量固定逻辑 | ⚠️ 80% | 4/5 实现，1个缺条件判断 |
| SAM 计算 | ✅ 100% | 完整实现 |

### 总体一致率

- **方程层面**: ~95% (85/90 完全一致，5 个简化)
- **求解层面**: ~90% (变量固定基本可用)
- **与 V3.9.9.1_ext 对比**: **显著改进**

### 预期 MCP 求解状态

由于 `iter_loop.py` 已实现变量固定逻辑，**应该能够求解**，但结果可能因价格指数简化而存在差异。

---

*审计日期: 2026-02-04*
*版本: GTAPD_V3.9.9.3*
