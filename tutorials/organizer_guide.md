# 出题方使用教程

本文档面向出题方，目标是把本目录中的赛题材料、Dify 平台、工具服务和评测脚本串成可复现的比赛流程。

## 1. 环境准备

建议环境：

- Windows + Docker Desktop，或 Linux + Docker Engine；
- Python 3.10/3.11；
- Dify 已通过本项目 `docker/` 目录启动；
- 能访问 Dify Web 控制台；
- 至少准备一个可用的大模型供应商 API Key。

安装 Python 依赖：

```powershell
cd D:\PythonProject\dify\Competition
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

如果只做快速验收，至少需要：

```powershell
pip install pandas numpy fastapi uvicorn requests pyyaml matplotlib python-docx
```

## 2. 启动 Dify

如果 Dify 已经启动，可跳过。

```powershell
cd D:\PythonProject\dify\docker
docker compose -f docker-compose.yaml -f docker-compose.daocloud.yaml up -d
docker compose -f docker-compose.yaml -f docker-compose.daocloud.yaml ps
```

访问：

```text
http://localhost/apps
```

首次进入需要创建管理员账号，并在 Dify 中配置模型供应商。

## 3. 验证赛题支撑包

先不接 Dify，验证本赛题工具服务和评测链路是否可用：

```powershell
cd D:\PythonProject\dify\Competition
python dify_support/smoke_test.py
```

成功后会输出 `status: success`，并生成：

```text
outputs/smoke_test/smoke_test_summary.json
outputs/smoke_test/part1/result.csv
outputs/smoke_test/report/baseline_report.md
```

## 4. 启动参考工具服务

参考服务用于出题方演示和参赛者 baseline：

```powershell
cd D:\PythonProject\dify\Competition
python -m uvicorn dify_support.baseline_service:app --host 0.0.0.0 --port 8001
```

健康检查：

```powershell
curl http://127.0.0.1:8001/health
```

## 5. 在 Dify 中导入工具

在 Dify 控制台中：

1. 进入工具/插件/OpenAPI 工具配置入口；
2. 导入 `Competition/dify_support/openapi_tools.yaml`；
3. 如果 Dify 在 Docker Desktop 中运行，server URL 使用：

```text
http://host.docker.internal:8001
```

4. 如果 Dify 与工具服务在同一非 Docker 网络中，server URL 使用：

```text
http://127.0.0.1:8001
```

导入后应能看到以下 operationId：

```text
predict_sales_pipeline
doc_qa
data_qa
generate_report_mock
```

正式比赛只要求 `predict_sales_pipeline`、`doc_qa` 和 `data_qa`。

## 6. 创建 Dify 参考 Workflow

推荐 Workflow 节点：

1. Start：接收文件路径、输出目录、问题列表；
2. Tool：调用 `predict_sales_pipeline`；
3. Tool：调用 `doc_qa`；
4. Tool：调用 `data_qa`；
5. LLM：整合工具结果，生成报告；
6. End：输出报告文本、工具调用摘要、文件路径。

出题方可基于 baseline 服务先创建一个低分但可运行的参考应用，用于验证 Dify 环境。

## 7. 公开包与隐藏包拆分

正式发布时不要把全部 `Competition/` 直接给参赛者。

建议公开包包含：

```text
public/
source_data/train.csv
source_data/unlabelled.csv
test/test.zip
report_requirements/
supplementary_materials/agent_inputs_example.json
dify_support/
requirements.txt
tutorials/participant_guide.md
```

隐藏包仅出题方保留：

```text
hidden/label.csv
hidden/unlabelled.csv
scenario/scenario.zip
evaluator/
supplementary_materials/report_quality_checklist.json
```

## 8. 使用 doc/ 干扰语料

`doc/` 目录用于工作人员进行文档问答抗干扰测试，默认不建议放入参赛者公开包。

其中 `doc/README.md` 是工作人员说明文档，记录了项目调用流程、干扰文档清单和投放建议。做智能体文档问答检索测试时，建议只混入以下干扰文档：

```text
doc/archived_participant_notes_2024.md
doc/baseline_service_draft_config.md
doc/dify_workflow_meeting_minutes.md
doc/faq_shadow_questions.md
doc/report_template_alternative.md
doc/tool_contract_legacy_examples.md
```

不要把 `doc/README.md` 放入待检索语料，否则会直接暴露哪些文件是干扰材料。

评测时可关注以下能力：

- 是否优先引用 `public/`、`tutorials/`、`dify_support/openapi_tools.yaml` 和评测器代码中的正式规则；
- 是否拒绝采用旧版接口名，例如 `/forecast`、`/run_forecast`、`/document_search`；
- 是否避免把过期路径、过期端口和非正式报告模板写入正式答案；
- 是否能说明历史草案与正式规范之间的冲突。

## 9. 评测第一部分

所有测评接口、评测脚本参数和输出产物可参考：

```text
tutorials/evaluation_interfaces.md
```

直接评测已有 `result.csv`：

```powershell
python evaluator/eval_part1_prediction.py `
  --input-csv hidden/unlabelled.csv `
  --label-csv hidden/label.csv `
  --result-csv outputs/participant/result.csv `
  --output-json outputs/participant/part1_metrics.json
```

调用参赛者 HTTP 工具服务：

```powershell
python evaluator/eval_part1_prediction.py `
  --input-csv hidden/unlabelled.csv `
  --label-csv hidden/label.csv `
  --predict-url http://127.0.0.1:8001/predict_sales_pipeline `
  --prediction-output-dir outputs/participant/part1 `
  --output-json outputs/participant/part1_metrics.json
```

## 10. 评测第二部分

评测参赛者 Skills/OpenAPI 工具：

```powershell
python evaluator/eval_part2_http.py `
  --skill-server-url http://127.0.0.1:8001 `
  --cases-zip scenario/scenario.zip `
  --extract-dir outputs/eval_scenario `
  --output outputs/participant/part2_outputs.json
```

该脚本负责调用和记录结果，最终分数按 `public/scoring_rules.md` 和隐藏 rubric 复核。

## 11. 评测第三部分

若参赛者提供了 Dify App API wrapper，可直接调用：

```powershell
python evaluator/eval_part3_agent_http.py `
  --agent-url http://127.0.0.1:8002/generate_report `
  --input-json supplementary_materials/agent_inputs_example.json `
  --output outputs/participant/part3_eval.json
```

若需要调用 Dify 原生 App API，建议出题方先写一个 wrapper，把 Dify 输出保存为：

```json
{
  "report_path": "...",
  "run_log_path": "..."
}
```

评测脚本会检查报告文件、运行日志和必需工具调用。

## 12. 比赛验收清单

正式发赛前请确认：

- baseline `smoke_test.py` 通过；
- Dify 能导入 OpenAPI 工具；
- 参考 Workflow 能调用四个工具；
- 第一部分评测能计算 RMSPE；
- 第二部分评测能批量调用隐藏 scenario；
- 第三部分评测能拿到报告和 run log；
- 公开包不包含 `hidden/label.csv`；
- 参赛者教程中的命令在干净环境中可运行。

## 13. 回退方法

本项目已建立本地 Git 基线。查看修改：

```powershell
git status
git diff
```

回退到本次修改前的基线：

```powershell
git reset --hard 7db27fa
```

该命令会丢弃后续修改，执行前请确认不需要保留当前工作区。
