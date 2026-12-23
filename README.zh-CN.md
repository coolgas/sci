# sci · 以 Jupyter 笔记本为核心的科研工作流

[English](README.md) · **简体中文**

`sci` 根据一个科研问题创建 Jupyter 项目，支持 [OpenCode](https://opencode.ai/docs/)
和 [Codex](https://developers.openai.com/codex/)。
你和智能体讨论物理机制、推导公式、审阅**研究计划笔记本**，
再决定开展哪些计算。智能体负责实现算法、验证结果，并把公式、图表和科学解释
整理成**结果笔记本**。

## 安装

需要 Git、[uv](https://docs.astral.sh/uv/getting-started/installation/)、
Python 3.11 或更高版本，以及已配置好模型的 OpenCode V2 或本地 Codex。
默认的绘图流程需要可用的 LaTeX 环境。阅读已保存的笔记本可以使用 JupyterLab、VS Code
等支持 Jupyter 的工具。

```sh
uv tool install --python 3.11 'git+https://github.com/coolgas/sci.git'
sci init --help
```

如果终端提示找不到 `sci`，请运行 `uv tool update-shell`，然后重新打开终端。
安装时需要有权访问此 GitHub 仓库。

## 创建项目

进入准备存放科研项目的目录，运行：

```sh
sci init -n spin-glasses -d "原子位置无序会如何影响里德堡原子阵列中的有序行为？"
```

这条命令会在**当前目录下**新建 `./spin-glasses/`，把研究问题写入
`.research/project.md`，初始化 Git 和项目独立的 Python 环境，默认打开
OpenCode。已有目录不会被覆盖。首次初始化可能需要下载依赖包。智能体
沿用你已有的模型、计费和权限设置。初始化过程不会提交科研计算任务。

| 选项 | 用途 |
| --- | --- |
| `-n`、`--name` | 指定新建文件夹的名称。省略时，`sci` 会根据项目描述生成名称。 |
| `-d`、`--description` | 描述研究问题。也可以直接传入一段带引号的文字，或在出现提示后输入。 |
| `--agent` | 选择 `opencode`（默认）或 `codex`。 |
| `--no-open` | 只创建项目，暂时不启动智能体。 |
| `--no-sync` | 暂缓安装 Python 依赖。开始分析前，请在项目目录中运行 `uv sync`。 |

**日常使用只需记住 `sci init`。** 刚创建的项目中，笔记本目录是空的。
接下来，你可以直接和智能体对话：

| 阶段 | 对话示例 |
| --- | --- |
| 讨论 | “用什么观测量可以区分有限尺寸效应和真正的相变？” |
| 制订计划 | “把推导整理成计划笔记本，先设计一个能在本地完成的小规模基准测试，写清楚收敛判据。” |
| 审阅 | “保持边界条件不变。请修改计划，让我看一下这次具体要算哪些参数。” |
| 解读结果 | “曲线的交点会不会是采样误差造成的？请把不确定性标出来。” |

以后继续研究时，在所选的智能体中重新打开项目目录即可。智能体会读取笔记本和
`.research/` 中的记录。即使更换模型或新建会话，也可以从已有记录继续讨论。
新会话能恢复的内容取决于项目里实际保存了什么。

### 使用 Codex 创建项目

```sh
sci init --agent codex -n spin-chain -d "自旋链长度如何影响激发能隙？"
```

这条命令会在新目录中启动交互式 Codex CLI。使用桌面应用时，请加上 `--no-open`，
再将新目录作为项目根目录打开。Codex 会读取 `AGENTS.md`，并从 `.agents/skills/`
发现六项[项目技能](https://developers.openai.com/codex/skills/)。

请只使用可信项目，并确认 Codex 能通过 `PATH` 找到 `sci`。在 CLI 中运行
`/hooks`，或在桌面应用中打开 **Settings → Hooks**，审阅并信任
`.codex/hooks.json` 中的[钩子](https://developers.openai.com/codex/hooks/)。
启用后请重启会话，输入 `$sci-discuss` 开始讨论。若钩子缺失、停用或运行失败，请暂停计算。

## 升级已有项目（可选）

安装新版 `sci` 后，已有项目会保持原样。要从 GitHub 安装带升级功能的版本，
请运行 `uv tool install --reinstall --python 3.11 'git+https://github.com/coolgas/sci.git'`。
每个项目都可以单独决定是否升级。在终端进入**项目根目录**，先预览改动：

```sh
sci upgrade
sci upgrade --diff
```

这两条命令都只读。想保留现状，到这里就可以停下。决定升级时，请先保存打开的文件，
暂停编辑和智能体操作，然后运行：

```sh
sci upgrade --apply
```

升级会自动识别项目已配置的智能体。要给 OpenCode 项目增加 Codex 支持，请在项目根目录
运行 `sci upgrade --agent codex --diff` 预览，核对后再运行
`sci upgrade --agent codex --apply`。`--agent codex` 也可与 `--adopt` 一起使用。

对于**原来没有用 `sci` 创建的研究文件夹**，需要明确选择接入：

```sh
sci upgrade ./existing-study --adopt -d "无序会如何影响有序行为？"
```

检查预览后，在同一条命令末尾加上 `--apply` 再运行。如果已有 `.research/project.md`，
请省略 `-d`。接入过程会在原目录补齐项目结构，不会移动文件、初始化 Git、安装依赖或
启动计算。OpenCode 会自动加载项目插件，请只在可信目录中操作。

- `CREATE` 和 `MKDIR` 表示补齐文件和目录。`UPDATE` 只会替换与已知旧版 `sci`
  模板逐字节一致的文件。`--diff` 可查看新版模板以及它与本地自定义内容的差异。
- `REVIEW` 表示需要人工核对（退出码 `2`）。使用 `--apply` 时，其他安全改动仍会生效。
  本地定制过的文件和已有 YAML 都会保留。开始计算前，请检查插件改动并合并所需的依赖。
- 升级保留原始笔记本、源码、数据和已有研究记录。能够准确还原的缺失 YAML 会自动补齐。
  没有计算规格的旧版记录会标记为 `legacy`。请让智能体补全旧计划的计算规格并同步，
  然后重新审阅。历史结果仍指向原始版本。无法识别的笔记本会列出，供人工处理。
- 写入前，`sci` 会将即将替换的文件备份到终端显示的
  `.sci-backups/upgrade-…/before/`，并在 `changes.json` 中记录变更清单。
  出错时会尝试回滚。如需手动恢复，请先核对当前文件与清单中的摘要，再还原原件或
  移除新增文件。此处只备份本次升级涉及的内容，请继续做好常规科研数据备份。

升级后请运行 `sci check`，核对待处理的项目。使用 OpenCode 时请运行 `/reload`，
使用 Codex 时请[审阅钩子并重启会话](#使用-codex-创建项目)。启动计算前需要重新授权。

## 计算前的审阅与授权

1. 阅读计划笔记本及其中的 **Execution specification（计算规格）** 表。
   智能体根据同一组结构化字段生成这张表和 `jobs/` 下对应的 YAML 文件。
   小规模试算、数值诊断和执行结果笔记本同样需要事先授权。
2. OpenCode 调用 `sci_review_plan`，Codex 则在项目根目录运行 `sci review TOPIC`，
   无需启动内核。随后，**计划笔记本标题下方**和对话中会显示
   同一条 `Approve XXXXXXXX`。对话中还会列出计算内容、资源限制和执行位置：
   `local` 表示仅限本地，`local+remote` 表示包括远程计算。如果笔记本已经打开，
   请先妥善保留尚未保存的编辑，再从磁盘重新加载。对计划有疑问时，可以继续要求修改。
3. 如果你同意笔记本和 YAML 中的方案，并授权执行所列任务，请在本次会话中
   **单独发送**本次显示的完整回复，例如 `Approve 8a2f603e`。请使用实际显示的
   验证码，保留英文 `Approve`。仅回复“可以”，或运行 `sci align`，都不会解锁计算。
4. 发送 `Pause jobs` 可以暂停启动新任务。已经运行的任务不受影响。
   修改计划笔记本或 YAML、重新发起审阅、新建会话、恢复 Codex 会话或
   重新加载 OpenCode 插件后，都需要再次授权。
   笔记本显示最近一次生成的验证码，只有发起本次审阅的会话在等待授权时才会接受它。

> **与同事共享项目时：** 同事可以直接阅读已保存图表的结果笔记本，无需重新计算。
> 新会话需要单独授权。分享前请检查笔记本输出、`.research/`、`jobs/` 和数据文件
> 中是否含有保密信息。每份 YAML 也包含相应笔记本的 Markdown 正文。

<details>
<summary>授权机制检查什么？有哪些限制？</summary>

OpenCode V2 插件 `sci-approval` 在内存中为每个会话保留一份授权。在收到授权
以及后续判断相关操作的权限时，插件会检查计划笔记本和 YAML 两个文件的完整
SHA-256 摘要及文件版本。锁定期间，插件会拦截一般的 Shell 命令、Code Mode、
子智能体及其他未识别的操作。仍可讨论、编辑研究文档、查阅资料，以及运行
`sci plan TOPIC`、`sci sync notebooks/PATH.ipynb` 和 `sci check`。
授权前，智能体通过文件编辑工具撰写 Markdown 单元格。插件会保留已有的更严格的
权限限制。若插件不可用，工作流要求智能体停止执行计算。

Codex 在 `SessionStart`、`UserPromptSubmit`、`PreToolUse` 和 `SessionEnd`
事件中运行 `sci codex-hook`，会话状态保存在本地仓库之外。钩子会处理授权和暂停回复，
在调用受支持的工具前核对已审阅的文件，并在未授权时将命令限制在准备工作范围内。
Codex 提供的 `CODEX_THREAD_ID` 用于将 `sci review` 与当前会话关联。

两种授权机制都无法提供沙箱隔离。它们无法确认使用者是否实际阅读了计划，
也无法验证任意 API 客户端的身份、管控外部终端，或检查已获准运行的代码间接启动的
所有任务。仅限本地的授权会拦截常见远程命令，具体计算范围、目标机器和资源限制
仍需智能体遵守。请把关键计算条件写入计划本身。通过链接引用的外部文件不在摘要
覆盖范围内。

</details>

## 项目结构与研究记录

笔记本是供研究者阅读的科学记录。同一研究问题的代码、数据依据和智能体笔记
使用相同的主题路径。以 `kagome/ancilla` 为例：

```text
notebooks/kagome/ancilla_plan.ipynb      研究问题、数学推导与计算计划
notebooks/kagome/ancilla_results.ipynb   研究结论与已执行的图表
jobs/kagome/ancilla_plan.yaml            机器可读的科学定义与计算范围
jobs/kagome/ancilla_results.yaml         实际参数、验证结果、证据与结论
src/kagome/ancilla/                      可导入的 Python 源码
data/         figures/         papers/   数据、导出的图表与参考文献
.research/                               研究问题、符号约定、决策与当前进展
.research/kagome/ancilla/                主题笔记、历史记录与计划版本
.opencode/                               OpenCode 技能和插件
.agents/skills/                          Codex 技能
.codex/hooks.json                        Codex 授权与记录更新提醒
AGENTS.md                                项目工作规范
```

计划笔记本从科学问题出发，由基本方程推导出可检验的预测。结果笔记本先给出主要发现，
再解释如何从测量数据得到图中的物理量及其不确定性。两种模板各提供三个可调整的章节。
审阅时有一条简单的标准：**隐藏代码后，读者是否仍能完整理解和核查推导？**
必要的数学步骤应当保留；重复说明可以精简，常规实现细节放在 `src/` 中。

每当研究取得实质进展，智能体都会更新 `.research/`，记录关键决策、证据、
未解决的问题和下一步。本地钩子会检查文件修改时间，在笔记可能过时时提醒智能体。
提醒功能不会读取聊天记录、启动计算任务或额外调用模型。仅在对话中提到的决定
仍有可能遗漏。

## 笔记本与 YAML 如何保持一致

每份笔记本在 `jobs/` 中都有一份机器可读的对应文件。两者使用相同的相对路径和
文件名，仅扩展名不同。一份研究计划可以对应多份结果笔记本。以下命令由智能体代为执行。

<details>
<summary>智能体命令、计算规格示例与一致性检查</summary>

`sci plan TOPIC` 和 `sci results TOPIC [--plan PARENT]` 会同时创建笔记本和 YAML 草稿。
智能体编辑笔记本正文和 `metadata.sci.spec`，然后对计划笔记本运行
`sci sync notebooks/<topic>_plan.ipynb`，对结果笔记本则传入对应的结果文件路径。
同步会生成 YAML 和计划中的计算规格表，无需启动 Jupyter 内核。对
`notebooks/overview.ipynb` 使用相同命令可以同步研究概览。

如果 YAML 曾被单独修改，同步会中止。请保留修改过的文件，将改动核对并整理到
笔记本中，再将独立副本另存到其他位置。请勿手动修改自动生成的规格表、摘要或验证码。

YAML 包含笔记本的 Markdown 正文和结构化字段。例如：

```yaml
spec:
  objective: "检验小尺寸系统的精确结果"
  model: {"lattice": "square", "boundary": "periodic"}
  method: {"solver": "exact diagonalization"}
  parameters: {"L": [2, 4], "samples": 100}
  observables: {"energy": "每个格点的基态能量"}
  constraints: ["不做截断"]
  validation: {"residual": {"max": 1.0e-10}}
  deliverables: {"scan": "每格点基态能量随场强变化的曲线"}
  execution: {"target": "local", "scope": "仅进行小尺寸系统的基准测试"}
```

审阅请求会原样使用 `target` 和 `scope`。授权后，
`sci align TOPIC --scope "..."` 会将科学正文和 YAML 以同一个版本号归档至
`.research/<topic>/plans/`。验证码不计入科学版本号。当前会话的授权则覆盖
完整的两个文件。已有的历史版本不能代替本次授权。

科研技能要求实现代码通过 `yaml.safe_load` 读取已审阅的 `spec`，并在提交计算前
将目标机器上的 YAML 与归档版本逐字节核对。结果记录包括 `actual` 中的实际模型、
方法、参数和观测量，具名验证项的 `passed` 与 `evidence`，已完成的研究目标、
图表所用的代码与数据来源、不确定性、主要发现以及与计划的偏差。

`sci check` 按该次研究对应的归档版本核对结果，包括数值判据中的 `min` 和 `max`。
每份结果都需要记录完整的计算设置和验证项。多份结果可分别完成不同的研究目标。
产生结果后，工具会检查这些目标是否都已覆盖。

`sci check` 也会检查过时的进展记录、格式错误的笔记本、缺失的版本、未完成的草稿、
未执行的代码单元格、执行错误以及缺失的内嵌图像。这些检查依赖已记录的证据，
无法证明任意代码确实使用了所列输入、数学推导与实现完全等价，或发现所有文件删除。

</details>

## 常见问题与开发

- **环境安装失败：** 项目文件和讨论仍可使用。请在开始分析前进入项目目录，
  重新运行 `uv sync`。
- 若**无法发起审阅**，请检查 OpenCode V2 项目插件或 [Codex 钩子设置](#使用-codex-创建项目)。
  请让 Codex 在当前会话中运行 `sci review`。授权功能恢复前，请暂停启动计算任务。
- **已有项目：** 在项目根目录运行 `sci upgrade` 可以预览缺失的组件和本地差异。
  该命令不会向上搜索父目录。

如需参与开发，请克隆源码。插件测试需要 Node.js 22 或更高版本。下面的命令适用于
POSIX Shell，并假定当前环境尚未安装 `sci`。

```sh
git clone https://github.com/coolgas/sci.git
cd sci
uv tool install --python 3.11 .
uv run python -m unittest discover -s tests
node tests/test_hook.mjs
node tests/test_approval.mjs
python3 tests/smoke.py "$(mktemp -d)"
```

最后一项测试会调用已安装的 `sci`，在临时项目中启动 Jupyter 内核，并保留
生成的笔记本和图表以供检查。
