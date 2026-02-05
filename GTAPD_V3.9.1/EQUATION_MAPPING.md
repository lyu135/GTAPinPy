# GTAP 方程映射：GAMS → GAMSPy

## 当前缺失的方程 (37个)

根据运行结果，以下方程缺失定义：
- zconseq, pgeq, xaieq, pieq, pdpeq, pmpeq, xdseq, xeteq, xseq, peeq, peteq
- xwmgeq, xmgmeq, pwmgeq, xtmgeq, xatmgeq, ptmgeq
- pefobeq, pmcifeq, pmeq
- pabseq, pmuveq, pfacteq, pwfacteq, pnumeq, walraseq
- dintxeq, mintxeq, ytaxshreq, gdpmpeq, rgdpmpeq, pgdpmpeq
- axpeq, lambdandeq, lambdavaeq, lambdaioeq, lambdafeq, glcaleq, afealleq
- eveq, cveq

## 方程类别与 GAMS 定义

### 1. 私人消费方程 (Section 5)

#### zconseq - 辅助消费变量 (model.gms line 760-765)
```gams
zconseq(r,i,h,t)$(rs(r) and ts(t) and xaFlag(r,i,h) ne 0)..
   zcons(r,i,h,t) =e= (alphaa(r,i,h,t)*bh(r,i,t)
                   * (pa(r,i,h,t)**bh(r,i,t))
                   * (uh(r,h,t)**(eh(r,i,t)*bh(r,i,t)))
                   * ((yc(r,t)/pop(r,t))**(-bh(r,i,t))))$(%utility% eq CDE)
                   + (alphaa(r,i,h,t))$(%utility% eq CD) ;
```
**GAMSPy 要求**: 
- CDE 效用需要 `bh`, `eh`, `uh`, `yc`, `pop`
- CD 效用只需要 `alphaa`
- 需要条件判断 utility 类型

#### xcshreq - 家庭预算份额 (model.gms line 769-770)
```gams
xcshreq(r,i,h,t)$(rs(r) and ts(t) and xaFlag(r,i,h) ne 0)..
   xcshr(r,i,h,t) =e= zcons(r,i,h,t)/sum(j$xaFlag(r,j,h), zcons(r,j,h,t)) ;
```
**问题**: 分母可能为零 → 需要添加防护

### 2. 政府需求方程

#### pgeq - 政府支出价格缩减指数 (model.gms line 810-816)
```gams
pgeq(r,t)$(rs(r) and ts(t))..
   0 =e= (axg(r,t)*pg(r,t) - sum(gov,prod(i$xaFlag(r,i,gov),
                  (pa(r,i,gov,t)/alphaa(r,i,gov,t))**alphaa(r,i,gov,t))))$(sigmag(r) eq 1)
      +  ((axg(r,t)*pg(r,t))**(1-sigmag(r)) - sum(gov,sum(i$xaFlag(r,i,gov),
                     alphaa(r,i,gov,t)*pa(r,i,gov,t)**(1-sigmag(r)))))$(sigmag(r) ne 1) ;
```
**GAMSPy 要求**:
- 需要 `axg` (变量，在 vars 中)
- `prod()` 操作符在 GAMSPy 中需要用 `Product` 或转换为 `exp(Sum(log()))`
- sigmag = 1 是 Cobb-Douglas, sigmag ≠ 1 是 CES

### 3. 投资需求方程

#### xaieq - 投资 Armington 需求 (model.gms line 837-839)
```gams
xaieq(r,i,inv,t)$(rs(r) and ts(t) and xaFlag(r,i,inv) ne 0)..
   xa(r,i,inv,t)*lambdai(r,i,t) =e=
      alphaa(r,i,inv,t)*xi(r,t)*(lambdai(r,i,t)*pi(r,t)/pa(r,i,inv,t))**sigmai(r) ;
```
**GAMSPy 要求**: 需要 `lambdai`, `alphaa`, `sigmai`

#### pieq - 投资价格缩减指数 (model.gms line 843-852)
```gams
pieq(r,t)$(rs(r) and ts(t))..
   0 =e= (axi(r,t)*pi(r,t) - sum(inv,prod(i$alphaa(r,i,inv,t),
                  (pa(r,i,inv,t)/(lambdai(r,i,t)*alphaa(r,i,inv,t)))**alphaa(r,i,inv,t))))
      $(sigmai(r) eq 1) ...
```
**GAMSPy 要求**: 类似 pgeq，需要 `axi`, `prod()` 转换

### 4. Armington 价格方程 (仅当 not ifSUB)

#### pdpeq - 国内商品代理人价格 (model.gms line 883-892)
```gams
pdpeq(r,i,aa,t)$(rs(r) and ts(t) and alphad(r,i,aa,t) ne 0 and not ifSUB)..
   pdp(r,i,aa,t) =e= (1 + dintx(r,i,aa,t))*pd(r,i,t) ;
```
**注意**: 当 ifSUB=1 时，此方程不定义

#### pmpeq - 进口商品代理人价格 (model.gms line 893-902)
```gams
pmpeq(r,i,aa,t)$(rs(r) and ts(t) and alpham(r,i,aa,t) ne 0 and not ifSUB)..
   pmp(r,i,aa,t) =e= (1 + mintx(r,i,aa,t))*pmt(r,i,t) ;
```

### 5. 关键变量识别

以下在 GAMS 中是 **Variables** (不是 Parameters):
- `axg(r,t)` - 政府支出移位参数
- `axi(r,t)` - 投资支出移位参数
- `auh(r,h,t)` - 家庭效用移位参数
- `aug(r,t)` - 政府效用移位参数
- `aus(r,t)` - 储蓄效用移位参数
- `au(r,t)` - 总效用移位参数
- `betap(r,t)`, `betag(r,t)`, `betas(r,t)` - 份额系数
- `lambdai(r,i,t)` - 投资技术移位
- `bh(r,i,t)`, `eh(r,i,t)` - CDE 参数 (也是 Variables)

## 修复策略

1. 确保所有必需的 Variables 在 model.py 中创建
2. 对于 prod() 使用 GAMSPy 的替代方案
3. 对于除零风险添加防护条件
4. 对于 ifSUB 条件方程，只在适当条件下定义
5. 使用 CD 效用 (sigmag=1, sigmai=1) 简化方程
