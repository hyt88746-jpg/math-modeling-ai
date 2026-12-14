# math-modeling-ai：数学建模 AI 自动化流水线

把一道数学建模题自动走完「题目分析 → 模型方案 → 代码求解 → 论文草稿」四步：
大模型读题、拆子问题、选模型、写求解代码并**真实运行**（报错会自动修复重试），
最后把算出的真实数值和图表写进一篇结构完整的论文草稿。

面向全国大学生数学建模竞赛（国赛 CUMCM）、美国大学生数学建模竞赛（美赛 MCM/ICM）
以及日常数学建模课程作业。产物全部落盘，每一步都可人工检查、修改、重跑。

> 还没有 API 密钥？先用 `--mock` 演示模式零配置跑通全流程，30 秒看清它产出什么。

## 流水线流程

```mermaid
flowchart LR
    A[题目文件<br/>.md / .txt] --> B[1. 题目分析<br/>拆子问题 · 整理数据]
    B --> C[2. 模型方案<br/>选方法 · 定变量与约束]
    C --> D[3. 代码求解<br/>生成 Python 并运行]
    D -->|运行报错| E[把 traceback 发回模型修复]
    E --> D
    D -->|运行成功| F[4. 论文草稿<br/>嵌入真实数值与图表]
    F --> G[paper.md + 全部中间产物]
```

## 功能列表

- **四阶段流水线**：题目分析、模型方案、代码求解、论文草稿，每阶段产物单独落盘
  （`analysis.md` / `model_plan.md` / `solution.py` / `paper.md`），可追溯、可干预。
- **代码真运行 + 自动修复**：生成的求解脚本在子进程中实际执行（超时 120 秒）；
  报错时把 traceback 发回大模型修复，默认最多重试 3 次（`--max-fix` 可调）。
- **数值不编造**：论文草稿中的结果数字来自求解脚本的真实 stdout，图表以相对路径引用
  生成的 PNG；求解失败时草稿会如实注明，而不是编一个结果。
- **标准论文结构**：摘要、关键词、问题重述、问题分析、模型假设、符号说明、
  模型建立与求解、结果分析、模型评价与改进、参考文献（占位）。
- **任意 OpenAI 兼容接口**：OpenAI、DeepSeek、通义千问、智谱等均可，
  改三个环境变量即可切换，不绑死一家服务商。
- **零配置演示模式**：`--mock` 用预置回复跑通全流程（含真实执行的求解脚本和绘图），
  无需密钥、无需网络，产物明确标注 MOCK。
- **轻依赖**：流水线本身只依赖 `requests`；生成的求解代码可使用
  numpy / scipy / pandas / matplotlib（可选安装，缺失时自动降级）。

## 安装

要求 Python 3.10+。

```bash
git clone https://github.com/hyt88746-jpg/math-modeling-ai.git
cd math-modeling-ai
pip install -r requirements.txt

# 可选：让生成的求解代码能用数值库和绘图（强烈推荐）
pip install numpy scipy pandas matplotlib
```

## 配置

通过环境变量配置大模型接口：

| 环境变量 | 必填 | 默认值 | 说明 |
|---|---|---|---|
| `MM_API_KEY` | 是（mock 模式除外） | 无 | API 密钥 |
| `MM_BASE_URL` | 否 | `https://api.openai.com/v1` | 接口地址，换服务商时改这里 |
| `MM_MODEL` | 否 | `gpt-4o-mini` | 模型名 |

### 示例：使用 DeepSeek（国内可直连、价格低）

```bash
export MM_API_KEY="你的 DeepSeek 密钥"
export MM_BASE_URL="https://api.deepseek.com"
export MM_MODEL="deepseek-chat"
```

### 示例：使用 OpenAI

```bash
export MM_API_KEY="你的 OpenAI 密钥"
# MM_BASE_URL 与 MM_MODEL 用默认值即可
```

