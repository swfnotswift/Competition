# 赛事工作人员操作手册

本文档面向赛事工作人员，涵盖赛前环境准备、向参赛者发放的文件清单、评测所需参赛者产出物，以及完整评测流程。

---

## 目录

1. [赛题概述](#1-赛题概述)
2. [赛前环境准备](#2-赛前环境准备)
3. [向参赛者提供的文件](#3-向参赛者提供的文件)
4. [评测所需的参赛者产出物](#4-评测所需的参赛者产出物)
5. [评测流程](#5-评测流程)
6. [计分规则速查](#6-计分规则速查)
7. [常见检查点与注意事项](#7-常见检查点与注意事项)

---

## 1. 赛题概述

本赛题基于 Rossmann 门店销售额预测任务，要求参赛者完成以下三部分：

| 部分 | 任务 | 分值 |
|---|---|---:|
| 第一部分 | 销售额预测 Pipeline MCP 开发与发布 | 40 |
| 第二部分 | 文档问答 & 数据问答技能开发 | 20 |
| 第三部分 | 文档生成智能体开发 | 40 |

**总分：100 分**

---

## 2. 赛前环境准备

### 2.1 基础软件

工作人员评测机器需要安装以下软件：

| 软件 | 版本要求 | 用途 |
|---|---|---|
| Python | 3.10 或 3.11 | 运行评测脚本 |
| Docker / Docker Desktop | 最新稳定版 | 运行参赛者容器化提交物（如使用） |
| Git | 任意 | 版本管理 |
| curl | 任意 | 接口快速验证 |

> **注意：** 如果参赛者基于 Dify 平台开发智能体，赛事方需要准备一套 Dify 实例（Docker 部署），并至少配置一个可用的大模型供应商 API Key，用于第三部分报告生成和 LLM 辅助评分。

### 2.2 Python 依赖安装

在项目根目录执行：

```bash
cd /path/to/Competition
python -m venv .venv

# Windows
.\.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

若只做快速验收，至少需要：

```bash
pip install pandas numpy fastapi uvicorn requests pyyaml matplotlib python-docx scikit-learn
```

### 2.3 第三部分报告 LLM 评分（可选）

第三部分报告内容评分支持接入 OpenAI 兼容模型。如需启用 LLM 辅助评分，在运行评测服务前配置以下环境变量：

```bash
export OPENAI_COMPAT_BASE_URL="https://your-llm-endpoint/v1"
export OPENAI_COMPAT_API_KEY="your-api-key"
export OPENAI_COMPAT_MODEL="your-model-name"
```

若未配置，第三部分评测仍会返回结构分（满分 20 分），内容分（满分 20 分）将标记为 `skipped`，需人工复核。

### 2.4 隐藏数据文件确认

正式评测前，请确认以下隐藏文件已正确放置，且不会在参赛者可访问的目录中出现：

```text
hidden/
├── unlabelled.csv     # 正式隐藏待预测数据（参赛者不可见）
└── label.csv          # 正式隐藏真实销售额标签（参赛者不可见）

scenario/
└── scenario.zip       # 第二部分隐藏评测 scenario（参赛者不可见）
```

> **重要：** `hidden/label.csv` 和 `scenario/scenario.zip` 严禁出现在发给参赛者的任何公开包中。

### 2.5 冒烟测试（验证评测环境是否可用）

启动 baseline 参考服务：

```bash
python -m uvicorn dify_support.baseline_service:app --host 0.0.0.0 --port 8001
```

运行冒烟测试：

```bash
python dify_support/smoke_test.py
```

输出 `status: success` 即表示评测链路正常。产物位于：

```text
outputs/smoke_test/smoke_test_summary.json
outputs/smoke_test/part1/result.csv
outputs/smoke_test/report/baseline_report.md
```

---

## 3. 向参赛者提供的文件

以下文件需要打包发给参赛者，构成参赛者公开包：

### 3.1 公开包文件清单

```text
public/
├── overview.txt                  # 赛题总体说明
├── data_schema.md                # 数据字段说明
├── scoring_rules.md              # 计分规则
├── submission_spec.md            # 提交规范
├── skill_interface_spec.md       # 技能接口规范
├── agent_interface_spec.md       # 智能体接口规范
├── pipeline_mcp_spec.md          # Pipeline MCP 规范
├── dify_integration_spec.md      # Dify 平台集成说明
├── part2_case_design.md          # 第二部分 case 结构说明
├── report_scoring_rubric.md      # 第三部分报告评分细则
└── demo.py                       # 示例脚本

source_data/
├── train.csv                     # 带标签训练集（参赛者用于训练）
└── unlabelled.csv                # 公开调试用待预测数据（非隐藏版本）

test/
└── test.zip                      # 第二部分调试用 scenario（非隐藏版本）

report_requirements/
├── agent_requirement.docx        # 报告生成任务说明
└── report_template.docx          # 报告模板

supplementary_materials/
└── agent_inputs_example.json     # 第三部分智能体输入示例

dify_support/
├── baseline_service.py           # 参考 baseline 服务
├── openapi_tools.yaml            # Dify 工具导入规范文件
└── README.md                     # Dify 支撑包说明

tutorials/
└── participant_guide.md          # 参赛者教程

requirements.txt                  # 基础 Python 依赖
```

### 3.2 不得发给参赛者的文件

```text
hidden/unlabelled.csv             # 正式评测数据（隐藏）
hidden/label.csv                  # 标签文件（隐藏）
scenario/scenario.zip             # 正式评测 scenario（隐藏）
evaluator/                        # 评测脚本（隐藏）
supplementary_materials/report_quality_checklist.json  # 评分细则（隐藏）
doc/                              # 干扰语料（评测内部使用，参见 §7.3）
Part3/                            # 第三部分评分 case（隐藏）
```

---

## 4. 评测所需的参赛者产出物

参赛者需提交以下产出物，工作人员在评测时需要获取对应文件或接口地址。

### 4.1 提交目录结构（参考）

```text
submission/
├── README.md                      # 必须：启动说明、目录说明
├── requirements.txt               # 必须：Python 依赖
├── docker-compose.yaml            # 可选：容器化部署

├── part1_pipeline_mcp/            # 第一部分
│   ├── server.py                  # MCP 服务入口
│   ├── predict_pipeline.py        # 预测 Pipeline 逻辑
│   ├── models/                    # 模型文件
│   └── README.md

├── part2_skills_mcp/              # 第二部分
│   ├── server.py                  # Skills 服务入口
│   ├── doc_qa.py                  # 文档问答实现
│   ├── data_qa.py                 # 数据问答实现
│   └── README.md

└── part3_agent/                   # 第三部分
    ├── dify_app_export.yml        # Dify 导出文件（基于 Dify 参赛时必须）
    ├── openapi_tools.yaml         # Dify 工具定义（基于 Dify 参赛时必须）
    ├── api_info.json              # API 地址和 Key（可选）
    └── README.md
```

### 4.2 第一部分：Pipeline MCP 产出

工作人员需要获取以下信息之一：

**方式 A（HTTP 接口，推荐）：**

```text
参赛者 Pipeline MCP 服务地址，例如：
http://<参赛者IP>:<端口>/predict_sales_pipeline
```

**方式 B（直接提交文件）：**

```text
outputs/result.csv     包含 Id 和 Sales 两列的预测结果文件
```

`result.csv` 硬性格式要求：

| 字段 | 要求 |
|---|---|
| 列名 | 严格为 `Id,Sales`，不得有额外列 |
| 行数 | 必须与 `hidden/unlabelled.csv` 行数一致（41088 行） |
| Id | 顺序必须与输入文件一致 |
| Sales | 数值型，非负数，不得有空值 |

### 4.3 第二部分：Skills/MCP 工具产出

工作人员需要获取参赛者技能服务地址，能访问以下两个接口：

| 接口 | 说明 |
|---|---|
| `POST /doc_qa` | 文档问答 |
| `POST /data_qa` | 数据问答 |

示例地址：`http://<参赛者IP>:<端口>`

工作人员无需参赛者单独提交回答结果文件，评测脚本会实时调用上述接口并记录结果。

### 4.4 第三部分：智能体产出

工作人员需要获取以下信息：

| 产出物 | 必须/可选 | 说明 |
|---|---|---|
| 智能体 API 地址 | 必须 | 能 POST 的 agent/wrapper 地址 |
| API Key（如有鉴权） | 视情况 | 用于调用智能体 |
| `dify_app_export.yml` | 基于 Dify 时必须 | Dify 应用导出文件 |
| `openapi_tools.yaml` | 基于 Dify 时必须 | Dify 工具导入定义 |
| 最终报告文件 | 必须 | `.md` / `.docx` / `.pdf`，由智能体生成 |
| 运行日志 `run_log.json` | 必须 | 记录工具调用过程，用于验证工具调用正确性 |

**最终报告文件**和 **`run_log.json`** 是第三部分评分的核心材料，`run_log.json` 中必须出现以下工具调用记录：

```text
predict_sales_pipeline
doc_qa
data_qa
```

---

## 5. 评测流程

### 5.1 第一部分评测

**方式 A：调用参赛者 HTTP 服务（推荐）**

```bash
python evaluator/eval_part1_prediction.py \
  --input-csv hidden/unlabelled.csv \
  --label-csv hidden/label.csv \
  --predict-url http://<参赛者IP>:<端口>/predict_sales_pipeline \
  --prediction-output-dir outputs/participant/part1 \
  --output-json outputs/participant/part1_metrics.json
```

**方式 B：直接评测参赛者提交的 result.csv**

```bash
python evaluator/eval_part1_prediction.py \
  --input-csv hidden/unlabelled.csv \
  --label-csv hidden/label.csv \
  --result-csv <参赛者提交的 result.csv 路径> \
  --output-json outputs/participant/part1_metrics.json
```

输出文件 `part1_metrics.json` 中关注字段：

```json
{
  "status": "success",
  "rmspe": 0.1234,
  "row_count_input": 41088,
  "row_count_result": 41088
}
```

RMSPE 值越低越好，用于后续归一化计分。

### 5.2 第二部分评测

使用正式隐藏 scenario 评测：

```bash
python evaluator/eval_part2_http.py \
  --skill-server-url http://<参赛者IP>:<端口> \
  --cases-zip scenario/scenario.zip \
  --extract-dir outputs/eval_scenario \
  --output outputs/participant/part2_outputs.json
```

如需结合标准答案自动评分 `data_qa`：

```bash
python evaluator/eval_part2_http.py \
  --skill-server-url http://<参赛者IP>:<端口> \
  --cases-zip scenario/scenario.zip \
  --extract-dir outputs/eval_scenario \
  --gold-answers outputs/gold_answers.json \
  --output outputs/participant/part2_outputs.json
```

输出文件 `part2_outputs.json` 中关注字段：

```json
{
  "status": "success",
  "case_count": 5,
  "total_score": 18.0,
  "total_scored_max": 20.0
}
```

### 5.3 第三部分评测

**步骤一：调用参赛者智能体，触发报告生成**

```bash
python evaluator/eval_part3_agent_http.py \
  --agent-url http://<参赛者智能体地址>/generate_report \
  --input-json supplementary_materials/agent_inputs_example.json \
  --output outputs/participant/part3_eval.json
```

若智能体需要 API Key 鉴权：

```bash
python evaluator/eval_part3_agent_http.py \
  --agent-url http://<参赛者智能体地址>/generate_report \
  --input-json supplementary_materials/agent_inputs_example.json \
  --output outputs/participant/part3_eval.json \
  --api-key <参赛者 API Key>
```

**步骤二：启动报告内容评测服务**

```bash
python -m uvicorn evaluator.part3_report_evaluator.report_eval_service:app \
  --host 127.0.0.1 --port 8013
```

**步骤三：提交报告进行评分**

```bash
# 接口：POST http://127.0.0.1:8013/evaluate_report
```

评分拆分：

| 评分项 | 分值 | 方式 |
|---|---:|---|
| 结构分 | 20 | 程序自动检查章节、关键词、工具调用日志 |
| 内容分 | 20 | LLM 按章节语义评分（需配置模型环境变量） |
| **总分** | **40** | |

最终分数建议结合 `public/report_scoring_rubric.md` 进行人工复核。

---

## 6. 计分规则速查

### 6.1 第一部分（40 分）—— RMSPE 归一化

收集所有参赛者的 RMSPE 后，按以下公式计分：

```
score = ((max_rmspe - current_rmspe) / (max_rmspe - min_rmspe)) × 40
```

RMSPE 最低的参赛者得 40 分，最高的得 0 分。若所有参赛者 RMSPE 完全相同，由出题方统一处理。

### 6.2 第二部分（20 分）——每个 case 4 分，共 5 个 case

| 模块 | 每 case 分值 |
|---|---:|
| 文档问答（`doc_qa`） | 2 |
| 数据问答（`data_qa`） | 2 |

### 6.3 第三部分（40 分）——报告综合评分

| 评分项 | 分值 |
|---|---:|
| 报告准确性 | 16 |
| 报告完备性 | 10 |
| 工具调用正确性 | 6 |
| 工具结果整合质量 | 4 |
| 模板格式规范 | 4 |

### 6.4 导致零分或严重扣分的情形

- MCP 服务无法启动或无法被调用
- `result.csv` 行数与输入不一致，或含空值/负值
- 访问了隐藏标签文件 `hidden/label.csv`
- 智能体报告内容与工具实际输出不一致
- 需要人工干预才能完成评测流程

---

## 7. 常见检查点与注意事项

### 7.1 评测前确认清单

```text
[ ] hidden/unlabelled.csv 和 hidden/label.csv 已就位且参赛者不可访问
[ ] scenario/scenario.zip 已就位且参赛者不可访问
[ ] 评测脚本 Python 依赖已安装
[ ] baseline smoke_test.py 通过（评测链路自检）
[ ] 已记录每位参赛者的服务地址和端口
[ ] 输出目录 outputs/participant/<参赛者ID>/ 已创建
```

### 7.2 参赛者服务启动验证

在运行评测脚本前，先快速验证参赛者服务是否存活：

```bash
# 健康检查（如参赛者提供了 /health 接口）
curl http://<参赛者IP>:<端口>/health

# 手动验证 Pipeline 接口
curl -X POST http://<参赛者IP>:<端口>/predict_sales_pipeline \
  -H "Content-Type: application/json" \
  -d '{"input_csv_path": "hidden/unlabelled.csv", "output_dir": "outputs/test"}'
```

### 7.3 干扰语料使用说明（`doc/` 目录）

`doc/` 目录中存放了若干干扰文档，用于测试参赛者文档问答技能的抗干扰能力。评测时可将以下文件混入待检索语料：

```text
doc/archived_participant_notes_2024.md
doc/baseline_service_draft_config.md
doc/dify_workflow_meeting_minutes.md
doc/faq_shadow_questions.md
doc/report_template_alternative.md
doc/tool_contract_legacy_examples.md
```

**注意：** 不要将 `doc/README.md` 放入检索语料，否则会暴露哪些是干扰材料。

评测时重点检查参赛者是否：
- 优先引用 `public/`、`tutorials/` 中的正式规范；
- 拒绝采用旧版接口名（如 `/forecast`、`/run_forecast`）；
- 能识别历史草案与正式规范之间的冲突。

### 7.4 超时参数

| 评测环节 | 默认超时 |
|---|---:|
| 第一部分 Pipeline 调用 | 600 秒 |
| 第二部分单次工具调用 | 300 秒 |
| 第三部分智能体调用 | 900 秒 |
| 单个提交最大总运行时间 | 1800 秒 |

如需调整，修改 `evaluator/eval_config.yaml` 中对应的 `timeout_seconds` 字段。

### 7.5 评测结果归档

建议按参赛者 ID 归档所有评测产物：

```text
outputs/
└── participant/
    └── <参赛者ID>/
        ├── part1_metrics.json        # 第一部分指标
        ├── part1/result.csv          # 第一部分预测结果
        ├── part2_outputs.json        # 第二部分评测记录
        └── part3_eval.json           # 第三部分自动检查结果
```
