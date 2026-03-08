# Weijie 每日面试准备 | 2026-03-04
**方向**：数据分析师 + 量化研究 | **行业**：金融  
**难度**：中-高 | **预计耗时**：90 分钟

---

## 📌 技术面试题

### 题目 1：计算投资组合的夏普比率（SQL）

**背景场景**：  
你在量化基金工作，需要评估过去 6 个月内不同策略的风险调整收益。给定每日交易日志表，计算每个策略的夏普比率（年化）。

**数据表结构**：
```
trades (
  trade_date DATE,
  strategy_name VARCHAR,
  daily_return FLOAT,  -- 日收益率，范围 [-1, +1]
  position_size INT
)
```

**问题**：写 SQL 查询，计算每个策略的年化夏普比率（假设无风险利率为 0）

---

**思路分析**：
1. **夏普比率公式**：Sharpe = 年化平均收益 / 年化收益波动率
2. **需要计算**：
   - 平均日收益率 (mean)
   - 日收益率标准差 (std)
   - 年化系数（250 个交易日）
3. **难点**：窗口函数、分组聚合、年化转换

---

**完整答案**：

```sql
WITH strategy_returns AS (
  SELECT
    strategy_name,
    AVG(daily_return) as mean_daily_return,
    STDDEV(daily_return) as std_daily_return,
    COUNT(DISTINCT trade_date) as trading_days
  FROM trades
  WHERE trade_date >= CURRENT_DATE - INTERVAL '6 months'
  GROUP BY strategy_name
)
SELECT
  strategy_name,
  ROUND(mean_daily_return * 250, 4) as annualized_return,
  ROUND(std_daily_return * SQRT(250), 4) as annualized_volatility,
  ROUND(
    (mean_daily_return * 250) / (std_daily_return * SQRT(250)),
    4
  ) as sharpe_ratio,
  trading_days
FROM strategy_returns
ORDER BY sharpe_ratio DESC;
```

**关键点讲解**：
- `STDDEV()` 计算样本标准差（分母为 n-1）
- `SQRT(250)` 用于年化波动率（假设 250 个交易日/年）
- 夏普比率 > 1 通常被认为"较好"，> 2 为"优秀"
- 实际应用中需要处理 NULL 值和极端数据

---

### 题目 2：多因子模型特征工程（Python）

**背景场景**：  
你需要构建一个多因子选股模型，包含 5 个原始因子。这些因子来自不同数据源，量纲和分布差异大。需要进行标准化和去极值处理。

**数据示例**：
```python
import pandas as pd

df = pd.DataFrame({
    'stock_id': ['A']*10 + ['B']*10,
    'price_to_earnings': [15.2, 18.5, 200.0, 12.1, ...],  # 极值
    'revenue_growth': [0.05, -0.03, 0.15, ...],
    'roe': [0.12, 0.08, 0.25, ...],
    'debt_ratio': [0.3, 0.5, 0.8, ...],
    'dividend_yield': [0.02, 0.03, 0.01, ...]
})
```

**问题**：实现因子的去极值、标准化处理，生成适合模型训练的因子矩阵

---

**思路分析**：
1. **去极值方法**：
   - 3-sigma 法（超过 3 倍标准差的值截断到 3σ）
   - 百分位法（使用 1% 和 99% 分位数）
2. **标准化方法**：
   - Z-score：(x - mean) / std
   - Min-Max：(x - min) / (max - min)
3. **处理顺序**：去极值 → 标准化（不能反过来！）

---

**完整答案**：

