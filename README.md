# audit-element-engine

三资监管凭证附件识别服务。

基于 FastAPI + Qwen(ModelScope OpenAI 兼容接口) 多模态模型，实现：

- 单张图片三层识别分类
- 单张图片审计要素提取
- 单张图片问题与建议生成
- 同一凭证单元的整凭证汇总识别与审计
- JSON 与 CSV 导出

当前分类结构为：

1. `Qwen` 多模态模型抽取视觉事实
2. 本地规则召回候选附件类型
3. `Qwen` 仅在候选集内做最终裁决

## 目录约定

- `凭证附件/`：输入目录，每个子文件夹代表一个完整凭证单元
- `参考规则数据/`：规则与提示词目录
- `outputs/`：处理输出目录

## 推荐使用方式

当前推荐直接走终端 CLI 跑批，不再依赖前端调试页。

优点：

- 终端实时显示 `tqdm` 图片进度和文件夹进度
- 每张图片开始/完成/失败会输出一条简洁日志
- `Ctrl+C` 中断后可按 `task_id` 续跑
- 结果仍然持续写入 `outputs/<task_id>/` 下的 `json/csv`
- CLI 与 FastAPI API 共用同一套 `TaskManager` 任务执行代码

## 环境准备

项目环境约定：

- 只使用根目录下的 `venv/`
- 依赖通过 `requirements.txt` 安装

1. 创建并激活 `venv`
2. 如 `venv` 尚未创建，可执行：`python -m venv venv`
3. 安装依赖：`venv\Scripts\python.exe -m pip install -r requirements.txt`
4. 复制 `.env.example` 为 `.env` 并填写模型配置

## 终端跑批

全量处理全部凭证文件夹：

```powershell
venv\Scripts\python.exe -m app.cli --all
```

只处理指定文件夹：

```powershell
venv\Scripts\python.exe -m app.cli --folder "记67"
```

一次处理多个指定文件夹：

```powershell
venv\Scripts\python.exe -m app.cli --folder "记67" --folder "记68"
```

按已有任务 `task_id` 续跑：

```powershell
venv\Scripts\python.exe -m app.cli --task-id 20260330_143636_all_7ad534af
```

先查看最近任务列表，再决定续跑哪个：

```powershell
venv\Scripts\python.exe -m app.cli --list-tasks
```

只看最近 10 个任务：

```powershell
venv\Scripts\python.exe -m app.cli --list-tasks --limit 10
```

直接续跑最近一个任务：

```powershell
venv\Scripts\python.exe -m app.cli --resume-latest
```

## 跑单张图片

当前 CLI 和 API 的处理单位都是“文件夹”，不是“单张图片直传”。

如果你要测试单张图片，推荐做法是：

1. 在 `凭证附件/` 下新建一个临时文件夹
2. 把待测试图片单独放进该文件夹
3. 用 `--folder` 只处理这个文件夹

示例：

```powershell
mkdir 凭证附件\单图测试
copy "F:\tmp\test.jpg" "凭证附件\单图测试\test.jpg"
venv\Scripts\python.exe -m app.cli --folder "单图测试"
```

如果图片已在当前项目目录内，也可以直接复制为别的名字：

```powershell
mkdir 凭证附件\单图测试
copy ".\somewhere\test.png" "凭证附件\单图测试\test.png"
venv\Scripts\python.exe -m app.cli --folder "单图测试"
```

支持的图片格式由 `ALLOWED_IMAGE_EXTENSIONS` 控制，当前默认支持：

- `.jpg`
- `.jpeg`
- `.png`
- `.bmp`
- `.webp`
- `.tif`
- `.tiff`

不支持 `pdf` 直接输入。

## 当前判断链路

当前系统不是“图片直接让模型自由分类”，而是分 5 个阶段执行：

1. 多模态视觉识别：先从图片中抽取尽可能客观的视觉事实
2. 本地规则召回：根据视觉结果与规则表，从本地 Excel 中召回候选附件类型
3. 候选内裁决：模型只能在候选列表中选最终附件类型
4. 要素提取：只从该类型对应的 `AI审计要素` 中提取字段和值
5. 问题生成：只围绕该类型对应的 `审计对应问题` 输出问题与建议

整凭证场景下，还会在单图结果之上再做一次“整凭证汇总”，输出：

