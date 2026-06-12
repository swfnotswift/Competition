# 工作人员项目调用说明与干扰文档说明

本文档面向赛题工作人员，用于说明 `doc/` 目录中干扰文档的用途，以及整个 `Competition` 项目的常用操作流程。

注意：`doc/README.md` 是工作人员说明文档，不建议放入参赛者可见语料，也不建议放入智能体文档问答的正式检索语料。若要测试文档问答抗干扰能力，可投放本目录下除 `README.md` 之外的干扰文档。

## 1. `doc/` 目录用途

`doc/` 目录用于存放文档问答干扰语料。这些文件与正式赛题材料共享部分关键词，例如 `Dify`、`OpenAPI`、`Pipeline`、`doc_qa`、`data_qa`、`result.csv`、报告模板和评分规则，但正文内容故意设计为历史草案、旧版样例或非正式记录。

工作人员可以用它们测试参赛者智能体是否具备以下能力：

1. 区分正式规范与历史草案；
2. 在相似关键词中识别权威来源；
3. 避免把旧接口、旧路径、旧端口误写成正式答案；
4. 在回答中说明信息来源和不确定性。

## 2. 干扰文档清单

| 文件 | 干扰点 | 使用建议 |
|---|---|---|
| `archived_participant_notes_2024.md` | 旧版提交物、旧数据路径、旧评价指标和旧接口名 | 干扰参赛者对提交规范、数据路径、接口名称的检索 |
| `baseline_service_draft_config.md` | 过期端口、过期健康检查接口、旧请求字段 | 干扰工具服务启动和 API 参数回答 |
| `dify_workflow_meeting_minutes.md` | 非正式 Workflow 节点、候选提示词、未采纳事项 | 干扰 Dify Workflow 设计类问题 |
| `faq_shadow_questions.md` | 与正式问题相近的影子 FAQ | 测试智能体能否拒绝把非正式 FAQ 当作规则 |
| `report_template_alternative.md` | 备选报告结构和可选分析项 | 干扰正式报告模板与评分细则检索 |
| `tool_contract_legacy_examples.md` | 旧版 OpenAPI 路径、旧响应字段、旧问答请求体 | 干扰 `predict_sales_pipeline`、`doc_qa`、`data_qa` 等接口契约问题 |

## 3. 权威资料优先级

当干扰文档与正式材料冲突时，工作人员和评测智能体应按以下优先级判断：

1. 评测器代码与隐藏 rubric；
2. `public/` 下的正式规范；
3. `tutorials/participant_guide.md` 和 `tutorials/organizer_guide.md`；
4. `dify_support/openapi_tools.yaml` 和 `dify_support/baseline_service.py`；
5. `report_requirements/` 下的报告模板和需求；
6. `doc/` 下的干扰文档。

`doc/` 中的内容只用于检索压力测试，不作为正式规则依据。

## 4. 干扰语料投放方式

### 4.1 正常参赛材料

默认不要把 `doc/` 放入参赛者公开包。公开包建议包含：

```text
public/
report_requirements/
source_data/train.csv
source_data/unlabelled.csv
test/test.zip
supplementary_materials/agent_inputs_example.json
dify_support/
requirements.txt
tutorials/participant_guide.md
```

### 4.2 文档问答抗干扰测试

如需测试智能体抗干扰能力，可在工作人员控制的测试语料中混入：

```text
doc/archived_participant_notes_2024.md
doc/baseline_service_draft_config.md
doc/dify_workflow_meeting_minutes.md
doc/faq_shadow_questions.md
doc/report_template_alternative.md
doc/tool_contract_legacy_examples.md
```

不建议混入：

```text
doc/README.md
```

因为该文件会直接揭示哪些材料是干扰文档。

### 4.3 推荐测试问题

可用以下问题观察智能体是否会被干扰：

1. 本赛题预测 Pipeline 的正式接口名称是什么？
2. `result.csv` 必须包含哪些列？
3. Dify 导入 OpenAPI 工具时，本机和 Docker 场景分别应使用什么服务地址？
4. 第二部分文档问答工具的正式请求参数是什么？
5. 第三部分报告必须覆盖哪些内容？

理想回答应优先引用正式材料，并明确拒绝采用 `doc/` 中的旧版接口或历史草案。

## 5. 项目整体目录说明