Windows PowerShell 把 `export X="..."` 换成 `$env:X="..."`。
密钥只从环境变量读取，不要把密钥写进代码或提交到仓库。

## 使用方法

先把题目写成一个 `.md` 或 `.txt` 文件（题目原文 + 数据表直接贴进去即可），然后：

```bash
# 正式运行（调用大模型）
python -m mmai run my_problem.md

# 指定输出目录
python -m mmai run my_problem.md --out runs/my-first-try

# 演示模式（无密钥，先看流程和产物长什么样）
python -m mmai run examples/example_problem.md --mock

# 求解代码自动修复次数（默认 3）
python -m mmai run my_problem.md --max-fix 5
```

不指定 `--out` 时，产物写到 `runs/<时间戳>/`。

## 输出目录结构

```
runs/20261214-145320/
├── problem.md               # 输入题目（原样保存）
├── analysis.md              # 阶段 1：题目分析（子问题、数据、难点）
├── model_plan.md            # 阶段 2：模型方案（方法、变量、约束、算法）
├── solution.py              # 阶段 3：生成的求解脚本（最终版）
├── solve_stdout.txt         # 求解运行输出日志（含每次尝试）
├── solve_stderr.txt         # 求解报错日志（含每次尝试）
├── fig_*.png                # 求解生成的图表（如有）
└── paper.md                 # 阶段 4：论文草稿（嵌入真实数值与图表）
```

## 示例运行

仓库自带一道生产计划优化例题（`examples/example_problem.md`），
演示模式运行结果（真实输出节选）：

```bash
$ python -m mmai run examples/example_problem.md --mock
演示模式（--mock）：使用预置回复，不调用真实大模型。
[1/4] 题目分析中……
      ✓ 已保存 analysis.md
[2/4] 设计模型方案中……
      ✓ 已保存 model_plan.md
[3/4] 生成求解代码并运行中……
      ✓ 求解成功（第 1 次运行），已保存 solution.py 与运行日志
      ✓ 生成图表：fig_feasible_region.png
[4/4] 撰写论文草稿中……
      ✓ 已保存 paper.md
```

求解脚本算出的结果（枚举法精确求解整数线性规划）：

```
问题一：最优生产计划 产品甲 37 件/日，产品乙 26 件/日，最大日利润 2260 元
问题二：原材料增加 10% 后，产品甲 34 件/日，产品乙 32 件/日，
        最大日利润 2320 元，利润增加 60 元（增幅 2.65%）
```

同时生成可行域散点图 `fig_feasible_region.png`，并被 `paper.md` 引用。

运行测试（无密钥、无网络）：

```bash
python tests/test_mock_e2e.py
# 或
pytest tests/
```

## 路线图

- [ ] 多模型方案对比：同一子问题生成 2~3 种建模方案并比较优劣
- [ ] 数据文件输入：支持附件 CSV / Excel，题目与数据分离
- [ ] LaTeX 导出：论文草稿一键转国赛 / 美赛常用 LaTeX 模板
- [ ] 美赛英文模式：英文提示词 + MCM 论文结构
- [ ] 模型检验阶段：自动做灵敏度分析与结果合理性检查
- [ ] 交互式修订：对任一阶段产物提修改意见，只重跑后续阶段
- [ ] 图表美化：统一绘图风格、中文字体自动适配

欢迎提 Issue 和 PR，尤其欢迎补充真实题目案例（请勿包含未公开的竞赛原题）。

## 免责声明

- 本项目生成的是**论文草稿**，模型选择、数值结果与文字表述都必须由使用者人工核验后才能使用；
  大模型可能选错方法、算错数值或写出看似合理实则错误的内容。
- 在数学建模竞赛中使用 AI 工具，**必须遵守赛事关于 AI 工具使用的规定**，
  并按要求在论文中披露 AI 工具的使用情况；违规使用的后果由使用者自行承担。
- 本项目与任何竞赛主办方无关，不提供代写、代赛服务；定位是学习与辅助工具。

## 许可证

[MIT](LICENSE)
