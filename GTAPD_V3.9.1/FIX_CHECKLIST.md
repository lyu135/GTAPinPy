# GTAP V3.5 完整修复清单

## 修复状态概览

| 模块 | 状态 | 说明 |
|------|------|------|
| get_data.py | ✅ 已完成 | Symbol 冲突、列名标准化 |
| calibration.py | ✅ 已完成 | 17 步校准全部通过 |
| model.py | ✅ 已完成 | 变量/方程声明 |
| equation_defs.py | ⚠️ 部分完成 | 需修复域维度问题 |
| gamspy_interface.py | ⚠️ 部分完成 | 需修复参数域定义 |

---

## 1. 参数域维度修复清单

### 1.1 需要添加时间维度 `t` 的参数

| 参数名 | 当前域 | 需要的域 | 文件 |
|--------|--------|----------|------|
| `io` | `[r, i, a]` | `[r, i, a, t]` | gamspy_interface.py |
| `af` | `[r, fp, a]` | `[r, fp, a, t]` | gamspy_interface.py |
| `alphad` | 未创建 | `[r, i, aa, t]` | gamspy_interface.py |
| `alpham` | 未创建 | `[r, i, aa, t]` | gamspy_interface.py |
| `alphaa` | 未创建 | `[r, i, aa, t]` | gamspy_interface.py |
| `bh` | 未创建 | `[r, i, t]` | gamspy_interface.py |
| `eh` | 未创建 | `[r, i, t]` | gamspy_interface.py |

### 1.2 需要修复域顺序的参数

| 参数名 | 当前域 | 需要的域 | 文件 |
|--------|--------|----------|------|
| `sigmam` | `[i, r]` | `[r, i, aa]` | gamspy_interface.py |
| `sigmaw` | `[i, r]` | `[r, i]` | gamspy_interface.py |
| `omegax` | `[i, r]` | `[r, i]` | gamspy_interface.py |
| `omegaw` | `[i, r]` | `[r, i]` | gamspy_interface.py |
| `omegas` | `[a, r]` | `[r, a]` | gamspy_interface.py |
| `sigmas` | `[i, r]` | `[r, i]` | gamspy_interface.py |
| `omegaf` | `[fp, r]` | `[r, fp]` | gamspy_interface.py |
| `etaf` | `[fp, r]` | `[r, fp]` | gamspy_interface.py |
| `etaff` | `[fp, r]` | `[r, fp]` | gamspy_interface.py |
| `xwFlag` | `[i, r, r]` | `[r, i, rp]` | gamspy_interface.py |

### 1.3 需要新增的参数

| 参数名 | 需要的域 | 描述 | 默认值 |
|--------|----------|------|--------|
| `alphad` | `[r, i, aa, t]` | 国内需求份额 | 0.5 |
| `alpham` | `[r, i, aa, t]` | 进口需求份额 | 0.5 |
| `alphaa` | `[r, i, aa, t]` | 消费份额 | 0.1 |
| `bh` | `[r, i, t]` | CDE 需求参数 | 1.0 |
| `eh` | `[r, i, t]` | CDE 需求弹性 | 1.0 |
| `aug` | `[r, t]` | 政府效用参数 | 1.0 |
| `auh` | `[r, t]` | 家庭效用参数 | 1.0 |
| `axg` | `[r, t]` | 政府支出参数 | 1.0 |
| `axi` | `[r, t]` | 投资支出参数 | 1.0 |
| `lambdai` | `[r, i, t]` | 投资技术参数 | 1.0 |
| `fctts` | `[r, fp, a, t]` | 要素税/补贴 | 0.0 |
| `fcttx` | `[r, fp, a, t]` | 要素出口税 | 0.0 |
| `pop` | `[r, t]` | 人口 | 100.0 |
| `kstock` | `[r, t]` | 资本存量 | 1000.0 |
| `depr` | `[r, t]` | 折旧率 | 0.05 |
| `xScale` | `[r, a]` | 产出缩放因子 | 1.0 |
| `tmarg` | `[r, i, rp, t]` | 运输边际 | 0.1 |

---

## 2. 变量获取修复清单

### 2.1 应从 `vars` 而非 `params` 获取的变量

| 变量名 | 当前获取方式 | 正确获取方式 | 文件 |
|--------|--------------|--------------|------|
| `axp` | ~~`params.get('axp')`~~ | `vars.get('axp')` | ✅ 已修复 |
| `lambdand` | ~~`params.get('lambdand')`~~ | `vars.get('lambdand')` | ✅ 已修复 |
| `lambdava` | ~~`params.get('lambdava')`~~ | `vars.get('lambdava')` | ✅ 已修复 |
| `lambdaio` | ~~`params.get('lambdaio')`~~ | `vars.get('lambdaio')` | ✅ 已修复 |
| `lambdaf` | ~~`params.get('lambdaf')`~~ | `vars.get('lambdaf')` | ✅ 已修复 |

---

## 3. 方程定义修复清单

### 3.1 需要添加 None 检查的方程