- `primary_attachment_type`
- `attachment_type_distribution`
- `evidence_chain`
- 整凭证层级的要素与问题

这套链路的目标是：

- 先看图，再用规则收窄范围
- 避免模型直接自由发挥附件类型
- 让输出结果更可解释、更方便汇报

## 汇报展示口径

如果需要向领导、客户或协作方说明“系统怎么做判断”，可以直接使用下面这段：

> 系统先用多模态模型提取图片中的标题、金额、日期、主体名称、签字盖章等视觉事实；再结合本地规则表，召回若干最可能的附件类型候选；最后由模型仅在候选集中做裁决，并基于该附件类型对应的审计要素与问题模板，生成结构化结果。这样做的好处是，分类不是黑箱自由生成，而是带有规则约束和证据链，结果更稳、更可解释。

如果需要更短版本，可以用下面这段：

> 当前采用“视觉识别 + 本地规则召回 + 候选内裁决”的三层结构，先识别看到了什么，再限制模型只能在候选范围内判断附件类型，最后按该类型提取审计要素并生成问题建议。

## 提示词与判断依据来源

### 1. 视觉识别阶段

视觉识别阶段由两部分提示共同组成：

- 系统提示词文件：`参考规则数据/system1.txt`
- 代码里的用户提示：`app/pipeline.py`

当前这一步的目标是让模型尽可能抽取可见事实，例如：

- 图片标题
- 关键正文
- 金额
- 日期
- 主体名称
- 账号
- 印章
- 签名
- 摘要

其约束重点包括：

- 只陈述视觉可见事实
- 不判断签名真伪
- 不评估法律效力
- 不推测会计分录
- 未识别到的字段返回 `null` 或空数组

### 2. 分类裁决阶段

分类裁决阶段也由两部分组成：

- 分类原则提示词文件：`参考规则数据/system.txt`
- 代码里的受限分类提示：`app/pipeline.py`

其中最关键的约束不是“让模型自由猜”，而是：

- 必须结合候选规则清单分类
- 只能从候选规则清单中的附件类型里选一个结果
- 不允许输出候选之外的新类型

因此当前分类结果的判断依据主要来自三部分：

- 图片视觉识别结果
- Excel 规则表中的附件类型、描述、AI 审计要素、审计问题
- 本地规则召回分数

### 3. 本地规则召回依据

本地规则来自：

- `参考规则数据/副本凭证附件类型V1.2.xlsx`

代码会把每条规则中的以下信息一起用于召回：

- 附件类型
- 附件描述
- `AI审计要素`
- 类型别名

当前召回分数主要综合以下因素：

- 别名命中
- 类型片段命中
- 审计要素字段名命中
- 描述短语命中
- 内置提示关键词命中
- 文本 bigram 重叠度

这些逻辑在 `app/rules.py` 中实现。

### 4. 要素提取与问题生成阶段

要素提取和问题生成都不是全量开放生成，而是受分类结果绑定：

- 要素提取：只围绕该附件类型对应的 `AI审计要素`
- 问题生成：只围绕该附件类型对应的 `审计对应问题`

这样做的原因是：

- 输出字段范围可控
- 结果更接近审计口径
- 便于后续做汇总、导出和人工复核

## 可用于展示的关键提示词片段

下面这些片段适合放到汇报材料里，既能说明方法，又不会把全部工程细节铺得太散。

视觉识别阶段核心要求：

```text
请分析当前财务附件图片并按 JSON 输出。
请尽最大努力识别图片标题、关键正文、金额、日期、主体名称、账号、印章、签名、摘要等可见信息。
如果是银行回单、发票、合同、会议纪要、审批表等明显票据或文书，必须明确写出。
不要返回空对象。
```

分类裁决阶段核心约束：

```text
1. 只能从候选规则清单中的“附件类型”选择一个最终结果。
2. 不允许输出候选规则清单外的新类型。
3. 输出字段包括 attachment_type 和 classification_basis。
```

视觉分析系统提示词中的关键原则：

```text
零推断原则：只陈述视觉可见事实。
绝对客观：不要说“签名有效”，只说“检测到手写签名”。
未知即空：无法辨认时不要猜测。
格式纯净：最终输出必须是纯粹的 JSON 文本。
```

