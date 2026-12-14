"""Mock 模式：无 API 密钥时用预置回复跑通整条流水线。

目的不是冒充真模型，而是让新用户零配置体验完整流程，
也让自动化测试可以在没有网络和密钥的环境里验证管线本身。
所有 mock 产物都明确标注「MOCK 演示」，不会与真实结果混淆。
预置的求解脚本对应 examples/example_problem.md（生产计划优化），
是真正会执行的代码，会算出真实数值并画图（装有 matplotlib 时）。
"""

from __future__ import annotations

import re

MOCK_NOTICE = "> 注意：MOCK 演示内容，由 --mock 模式预置生成，未调用真实大模型，仅用于体验流程。\n"

_ANALYSIS = MOCK_NOTICE + """
## 子问题拆解
- 问题一：在设备工时与原材料双重约束下，确定产品甲、乙的日产量，使总利润最大。
- 问题二：原材料供应量增加 10% 后，最优生产计划与最大利润如何变化（灵敏度分析）。

## 已知条件与数据
- 产品甲利润 40 元/件，产品乙利润 30 元/件；
- 设备工时：甲 2 小时/件、乙 1 小时/件，每日可用 100 小时；
- 原材料：甲 1 kg/件、乙 2 kg/件，每日供应 90 kg；
- 市场需求上限：甲不超过 40 件/日，乙不超过 50 件/日；产量为非负整数。

## 需要交付的结果
- 问题一：最优日产量组合与最大日利润（数值）；
- 问题二：原材料增加 10% 后的最优组合、最大利润及增幅，并给出管理含义。

## 难点与注意点
- 产量是整数，需注意整数最优与连续松弛最优的差别；
- 约束有四条（工时、原材料、两种需求上限），漏写任何一条都会得到不可行方案。
"""

_MODEL_PLAN = MOCK_NOTICE + """
## 总体思路
两个子问题都是带整数约束的线性规划：问题一求最优生产计划，
问题二在同一模型上只改原材料右端项，做灵敏度对比。变量规模小（2 个整数变量），
可用枚举法精确求解并与连续松弛解对照验证。

## 各子问题模型方案
### 问题一
- 方法：整数线性规划。目标与约束均为线性，变量为整数，符合题意。
- 决策变量：x = 产品甲日产量（件），y = 产品乙日产量（件）。
- 目标函数：max z = 40x + 30y。
- 约束：2x + y <= 100（工时）；x + 2y <= 90（原材料）；x <= 40；y <= 50；x、y 为非负整数。
- 求解算法：枚举全部可行整点（41 乘 51 个）取利润最大者，精确无误差；规模大时可换分支定界法。

### 问题二
- 方法：同上，仅把原材料约束改为 x + 2y <= 99，重新求解并与问题一对比利润增幅。

## 模型假设（初稿）
- 单位利润、单位工时与单位原材料消耗不随产量变化；
- 产品全部能按需求上限售出，无库存与损耗；
- 设备工时与原材料供应量在当日确定不变。

## 符号说明（初稿）
| 符号 | 含义 | 单位 |
|---|---|---|
| x | 产品甲日产量 | 件 |
| y | 产品乙日产量 | 件 |
| z | 日总利润 | 元 |
"""

# 真正可执行的求解脚本：枚举法解整数线性规划 + 可行域散点图（无 matplotlib 时跳过绘图）。
_SOLUTION_LINES = [
    "# -*- coding: utf-8 -*-",
    "# [MOCK 演示脚本] 生产计划优化：枚举法求解整数线性规划。",
    "# 问题一：工时 2x+y<=100，原材料 x+2y<=90，x<=40，y<=50，max 40x+30y。",
    "# 问题二：原材料供应增加 10%，即 x+2y<=99，其余不变。",
    "",
    "def solve(raw_material_limit):",
    "    # 枚举全部可行整点，返回 (最大利润, 最优 x, 最优 y)。",
    "    best = (-1, 0, 0)",
    "    for x in range(0, 41):  # 产品甲需求上限 40",
    "        for y in range(0, 51):  # 产品乙需求上限 50",
    "            if 2 * x + y > 100:  # 设备工时约束",
    "                continue",
    "            if x + 2 * y > raw_material_limit:  # 原材料约束",
    "                continue",
    "            profit = 40 * x + 30 * y",
    "            if profit > best[0]:",
    "                best = (profit, x, y)",
    "    return best",
    "",
    "profit1, x1, y1 = solve(90)",
    "print('[MOCK 演示] 问题一求解结果：')",
    "print(f'  最优生产计划：产品甲 {x1} 件/日，产品乙 {y1} 件/日')",
    "print(f'  最大日利润：{profit1} 元')",
    "print(f'  工时使用：{2 * x1 + y1} / 100 小时；原材料使用：{x1 + 2 * y1} / 90 kg')",
    "",
    "profit2, x2, y2 = solve(99)  # 原材料 90 kg 增加 10% -> 99 kg",
    "print('[MOCK 演示] 问题二求解结果（原材料增加 10%）：')",
    "print(f'  最优生产计划：产品甲 {x2} 件/日，产品乙 {y2} 件/日')",
    "print(f'  最大日利润：{profit2} 元')",
    "print(f'  利润增加：{profit2 - profit1} 元（增幅 {(profit2 - profit1) / profit1 * 100:.2f}%）')",
    "",
    "# 绘图：可行域散点 + 问题一最优点（无 matplotlib 时跳过，不影响数值结果）",
    "try:",
    "    import matplotlib",
    "    matplotlib.use('Agg')",
    "    import matplotlib.pyplot as plt",
    "    feasible = [(x, y) for x in range(41) for y in range(51)",
    "                if 2 * x + y <= 100 and x + 2 * y <= 90]",
    "    plt.figure(figsize=(7, 5))",
    "    plt.scatter([p[0] for p in feasible], [p[1] for p in feasible],",
    "                s=6, alpha=0.35, label='feasible plans')",
    "    plt.scatter([x1], [y1], s=180, marker='*', color='red',",
    "                label=f'optimum ({x1}, {y1})')",
    "    plt.xlabel('product A output (units/day)')",
    "    plt.ylabel('product B output (units/day)')",
    "    plt.title('Feasible region and optimal production plan')",
    "    plt.legend()",
    "    plt.grid(alpha=0.3)",
    "    plt.tight_layout()",
    "    plt.savefig('fig_feasible_region.png', dpi=150)",
    "    print('图表已保存：fig_feasible_region.png')",
    "except ImportError:",
    "    print('未安装 matplotlib，跳过绘图（数值结果不受影响）。')",
]
_SOLUTION = "\n".join(_SOLUTION_LINES) + "\n"