| 方程名 | 条件参数 | 状态 |
|--------|----------|------|
| `zconseq` | `xaFlag` | ✅ 已修复 |
| `xcshreq` | `xaFlag` | ✅ 已修复 |
| `xaceq` | `xaFlag` | ✅ 已修复 |
| `xageq` | `xaFlag` | ✅ 已修复 |
| `xaieq` | `xaFlag` | ✅ 已修复 |

### 3.2 需要跳过的方程（GAMSPy 不支持）

| 方程组 | 原因 | 状态 |
|--------|------|------|
| Dynamic Equations | GAMSPy 不支持 `Lag()` | ✅ 已跳过 |

### 3.3 需要修复语法的方程

| 方程名 | 问题 | 状态 |
|--------|------|------|
| `gdpmpeq` | `Sum((i, rp).where[...])` 语法错误 | ✅ 已修复 |

---

## 4. 标志参数创建清单

| 参数名 | 域 | 默认值 | 状态 |
|--------|-----|--------|------|
| `ndFlag` | `[r, a]` | 1 | ✅ 已创建 |
| `vaFlag` | `[r, a]` | 1 | ✅ 已创建 |
| `xpFlag` | `[r, a]` | 1 | ✅ 已创建 |
| `xaFlag` | `[r, i, aa]` | 1 | ✅ 已创建 |
| `xfFlag` | `[r, fp, a]` | 1 | ✅ 已创建 |
| `xsFlag` | `[r, i, a]` | 1 | ✅ 已创建 |
| `xmFlag` | `[r, i]` | 1 | ✅ 已创建 |
| `xwFlag` | `[r, i, rp]` | 1 | ⚠️ 域需修复 |

---

## 5. 修复优先级

### 优先级 1 (P1) - 必须修复
1. [ ] 修复 `io` 参数域：`[r, i, a]` → `[r, i, a, t]`
2. [ ] 修复 `af` 参数域：`[r, fp, a]` → `[r, fp, a, t]`
3. [ ] 创建 `alphad` 参数：`[r, i, aa, t]`
4. [ ] 创建 `alpham` 参数：`[r, i, aa, t]`
5. [ ] 修复 `sigmam` 参数域：`[i, r]` → `[r, i, aa]`

### 优先级 2 (P2) - 重要修复
6. [ ] 修复所有 `omega*` 参数域顺序
7. [ ] 创建 `alphaa` 参数
8. [ ] 创建 `bh`, `eh` 参数
9. [ ] 创建 `aug`, `auh`, `axg`, `axi` 参数
10. [ ] 创建 `lambdai` 参数

### 优先级 3 (P3) - 次要修复
11. [ ] 创建 `fctts`, `fcttx` 参数
12. [ ] 创建 `pop`, `kstock`, `depr` 参数
13. [ ] 修复 `xwFlag` 域
14. [ ] 创建 `tmarg` 参数

---

## 6. 修复代码模板

### 6.1 修复参数域的代码模板

```python
# 在 gamspy_interface.py 的 _create_gtap_elasticity_params 中添加：

# io - 投入产出系数 (需要时间维度)
io = Parameter(m, "io", domain=[r, i, a, t], description="IO coefficients")
io[r, i, a, t] = 0.1
params['io'] = io

# af - 要素份额 (需要时间维度)
af = Parameter(m, "af", domain=[r, fp, a, t], description="Factor shares")
af[r, fp, a, t] = 0.2
params['af'] = af

# alphad - 国内需求份额
alphad = Parameter(m, "alphad", domain=[r, i, aa, t], description="Domestic demand share")
alphad[r, i, aa, t] = 0.5
params['alphad'] = alphad

# alpham - 进口需求份额
alpham = Parameter(m, "alpham", domain=[r, i, aa, t], description="Import demand share")
alpham[r, i, aa, t] = 0.5
params['alpham'] = alpham

# sigmam - 进口替代弹性 (需要修复域顺序)
sigmam = Parameter(m, "sigmam", domain=[r, i, aa], description="Import substitution elasticity")
sigmam[r, i, aa] = 4.0
params['sigmam'] = sigmam
```

### 6.2 注意事项

1. **域顺序**：必须与 `equation_defs.py` 中使用的索引顺序完全一致
2. **别名集合**：`aa` 是 `a` 的别名，需要在 `sets` 中正确定义
3. **时间维度**：大多数参数在动态模型中需要时间维度 `t`
4. **默认值**：设置合理的默认值确保数值稳定性

---

## 7. 预计工作量

| 任务 | 修改文件数 | 修改行数估计 | 时间估计 |
|------|------------|--------------|----------|
| P1 优先级 | 1 | ~50 行 | 30 分钟 |
| P2 优先级 | 1 | ~80 行 | 45 分钟 |
| P3 优先级 | 1-2 | ~60 行 | 30 分钟 |
| 测试验证 | - | - | 30 分钟 |
| **总计** | **2** | **~190 行** | **~2 小时** |

---

## 8. 备选方案

如果完整修复工作量过大，可考虑：

1. **使用增强版 CGE 模型**：已稳定运行，输出完整分析结果
2. **简化 GTAP 模型**：只实现核心生产-贸易-消费方程
3. **分阶段实现**：先实现 P1 优先级，验证后再继续

---

*文档更新于: 2026-02-03*