## 与接口对接时的图片要求

如果别人要通过当前系统给你送图，建议直接这样要求：

- 一个凭证单元对应一个文件夹
- 文件夹内放该凭证相关的全部图片
- 图片格式使用 `jpg/jpeg/png` 优先
- 也支持 `bmp/webp/tif/tiff`
- 当前不支持 `pdf`
- 当前接口不是上传图片流，而是传 `folder_name` 来处理服务器上的图片目录

## 续跑旧任务

推荐按下面顺序操作。

### 情况 1：你知道旧任务的 `task_id`

直接续跑：

```powershell
venv\Scripts\python.exe -m app.cli --task-id 20260330_143636_all_7ad534af
```

### 情况 2：你不知道 `task_id`

先列出最近任务：

```powershell
venv\Scripts\python.exe -m app.cli --list-tasks
```

终端会显示类似：

```text
20260330_143636_all_7ad534af | 状态=completed_with_errors | 图片=12/15 (失败3) | 文件夹=5/7 (失败2) | 更新时间=2026-03-30 15:11:52
```

然后复制对应 `task_id` 再续跑：

```powershell
venv\Scripts\python.exe -m app.cli --task-id 20260330_143636_all_7ad534af
```

### 情况 3：你就想直接接着最近一次任务跑

```powershell
venv\Scripts\python.exe -m app.cli --resume-latest
```

### 续跑时实际会发生什么

- 已完成的单张图片会自动跳过，不会重跑。
- 失败的单张图片会重试。
- 失败图片所在的文件夹会重新生成一次 `folder_summary.json` / `folder_summary.csv`。
- 没有失败图片且整凭证汇总已完成的文件夹，续跑时不会重跑，也不会重写其 `folder_summary`。
- 整个文件夹如果之前整凭证汇总失败，也会在当前文件夹单图处理结束后重新做整凭证汇总。
- 如果旧任务原来显示 `running`，但其实进程已经没了，CLI 会自动把它改回可续跑状态再继续。
- 如果旧任务已经 `completed`，再次续跑会很快结束，因为没有可重跑内容。
- 如果你在续跑过程中再次按 `Ctrl+C`，任务会再次保存为可续跑状态。

### 我建议你的实际用法

如果你是日常跑批，直接用下面两条就够了：

1. 先看最近任务

```powershell
venv\Scripts\python.exe -m app.cli --list-tasks
```

2. 续跑指定任务或最近任务

```powershell
venv\Scripts\python.exe -m app.cli --task-id <task_id>
```

或者：

```powershell
venv\Scripts\python.exe -m app.cli --resume-latest
```

运行时说明：

- 终端会显示两个进度条：
  - `图片进度`
  - `文件夹进度`
- 同时会输出少量关键日志：
  - `[文件夹开始]`
  - `[图片开始]`
  - `[图片完成]`
  - `[图片失败]`
  - `[文件夹完成]`
  - `[文件夹失败]`
- 详细模型重试与阶段日志写入 `outputs/<task_id>/task.log`
- 模型如果返回空响应、`<think>` 包裹内容或不可解析 JSON，会自动按重试策略再次请求
- 如果按 `Ctrl+C` 中断，任务会保存为可续跑状态，后续可用 `--task-id` 继续

## 如需 API 服务

如果你仍然需要 FastAPI 接口，再单独启动服务：

```powershell
venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## 本地调试展示页

如果你需要做单图调试或向领导演示单图识别过程，可单独启动本地调试展示页。

该展示页：

- 放在独立目录 `debug_ui/`
- 不并入主 FastAPI 服务
- 用于展示原图、视觉识别结果、签章补强结果、候选规则、最终分类、审计要素和审计问题

启动命令：

```powershell
venv\Scripts\python.exe -m uvicorn debug_ui.app:app --host 127.0.0.1 --port 8510
```

启动后在浏览器打开 `http://127.0.0.1:8510`，即可上传单张图片进行调试展示。

## 主要接口

- `GET /health`
- `POST /api/v1/process/folder`
- `POST /api/v1/process/all`
- `GET /api/v1/tasks`
- `GET /api/v1/tasks/{task_id}`
- `GET /api/v1/tasks/{task_id}/result`
- `POST /api/v1/tasks/{task_id}/resume`
- `POST /api/v1/tasks/{task_id}/cancel`