```python
import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler

def process_factors(df, method='zscore', extreme_method='zsigma'):
    """
    因子处理管道
    
    Args:
        df: DataFrame with columns ['stock_id', factor cols...]
        method: 'zscore' or 'minmax'
        extreme_method: 'zsigma' (3-sigma) or 'quantile' (1%-99%)
    """
    
    # 1. 分离 ID 列和因子列
    id_cols = ['stock_id']
    factor_cols = [col for col in df.columns if col not in id_cols]
    
    # 2. 去极值处理
    df_clean = df.copy()
    
    if extreme_method == 'zsigma':
        # 3-sigma 法
        for col in factor_cols:
            mean = df_clean[col].mean()
            std = df_clean[col].std()
            upper = mean + 3 * std
            lower = mean - 3 * std
            df_clean[col] = df_clean[col].clip(lower, upper)
    
    elif extreme_method == 'quantile':
        # 百分位法
        for col in factor_cols:
            q1 = df_clean[col].quantile(0.01)
            q99 = df_clean[col].quantile(0.99)
            df_clean[col] = df_clean[col].clip(q1, q99)
    
    # 3. 标准化
    if method == 'zscore':
        scaler = StandardScaler()
        df_clean[factor_cols] = scaler.fit_transform(df_clean[factor_cols])
    
    elif method == 'minmax':
        for col in factor_cols:
            min_val = df_clean[col].min()
            max_val = df_clean[col].max()
            df_clean[col] = (df_clean[col] - min_val) / (max_val - min_val)
    
    # 4. 检查处理结果
    print(f"处理后因子统计：\n{df_clean[factor_cols].describe()}")
    
    return df_clean

# 使用示例
df_processed = process_factors(df, method='zscore', extreme_method='quantile')
print(df_processed.head())
```

**关键点讲解**：
- **为什么先去极值再标准化**：极值会影响均值和标准差的计算，导致标准化效果变差
- **3-sigma vs 百分位**：3-sigma 对正态分布友好；百分位更稳健，推荐用于实战
- **Z-score vs Min-Max**：Z-score 用于线性模型（回归、逻辑回归）；Min-Max 用于树模型和神经网络

---

### 题目 3：A/B 测试的统计推断（统计学）

**背景场景**：  
你的团队开发了一个新的交易信号算法。需要用 A/B 测试验证它是否显著优于现有算法。在过去 60 个交易日的回测中：
- **方案 A**（现有）：平均日收益 0.8%，标准差 1.5%
- **方案 B**（新）：平均日收益 1.1%，标准差 1.8%

**问题**：用统计检验判断方案 B 是否显著优于方案 A（显著性水平 α=0.05）

---

**思路分析**：
1. **假设设定**：
   - H₀（零假设）：μₐ = μᵦ（两个方案收益相等）
   - H₁（备择假设）：μₐ < μᵦ（方案 B 更优）
   - 这是**单侧检验**

2. **检验方法**：
   - 选用 **两样本 t 检验**（独立样本）
   - 假设两个样本来自正态分布且方差齐次

3. **计算步骤**：
   - 计算合并标准差
   - 计算 t 统计量
   - 查 t 分布表或计算 p 值
   - 判决：如果 p < 0.05，拒绝 H₀

---

**完整答案**：

```python
import numpy as np
from scipy import stats

# 给定数据
n_a, n_b = 60, 60
mean_a, mean_b = 0.008, 0.011
std_a, std_b = 0.015, 0.018

# 1. 计算合并标准差
s_pooled = np.sqrt(
    ((n_a - 1) * std_a**2 + (n_b - 1) * std_b**2) / (n_a + n_b - 2)
)

# 2. 计算标准错误
se = s_pooled * np.sqrt(1/n_a + 1/n_b)

# 3. 计算 t 统计量
t_stat = (mean_b - mean_a) / se

# 4. 计算 p 值（单侧检验）
df = n_a + n_b - 2  # 自由度
p_value = 1 - stats.t.cdf(t_stat, df)  # 右尾概率

print(f"合并标准差: {s_pooled:.6f}")
print(f"标准错误: {se:.6f}")
print(f"t 统计量: {t_stat:.4f}")
print(f"自由度: {df}")
print(f"p 值: {p_value:.4f}")
print(f"\n结论: {'拒绝 H₀，方案 B 显著优于方案 A' if p_value < 0.05 else '无法拒绝 H₀'}")

# 备选：使用 scipy 内置函数
t_stat_scipy, p_value_scipy = stats.ttest_ind(
    [mean_b]*60, [mean_a]*60, 
    equal_var=True
)
```

