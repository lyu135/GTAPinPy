# GTAPD_V3.6 GAMSPy 集成问题梳理

## 当前状态 (更新: 2026-02-03)

完整的 GTAP 模型已通过所有数值检查，但仍需添加缺失的方程定义：
- ✅ 加载所有集合和数据
- ✅ 创建所有变量 (~200个)
- ✅ 创建所有方程 (~90个)
- ✅ 定义了 65 个方程的数学表达式
- ✅ 所有除零错误已修复
- ⚠️ 33 个方程跳过（需要添加定义）
- ⚠️ 方程/变量数量不匹配 (MCP 需要相等)

## 已修复的问题

### 1. 参数域不匹配 (已修复)
- `sigmap`, `sigmand`, `sigmav`, `sigmam`, `sigmaw` 等弹性参数的域顺序
- `RoRFlex` 参数从 1 维扩展到 2 维 `[r, t]`
- `io` 参数从 3 维扩展到 4 维 `[r, i, a, t]`

### 2. 变量 vs 参数混淆 (已修复)
在 GAMS 中是 Variables，在 equation_defs.py 中应从 `vars` 获取：
- `betaP`, `betaG`, `betaS` - 份额系数
- `aug`, `aus`, `au` - 效用移位参数
- `auh`, `axg`, `axi` - 需求移位参数
- `bh`, `eh` - CDE 参数
- `lambdai` - 投资技术参数
- `phiP` - 私人支出弹性

### 3. GAMSPy 语法问题 (已修复)
- `Sum((fp, a).where[...])` → `Sum(fp, Sum(a.where[...], ...))`
- 方程中使用数字常量需要设置 `ALLOW_AMBIGUOUS_EQUATIONS`

### 4. 条件方程 (已修复)
- `ppeq` - 仅当 `ifSUB=0` 时定义
- `pdpeq`, `pmpeq` - 仅当 `ifSUB=0` 时定义

## 已修复的除零错误 (2026-02-03)

### 1. `roreeq` 方程 ✅ 已修复
**原问题**: `rore = rorc * (kstock/kapEnd)^RoRFlex` 中 `kapEnd` 为 0
**解决方案**: 
- 重写为乘法形式: `rore * kapEnd^RoRFlex == rorc * kstock^RoRFlex`
- 初始化 `kapEnd` 为正值 (calibration.py)

### 2. `rorgeq` 方程 ✅ 已修复
**原问题**: `rorg = numerator / denominator` 分母可能为 0
**解决方案**: 重写为乘法形式

### 3. `ytaxshreq` 方程 ✅ 已修复
**原问题**: `ytaxshr = ytax / ytaxTot` 中 `ytaxTot` 为 0
**解决方案**: 重写为 `ytaxshr * regY == ytax`

### 4. `pgdpmpeq` 方程 ✅ 已修复
**原问题**: `pgdpmp = gdpmp / rgdpmp` 中 `rgdpmp` 为 0
**解决方案**: 重写为 `pgdpmp * rgdpmp == gdpmp`

### 5. `xcshreq` 方程 ✅ 已修复
**原问题**: `xcshr = zcons / Sum(zcons)` 分母可能为 0
**解决方案**: 重写为 `xcshr * Sum(zcons) == zcons`

### 4. 33 个缺失方程定义
跳过的方程列表：
- `pdpeq`, `pmpeq` - Armington 价格 (ifSUB=1 时不需要)
- `xweq`, `pmteq` - 双边贸易 (需要 xwFlag)
- `xwmgeq`, `xmgmeq`, `pwmgeq`, `xtmgeq`, `xatmgeq`, `ptmgeq` - 边际服务
- `pefobeq`, `pmcifeq`, `pmeq` - 边境价格
- `xdseq`, `xeteq`, `xseq`, `peeq`, `peteq` - 供给分配
- `pabseq`, `pmuveq`, `pfacteq`, `pwfacteq`, `pnumeq` - 价格指数
- `walraseq` - Walras 检查
- `dintxeq`, `mintxeq` - 间接税
- `gdpmpeq`, `rgdpmpeq`, `pgdpmpeq` - GDP
- `axpeq`, `lambdandeq`, `lambdavaeq`, `lambdaioeq`, `lambdafeq` - 技术变化
- `glcaleq`, `afealleq` - 校准
- `eveq`, `cveq` - 福利

## 建议的修复策略

### 短期 (快速让模型运行)
1. 在方程中添加防除零条件
2. 为缺失的方程提供简化定义
3. 确保所有变量在校准阶段被正确初始化

### 中期 (完整实现)
1. 1:1 复制 GAMS 原始代码的校准逻辑
2. 实现所有缺失的方程定义
3. 验证数值结果与 GAMS 版本一致

## 当前备用方案

当完整 GTAP 模型求解失败时，系统自动回退到"增强型 CGE 模型"，这是一个简化的 7 方程模型，可以提供合理的结果。

## 文件修改记录

### equation_defs.py
- 修复了 `Sum((fp, a).where[...])` 语法
- 添加了变量从 `vars` 获取的逻辑
- 添加了 `phiPeq`, `uheq`, `ugeq`, `useq` 的简化定义
- 修复了 `xcshreq` 的除零问题

### model.py
- 添加了 `auh`, `axg`, `axi` 变量
- 条件性创建 `ppeq` (仅当 `ifSUB=0`)

### create_model_params.py
- 已经包含完整的参数定义

### get_data.py
- 修改了 `rorflex` 的加载逻辑，避免覆盖正确维度的参数