def _paper(user_prompt: str) -> str:
    # 从论文阶段的提示词里取出真实求解输出，拼进草稿，保证数值一致。
    m = re.search(r"\[求解输出开始\]\n(.*?)\n\[求解输出结束\]", user_prompt, re.S)
    stdout = m.group(1).strip() if m else "（无求解输出）"
    charts_m = re.search(r"\[图表文件\]\n(.*?)\n", user_prompt, re.S)
    chart_line = charts_m.group(1).strip() if charts_m else ""
    chart_md = ""
    if chart_line and chart_line != "（无）":
        first = chart_line.splitlines()[0].strip()
        chart_md = (
            "\n![图1 可行域与最优生产计划](" + first + ")\n\n"
            "图1 全部可行生产计划（散点）与利润最优点（红星）。\n"
        )

    return MOCK_NOTICE + f"""
# 生产计划优化模型（草稿）

## 摘要
针对某工厂两种产品在设备工时与原材料双重约束下的日生产计划问题，
建立整数线性规划模型，以日总利润最大为目标，采用枚举法精确求解全部可行整点，
并对原材料供应量增加 10% 的情形做了灵敏度分析。
求解输出如下（数值由程序实际计算得到）：
{stdout}
结果表明，合理调配两种产品产量可在约束内实现利润最大化，
原材料供应增加能进一步释放产能、提升利润。

## 关键词
生产计划；整数线性规划；枚举法；灵敏度分析

## 问题重述
某工厂生产产品甲、乙两种产品，受设备工时、原材料供应与市场需求上限约束，
需确定日产量组合使利润最大（问题一），并分析原材料供应增加 10% 的影响（问题二）。

## 问题分析
目标与约束均为线性、产量为整数，属于整数线性规划。
变量只有两个、可行整点约两千个，枚举法可精确求解且便于验证，
故问题一、二均采用枚举，问题二只修改原材料约束右端项做对比。

## 模型假设
1. 单位利润、单位工时、单位原材料消耗恒定；
2. 产品在需求上限内全部售出，无库存与损耗；
3. 当日工时与原材料供应量确定。

## 符号说明
| 符号 | 含义 | 单位 |
|---|---|---|
| x | 产品甲日产量 | 件 |
| y | 产品乙日产量 | 件 |
| z | 日总利润 | 元 |

## 模型建立与求解
目标函数 max z = 40x + 30y，约束为 2x + y <= 100、x + 2y <= 90（问题二为 <= 99）、
x <= 40、y <= 50，x、y 为非负整数。枚举全部可行整点取利润最大者，程序输出如下：

```
{stdout}
```
{chart_md}
## 结果分析
最优计划同时用满或接近用满工时与原材料两类资源，说明两类资源都是瓶颈；
原材料增加 10% 后利润随之上升，表明在当前价格下扩大原材料供应是有利的，
管理层可据此评估增购原材料的成本收益。

## 模型评价与改进
优点：模型简洁、枚举求解精确、结论可解释。
局限：未考虑价格波动、需求不确定性与生产切换成本。
改进：可引入随机规划处理需求不确定性，或把变量规模扩大后改用分支定界法求解。

## 参考文献
[1] 姜启源, 谢金星, 叶俊. 数学模型[M]. 高等教育出版社, 2018.（占位，待补充真实文献）
"""


class MockLLM:
    """与 LLMClient 相同接口（chat 方法）的演示客户端。"""

    def chat(self, system: str, user: str) -> str:
        if "[阶段:题目分析]" in user:
            return _ANALYSIS
        if "[阶段:模型方案]" in user:
            return _MODEL_PLAN
        if "[阶段:代码求解]" in user or "[阶段:代码修复]" in user:
            return "```python\n" + _SOLUTION + "```\n"
        if "[阶段:论文草稿]" in user:
            return _paper(user)
        return MOCK_NOTICE + "（mock 模式：未识别的阶段）"