**关键点讲解**：
- **t 检验的前提**：样本来自正态分布、方差齐次（Levene 检验验证）
- **自由度**：n₁ + n₂ - 2（因为估计了两个参数：μ₁ 和 μ₂）
- **单侧 vs 双侧**：单侧更有统计力，但需要提前确定方向
- **实战风险**：仅凭一次 60 天的回测做决策风险大，应该结合多次验证

---

## 💡 技术概念题

### 概念题 1：什么是蒙特卡洛模拟？在量化中有什么应用？

**标准回答**：

蒙特卡洛模拟是一种通过**随机采样**来估计复杂问题答案的数值方法。

**核心思想**：
1. 根据已知分布生成随机样本（通常是正态分布、对数正态分布）
2. 对每个样本执行计算（如路径模拟）
3. 汇总结果，得到数值估计

**量化应用场景**：

| 应用 | 说明 |
|------|------|
| **期权定价** | Black-Scholes 解析解复杂时，用 MC 模拟股票路径 |
| **风险评估** | 模拟 1000 条收益率路径，计算 VaR（置信度 95%） |
| **投资组合优化** | 生成随机权重组合，找 Efficient Frontier |
| **策略回测** | 蒙特卡洛重采样，评估策略对滑点/延迟的鲁棒性 |

**代码示例**：
```python
import numpy as np

# 模拟股票价格路径（几何布朗运动）
def monte_carlo_stock_path(S0, mu, sigma, T, N_steps, N_paths):
    """
    S0: 初始价格
    mu: 年化收益率
    sigma: 年化波动率
    T: 时间（年）
    N_steps: 时间步数
    N_paths: 路径数
    """
    dt = T / N_steps
    paths = np.zeros((N_paths, N_steps + 1))
    paths[:, 0] = S0
    
    for i in range(1, N_steps + 1):
        Z = np.random.standard_normal(N_paths)
        paths[:, i] = paths[:, i-1] * np.exp(
            (mu - 0.5 * sigma**2) * dt + sigma * np.sqrt(dt) * Z
        )
    
    return paths

# 示例：10000 条路径，252 个交易日
paths = monte_carlo_stock_path(S0=100, mu=0.10, sigma=0.20, 
                               T=1, N_steps=252, N_paths=10000)
print(f"终端价格统计：\n均值={paths[:, -1].mean():.2f}\n"
      f"std={paths[:, -1].std():.2f}\n"
      f"5% VaR={np.percentile(paths[:, -1], 5):.2f}")
```

---

### 深入追问 1

**追问**：如果用 MC 模拟来计算期权价格，精度如何保证？与解析解相比性能如何？

**深入回答**：

**精度问题**：
- MC 结果围绕真值的随机波动，标准误 = σ / √N
- 要减小标准误，需要增加路径数（计算成本线性增加）
- **加速技术**：
  - 方差缩减（Antithetic sampling、重要度采样）
  - 拟蒙特卡洛（Quasi-MC，用低差异序列代替伪随机数）

**性能对比**：
```
| 方法 | 精度 | 速度 | 适用场景 |
|------|------|------|---------|
| Black-Scholes | 精确 | 极快 | 欧式期权 |
| 二叉树 | 高 | 中等 | 美式期权、简单 |
| MC（标准） | 中 | 慢 | 高维（篮子期权） |
| MC（加速） | 高 | 快 | 生产环境 |
```

**量化对答**：
> "在实盘中，如果计算欧式期权，我会用 B-S；如果是美式期权或篮子期权（高维），就用 MC + 方差缩减。对精度要求高时，用拟 MC，能用 1000 条路径达到标准 MC 的 10 万条路径效果。"

---

### 概念题 2：什么是 Value at Risk（VaR）？如何在交易系统中应用？

**标准回答**：

**定义**：VaR（风险价值）是在给定置信度下，投资组合在给定时间期间内的**最大可能损失**。

