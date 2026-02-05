# GTAPD_V3.5 修复日志

## 修复日期: 2026-02-03

### 概述
为将 GTAPD_V3.5 完整 GTAP 模型集成到 CGE-OxMarTrans 战争冲击分析框架中，进行了以下修复。

---

## 1. get_data.py - 数据加载模块

### 问题 1.1: Symbol 重复创建错误
- **错误信息**: `Exception: Attempting to create a new symbol named 'vdfb' but an object with this name already exists in the Container`
- **原因**: 代码先用 `Parameter(m, "vdfb", ...)` 创建符号，然后调用 `m.read()` 时 GAMSPy 又尝试创建同名符号
- **修复**: 
  ```python
  # 修复前
  vdfb = Parameter(m, "vdfb", domain=[i0, a0, r], ...)
  m.read(data_file, ["vdfb", ...])
  
  # 修复后
  m.read(data_file, ["vdfb", ...])  # 先加载，自动创建符号
  vdfb = m["vdfb"]  # 再获取引用
  ```

### 问题 1.2: pop 符号冲突
- **错误信息**: Symbol 'pop' 在 GDX 数据文件中是 Parameter，但在 model.py 中需要定义为 Variable
- **原因**: GDX 文件中的 `pop` 参数与模型中的 `pop` 变量名称冲突
- **修复**:
  ```python
  # 将 GDX 中的 pop 加载为 pop0
  pop0 = Parameter(m, "pop0", domain=[r], description="Population")
  m.loadRecordsFromGdx(data_file, symbol_names={"pop": "pop0"})
  ```

### 问题 1.3: 弹性参数缺失
- **错误信息**: `ValueError: User specified to read symbol 'esubt', but it does not exist in the GDX file`
- **原因**: `10x10Prm.gdx` 文件中缺少部分弹性参数 (`esubt`, `esubc`, `esubq`, `esubi`)
- **修复**:
  ```python
  # 只加载存在的参数
  existing_params = ["esubva", "etraq", "incpar", "subpar", "esubg",
                     "esubd", "esubm", "esubs", "etrae", "rorflex"]
  m.read(prm_file, existing_params)
  
  # 为缺失的参数创建默认值
  esubt = Parameter(m, "esubt", domain=[a0, r], ...)
  esubt[a0, r] = 0.5  # GTAP 标准默认值
  ```

### 问题 1.4: rorflex 命名不一致
- **原因**: GDX 中为 `rorflex`，代码其他部分期望 `rorFlex0`
- **修复**: 加载后复制数据到新参数名

---

## 2. calibration.py - 校准模块

### 问题 2.1: GDX 列名格式问题
- **错误信息**: `KeyError: 's1vdfb'`
- **原因**: GDX 加载的 DataFrame 列名格式为 `s0vdfb, s1vdfb, s2vdfb, value`，与 pandas merge 操作不兼容
- **修复**: 修改 `get_param_records()` 函数，将所有维度列标准化为 `dim0, dim1, dim2, ...`
  ```python
  def get_param_records(param) -> Optional[pd.DataFrame]:
      # ... 
      # 标准化所有维度列名
      rename_map = {}
      dim_idx = 0
      for col in df.columns:
          if col in ['value', 'level']:
              continue
          rename_map[col] = f'dim{dim_idx}'
          dim_idx += 1
      if rename_map:
          df = df.rename(columns=rename_map)
      return df
  ```

### 问题 2.2: 计算参数与 GDX 参数列名不一致
- **错误信息**: `KeyError: 'dim0'`
- **原因**: 
  - GDX 加载的参数: 列名 `s0xxx, s1xxx, s2xxx` → 标准化为 `dim0, dim1, dim2`
  - 计算创建的参数: 列名 `endw, acts, reg` (Set 名称)
- **修复**: `get_param_records()` 对所有参数统一按位置标准化列名

### 问题 2.3: 硬编码区域列名
- **错误信息**: `KeyError: 'r'` (多处)
- **原因**: 代码中多处硬编码 `region_col = 'r'`，但标准化后列名是 `dim2`
- **修复**: 
  1. 新增辅助函数 `get_region_col(df, expected_pos)`
  2. 替换所有硬编码的 `region_col = 'r'` 为动态获取
  ```python
  def get_region_col(df: pd.DataFrame, expected_pos: int = -1) -> str:
      dim_cols = [c for c in df.columns if c.startswith('dim')]
      if expected_pos == -1:
          return dim_cols[-1]  # 最后一个维度通常是区域
      return dim_cols[expected_pos] if expected_pos < len(dim_cols) else dim_cols[-1]
  ```
- **修复位置**: 第 1126, 1129, 1547, 1572, 1848, 1856 行附近

---

## 3. equation_defs.py - 方程定义模块

### 问题 3.1: 变量名大小写不一致
- **错误信息**: `KeyError: 'yTaxInd'`
- **原因**: 
  - `model.py` 定义: `ytaxInd` (小写 t)
  - `equation_defs.py` 访问: `yTaxInd` (大写 T)
- **修复**: 全局替换 `yTaxInd` → `ytaxInd`

---

## 4. gamspy_interface.py - 接口模块

### 问题 4.1: 版本号显示错误
- **原因**: 日志消息中版本号硬编码为 `V3.3`
- **修复**: 替换为 `V3.5`

### 问题 4.2: GTAP 路径配置
- **修复**: 更新 `GTAP_PATH` 指向 `GTAPD_V3.5`

---

## 5. data/__init__.py

### 问题 5.1: 语法错误
- **错误信息**: `SyntaxError: invalid syntax`
- **原因**: import 语句和 `__all__` 列表之间缺少换行符
- **修复**: 添加换行符

---

## 当前状态

### ✅ 已通过
- 数据加载 (`load_gtap_data`)
- 参数加载 (`load_gtap_parameters`) 
- 校准初始化 (17 个步骤全部通过)
  1. Initializing prices
  2. Initializing Armington demands
  3. Initializing production
  4. Initializing private demand
  5. Initializing public demand
  6. Initializing investment demand
  7. Initializing make module
  8. Initializing trade module
  9. Initializing margins module
  10. Initializing income distribution
  11. Initializing emissions
  12. Initializing elasticities
  13. Initializing income allocation
  14. Initializing factor markets
  15. Initializing closure
  16. Calibrating parameters
  17. Rescaling variables

### ❌ 待修复
- 方程定义模块 (`equation_defs.py`)
  - 缺失标志参数: `xaFlag`, `xpFlag`, `vaFlag`, `xfFlag` 等
  - 这些参数用于 GTAP 模型的条件控制，需要在 `model.py` 中创建

---

## 文件修改清单

| 文件 | 修改类型 |
|------|----------|
| `GTAPD_V3.5/gtap/get_data.py` | 重构数据加载逻辑 |
| `GTAPD_V3.5/gtap/calibration.py` | 添加辅助函数，修复列名处理 |
| `GTAPD_V3.5/gtap/equation_defs.py` | 修复变量名大小写 |
| `cge_oxmartrans/models/gamspy_interface.py` | 更新路径和版本号 |
| `cge_oxmartrans/data/__init__.py` | 修复语法错误 |
| `run_my_analysis.py` | 更新 GTAP_DIR 路径 |
