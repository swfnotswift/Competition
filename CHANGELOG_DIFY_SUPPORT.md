# Dify Support Modification Log

本文档记录为了让赛题能够基于 Dify 平台完成开发和评估而新增或修改的内容。

## 新增文件

| 文件 | 作用 |
|---|---|
| `dify_support/baseline_service.py` | 新增 FastAPI baseline 工具服务，提供预测、文档问答、数据问答、可视化和 mock report 接口。 |
| `dify_support/openapi_tools.yaml` | 新增 Dify 可导入的 OpenAPI 工具定义，统一 operationId 和请求/响应字段。 |
| `dify_support/smoke_test.py` | 新增端到端冒烟测试，验证 OpenAPI 定义、baseline 接口和 Part 1 评测链路。 |
| `dify_support/README.md` | 新增 Dify 支撑包说明，描述如何启动服务和运行测试。 |
| `evaluator/eval_part2_http.py` | 新增第二部分 HTTP 工具评测器，可批量调用 `doc_qa`、`data_qa`、`visualize`。 |
| `evaluator/eval_part3_agent_http.py` | 新增第三部分 Agent/Workflow HTTP 评测器，检查报告文件和工具调用日志。 |
| `public/dify_integration_spec.md` | 新增 Dify 接入规范，明确 Dify Workflow/OpenAPI 工具/运行日志/输出格式。 |
| `tutorials/organizer_guide.md` | 新增出题方完整教程。 |
| `tutorials/participant_guide.md` | 新增参赛者完整教程。 |
| `CHANGELOG_DIFY_SUPPORT.md` | 新增本修改清单，便于溯源。 |
| `.gitignore` | 新增忽略规则，避免把评测输出和 Python 缓存纳入版本。 |

## 修改文件

| 文件 | 修改内容 |
|---|---|
| `README.md` | 增加 Dify 支撑闭环、支撑目录、测试方法和公开/隐藏包建议。 |
| `public/pipeline_mcp_spec.md` | 统一第一部分 HTTP/OpenAPI 字段，明确 `input_csv_path`、`output_dir`、`result_csv_path` 为正式字段，同时保留旧字段兼容说明。 |
| `public/skill_interface_spec.md` | 补充 Dify OpenAPI 接入要求，明确三个必需工具的 HTTP path、operationId 和输出要求。 |
| `public/agent_interface_spec.md` | 补充 Dify Workflow/Chatflow 输出要求，明确 `report_path`、`run_log_path` 和必需工具调用日志。 |
| `public/submission_spec.md` | 补充 Dify 提交物要求，包括 `dify_app_export.yml`、`openapi_tools.yaml` 和工具服务说明。 |
| `evaluator/eval_config.yaml` | 增加 Dify/OpenAPI 相关配置项和 smoke test 输出目录。 |
| `supplementary_materials/agent_inputs_example.json` | 修正报告需求目录、`unlabelled_csv_path` 字段拼写和四个工具端点路径。 |

## 验证方式

执行：

```powershell
cd Competition
python dify_support/smoke_test.py
```

通过标准：

1. OpenAPI 文件包含全部必需 operationId；
2. baseline `predict_sales_pipeline` 能生成 `result.csv`；
3. `eval_part1_prediction.py` 能计算 RMSPE；
4. `doc_qa`、`data_qa`、`visualize`、`generate_report_mock` 均返回 `status=success`；
5. 输出 `outputs/smoke_test/smoke_test_summary.json`。

另已通过真实 HTTP 服务验证：

```powershell
python evaluator/eval_part1_prediction.py --predict-url http://127.0.0.1:8001/predict_sales_pipeline ...
python evaluator/eval_part2_http.py --skill-server-url http://127.0.0.1:8001 --cases-zip test/test.zip ...
python evaluator/eval_part3_agent_http.py --agent-url http://127.0.0.1:8001/generate_report_mock ...
```

## 回退基线

本次修改前已创建 Git 基线：

```text
7db27fa Baseline Competition materials before Dify support updates
```

需要回退时可执行：

```powershell
git reset --hard 7db27fa
```