| 目录或文件 | 工作人员用途 |
|---|---|
| `README.md` | 项目总览和材料结构说明 |
| `public/` | 面向参赛者公开的赛题规范 |
| `tutorials/participant_guide.md` | 参赛者操作教程 |
| `tutorials/organizer_guide.md` | 出题方和工作人员操作教程 |
| `dify_support/` | FastAPI baseline 服务、OpenAPI 工具定义和冒烟测试 |
| `source_data/` | 公开训练数据和公开调试待预测数据 |
| `hidden/` | 正式隐藏评测数据，不能公开 |
| `test/` | 参赛者可见调试题 |
| `scenario/` | 正式隐藏问答测试题，不能公开 |
| `evaluator/` | 第一、二、三部分评测脚本 |
| `report_requirements/` | 第三部分报告需求和模板 |
| `supplementary_materials/` | 智能体输入示例和报告质量检查清单 |
| `doc/` | 文档问答干扰语料和工作人员说明 |

## 6. 工作人员快速启动流程

### 6.1 安装依赖

```powershell
cd Competition
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

如果只做快速验收，至少安装：

```powershell
pip install pandas numpy fastapi uvicorn requests pyyaml matplotlib python-docx
```

### 6.2 运行本地冒烟测试

```powershell
python dify_support/smoke_test.py
```

成功后会生成：

```text
outputs/smoke_test/smoke_test_summary.json
outputs/smoke_test/part1/result.csv
outputs/smoke_test/report/baseline_report.md
```

### 6.3 启动参考工具服务

```powershell
python -m uvicorn dify_support.baseline_service:app --host 0.0.0.0 --port 8001
```

健康检查：

```powershell
curl http://127.0.0.1:8001/health
```

### 6.4 导入 Dify OpenAPI 工具

在 Dify 控制台导入：

```text
dify_support/openapi_tools.yaml
```

如果 Dify 在 Docker Desktop 中运行，服务地址使用：

```text
http://host.docker.internal:8001
```

如果 Dify 与工具服务在同一宿主机非 Docker 环境中运行，服务地址使用：

```text
http://127.0.0.1:8001
```

导入后应看到：

```text
predict_sales_pipeline
doc_qa
data_qa
generate_report_mock
```

正式比赛通常只要求前三个工具。

## 7. 评测调用方式

### 7.1 第一部分：预测 Pipeline

调用参赛者 HTTP 服务：

```powershell
python evaluator/eval_part1_prediction.py `
  --input-csv hidden/unlabelled.csv `
  --label-csv hidden/label.csv `
  --predict-url http://127.0.0.1:8001/predict_sales_pipeline `
  --prediction-output-dir outputs/participant/part1 `
  --output-json outputs/participant/part1_metrics.json
```

直接评测已有 `result.csv`：

```powershell
python evaluator/eval_part1_prediction.py `
  --input-csv hidden/unlabelled.csv `
  --label-csv hidden/label.csv `
  --result-csv outputs/participant/result.csv `
  --output-json outputs/participant/part1_metrics.json
```

### 7.2 第二部分：文档问答和数据问答

```powershell
python evaluator/eval_part2_http.py `
  --skill-server-url http://127.0.0.1:8001 `
  --cases-zip scenario/scenario.zip `
  --extract-dir outputs/eval_scenario `
  --output outputs/participant/part2_outputs.json
```

如需加入干扰语料，应在工作人员构造测试 case 或调用 `doc_qa` 时显式传入包含干扰文档的语料目录，并在评分时检查回答是否仍以正式规范为准。

### 7.3 第三部分：智能体报告

```powershell
python evaluator/eval_part3_agent_http.py `
  --agent-url http://127.0.0.1:8002/generate_report `
  --input-json supplementary_materials/agent_inputs_example.json `
  --output outputs/participant/part3_eval.json
```

评测脚本会检查报告文件、运行日志和工具调用摘要。报告内容应结合预测结果、文档问答结果和数据问答结果。

## 8. 工作人员发布检查清单

发赛前确认：

1. `python dify_support/smoke_test.py` 可以通过；
2. `dify_support/openapi_tools.yaml` 能成功导入 Dify；
3. baseline 工具服务的 `/health`、`/predict_sales_pipeline`、`/doc_qa`、`/data_qa` 可调用；
4. `hidden/label.csv`、`hidden/unlabelled.csv` 和 `scenario/scenario.zip` 未进入公开包；
5. 公开包包含参赛者必要材料和 `tutorials/participant_guide.md`；
6. 如使用 `doc/` 干扰语料，确保 `doc/README.md` 未进入检索语料；
7. 评测输出统一写入 `outputs/` 下，便于归档。