## 任务机制

- 启动接口立即返回 `task_id`，后台持续处理。
- 每处理完一张图片，都会立即落盘更新：
  - `task_state.json`
  - `single_images.json`
  - `single_images.csv`
- 每处理完一个凭证文件夹，都会落盘更新：
  - `folder_summary.json`
  - `folder_summary.csv`
- 支持中断后续跑：调用 `resume` 会跳过已完成图片，只继续未完成或失败项目。
- 支持取消：调用 `cancel` 会将任务标记为 `cancel_requested`，当前图片处理结束后停止。
- 状态文件保存在 `outputs/<task_id>/task_state.json`。

## 关键配置

- `VISION_API_KEY` / `VISION_BASE_URL` / `VISION_MODEL`
- `MINIMAX_API_KEY` / `MINIMAX_BASE_URL` / `MINIMAX_MODEL`
- `CLASSIFIER_MODEL_SOURCE` / `CLASSIFIER_MODEL_NAME`
- `EXTRACTOR_MODEL_SOURCE` / `EXTRACTOR_MODEL_NAME`
- `AUDIT_MODEL_SOURCE` / `AUDIT_MODEL_NAME`
- `FOLDER_MODEL_SOURCE` / `FOLDER_MODEL_NAME`
- `VISION_TEMPERATURE` / `MINIMAX_TEMPERATURE`
- `RULES_EXCEL_PATH`
- `CLASSIFICATION_PROMPT_PATH`
- `VISUAL_ANALYSIS_PROMPT_PATH`
- `RULE_RECALL_TOP_K`
- `RULE_RECALL_MIN_SCORE`
- `RULE_ALIAS_BONUS`
- `RULE_FRAGMENT_BONUS`
- `RULE_ELEMENT_BONUS`
- `RULE_BIGRAM_WEIGHT`
- `TASK_LOG_ENABLED`
- `MODEL_MAX_RETRIES`
- `MODEL_RETRY_BACKOFF_SECONDS`
- `SINGLE_IMAGE_TIMEOUT_SECONDS`

其中各阶段的 `*_MODEL_SOURCE` 可选：

- `minimax`：走 `MINIMAX_*` 配置
- `vision`：走 `VISION_*` 配置，也就是当前的 Qwen / ModelScope 配置

## 当前建议模型组合

- 多模态识别：`Qwen/Qwen3.5-35B-A3B`
- 单图分类：`MiniMax-M2.7`
- 要素提取：`MiniMax-M2.7`
- 单图审计问题：`MiniMax-M2.7`
- 整凭证汇总：`MiniMax-M2.7`

如果 `MINIMAX_API_KEY` 留空，文本阶段会自动回退到 Qwen。

## 推荐起跑配置

建议先用当前 `.env` 默认组合直接跑批：

- 多模态识别：Qwen
- 单图分类：MiniMax
- 要素提取：MiniMax
- 单图审计问题：MiniMax
- 整凭证汇总：MiniMax

这样能把最重的“看图”留给多模态模型，把其余文本阶段分流给 MiniMax，整体更稳，也更省多模态资源。

## API 跑批示例

```powershell
curl -X POST "http://127.0.0.1:8000/api/v1/process/all"
```

查看最近任务列表：

```powershell
curl "http://127.0.0.1:8000/api/v1/tasks?limit=20"
```

查看单个任务状态：

```powershell
curl "http://127.0.0.1:8000/api/v1/tasks/20260330_143636_all_7ad534af"
```

恢复指定任务：

```powershell
curl -X POST "http://127.0.0.1:8000/api/v1/tasks/20260330_143636_all_7ad534af/resume"
```

## 输出位置

每个任务会在 `outputs/<task_id>/` 下生成：

- `task_state.json`：任务状态与进度
- `task.log`：任务级执行日志，包含每张图开始/完成/失败、模型请求重试、整凭证汇总等事件
- `single_images.json`
- `single_images.csv`
- `folder_summary.json`
- `folder_summary.csv`

## 输出说明

每次任务会在 `outputs/<task_id>/` 生成：

- `single_images.json`
- `single_images.csv`
- `folder_summary.json`
- `folder_summary.csv`

所有记录均带来源字段，便于追溯图片与凭证单元。