**数学表述**：
```
VaR_α = -inf{x | P(Loss > x) ≤ 1 - α}
```

举例：95% 置信度下，1 天 VaR = $100 万，意思是"有 95% 的概率，明天不会亏超过 100 万"。

**三种计算方法**：

1. **历史模拟法**（无参）
   - 取过去 N 天的历史收益率
   - 按从大到小排序
   - VaR = 第 (1-α)×N 个位置的损失

2. **参数法**（假设正态分布）
   - VaR = -Zα × σ × P（其中 Zα 是标准正态分位数）
   - 简单快速，但对尾部风险低估

3. **蒙特卡洛法**（灵活）
   - 模拟路径
   - 取相应分位数

**交易系统应用**：
```python
import numpy as np

# 交易前风控检查
def check_var_limit(position_value, daily_vol, var_limit_pct=0.02):
    """
    检查头寸是否超过 VaR 限制
    
    position_value: 头寸价值（美元）
    daily_vol: 日波动率
    var_limit_pct: VaR 限制（占头寸的 %）
    """
    var_95 = position_value * 1.645 * daily_vol  # 95% 置信度
    var_limit = position_value * var_limit_pct
    
    print(f"1天 VaR (95%): ${var_95:,.0f}")
    print(f"VaR 限制: ${var_limit:,.0f}")
    
    if var_95 > var_limit:
        print("⚠️ 超过风险限制，拒绝开仓")
        return False
    else:
        print("✓ 风险可控，允许开仓")
        return True

# 示例
check_var_limit(position_value=1_000_000, daily_vol=0.015, var_limit_pct=0.02)
```

---

### 深入追问 2

**追问**：VaR 有什么局限性？如何克服？

**深入回答**：

**VaR 的三大局限**：

1. **不反映尾部风险**
   - VaR 只告诉你"95% 下不会亏超过 X"，但对那 5% 的极端情况一无所知
   - 2008 年金融危机，许多被认为"安全"的 VaR 都爆了

2. **假设正态分布**
   - 金融收益率往往有肥尾（Leptokurtosis），极端事件比正态分布预测的更频繁
   - 参数法会严重低估风险

3. **非凸风险度量**
   - VaR 不满足次可加性：组合 VaR ≠ 各头寸 VaR 之和
   - 这意味着分散化在数学上不一定有效（违反直觉）

**改进方案**：

| 改进方向 | 方法 | 优势 |
|---------|------|------|
| **尾部风险** | CVaR/ES（Expected Shortfall）| 考虑超出 VaR 的损失 |
| **分布假设** | 历史模拟、MC | 无参或灵活参数 |
| **压力测试** | 极端情景分析 | 捕捉未曾发生过的风险 |

**对答示范**：
> "我在实战中用 VaR 作为基础风控线，但同时跟踪 CVaR（尾部均值）和 Drawdown（最大回撤）。对高风险头寸，我还会做压力测试——比如'如果黑天鹅事件发生，这个头寸会怎样'。VaR 只是防线之一，不是全部。"

---

## 📋 今日学习建议

1. **重点复习**：SQL 窗口函数（题目 1 的核心）
2. **手写代码**：题目 2 的因子处理管道（实战高频）
3. **概念理解**：概念题 1、2 的深入追问很常见，提前背下来
4. **练习方向**：
   - 在真实数据上跑一遍 MC 模拟
   - 用自己的策略回测数据计算 VaR

---

## 🎯 面试提示

- **当被问到题目 1** 时，强调"年化系数 250"的必要性，以及实战中如何处理交易日非连续的情况
- **当被问到题目 2** 时，主动提到"去极值前后的对比"，这展现了对数据问题的敏感性
- **当被问到概念题** 时，不要只背定义，要讲清"为什么这个概念在金融中重要"和"我在哪里用过"
- **追问应对**：准备好"我遇到过的实际问题"的例子，比"我听说过"更有说服力

---

**祝 Weijie 面试顺利！💪**
