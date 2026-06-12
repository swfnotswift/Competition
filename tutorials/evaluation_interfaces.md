# 结果测评接口与调用文档

本文档面向工作人员，集中说明本项目三部分结果测评涉及的接口、评测脚本、输入输出文件和结果产物。

这里的“接口”分为两类：

1. 参赛者或 baseline 服务需要暴露的 HTTP 接口；
2. 工作人员本地调用的评测脚本接口。

正式评分时，以评测器代码、隐藏数据和隐藏 rubric 为准。本文档用于执行和对接，不替代评分细则。

## 1. 总览

| 部分 | 被测能力 | 被测 HTTP 接口 | 工作人员评测脚本 | 主要输出 |
|---|---|---|---|---|
| Part 1 | 销售额预测 Pipeline | `POST /predict_sales_pipeline` | `evaluator/eval_part1_prediction.py` | `part1_metrics.json` |
| Part 2 | 文档问答 | `POST /doc_qa` | `evaluator/eval_part2_http.py` | `part2_outputs.json` |
| Part 2 | 数据问答 | `POST /data_qa` | `evaluator/eval_part2_http.py` | `part2_outputs.json` |
| Part 3 | 智能体报告生成 | 工作人员指定 `--agent-url`，示例 `POST /generate_report` | `evaluator/eval_part3_agent_http.py` | `part3_eval.json` |
| Smoke Test | baseline 链路验收 | `GET /health`、以上工具接口、`POST /generate_report_mock` | `dify_support/smoke_test.py` | `outputs/smoke_test/` |

参考 baseline 服务启动后，默认地址为：

```text
http://127.0.0.1:8001
```

如果 Dify 在 Docker Desktop 中运行，Dify 内部访问宿主机工具服务时通常使用：

```text
http://host.docker.internal:8001
```

## 2. 通用健康检查

### 2.1 接口

```http
GET /health
```

示例：

```powershell
curl http://127.0.0.1:8001/health
```

baseline 返回：

```json
{
  "status": "success",
  "message": "baseline tools are ready"
}
```

健康检查用于确认工具服务已经启动，不直接参与评分。

## 3. Part 1：预测 Pipeline 测评

### 3.1 被测 HTTP 接口

```http
POST /predict_sales_pipeline
```

operationId：

```text
predict_sales_pipeline
```

请求体：

```json
{
  "input_csv_path": "hidden/unlabelled.csv",
  "output_dir": "outputs/participant/part1",
  "train_csv_path": "source_data/train.csv"
}
```

字段说明：

| 字段 | 必填 | 说明 |
|---|---|---|
| `input_csv_path` | 是 | 待预测 `unlabelled.csv` 路径，正式评测使用 `hidden/unlabelled.csv` |
| `output_dir` | 是 | 输出目录，服务应在其中生成 `result.csv` |
| `train_csv_path` | 否 | baseline 或参赛者实现可选使用的训练集路径 |

推荐响应：

```json
{
  "status": "success",
  "result_csv_path": "outputs/participant/part1/result.csv",
  "row_count": 41088,
  "message": ""
}
```

失败响应：

```json
{
  "status": "failed",
  "result_csv_path": "",
  "row_count": 0,
  "message": "错误原因说明"
}
```

评测器还兼容一种响应形式：服务直接返回 `predictions` 列表，评测器会将其写成 `result.csv`。

```json
{
  "status": "success",
  "predictions": [
    {"Id": 1, "Sales": 4202.0}
  ]
}
```

### 3.2 `result.csv` 要求

```csv
Id,Sales
1,4202.0
2,4926.0
```

硬性校验：

1. 列必须严格为 `Id,Sales`；
2. 行数必须与输入 `unlabelled.csv` 一致；
3. `Id` 顺序必须与输入和隐藏标签一致；
4. `Sales` 必须为数值；
5. `Sales` 不得为负数；
6. 不允许输出额外列。

### 3.3 工作人员评测脚本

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

### 3.4 评测输出

`part1_metrics.json` 主要字段：

```json
{
  "status": "success",
  "errors": [],
  "input_csv": "hidden/unlabelled.csv",
  "label_csv": "hidden/label.csv",
  "result_csv": "outputs/participant/part1/result.csv",
  "row_count_input": 41088,
  "row_count_result": 41088,
  "rmspe": 0.1234,
  "rmse": 123.45,
  "mae": 67.89,
  "sales_pred_min": 0.0,
  "sales_pred_max": 20000.0,
  "sales_pred_mean": 5000.0
}
```

若格式校验失败，`status` 为 `failed`，错误原因写入 `errors`。

## 4. Part 2：文档问答和数据问答测评

### 4.1 文档问答接口

```http
POST /doc_qa
```

operationId：

```text
doc_qa
```

请求体：

```json
{
  "question": "本赛题第一部分评价指标是什么？",
  "corpus_dir": "public"
}
```

字段说明：

| 字段 | 必填 | 说明 |
|---|---|---|
| `question` | 是 | 文档问答问题 |
| `corpus_dir` | 否 | 文档语料目录，baseline 默认使用 `public/` |
| `output_dir` | 否 | 如实现需要，可用于保存中间检索结果 |

推荐响应：

```json
{
  "status": "success",
  "answer": "第一部分销售额预测使用 RMSPE 作为评价指标，RMSPE 越低表示预测效果越好。",
  "evidence": [
    {
      "source": "scoring_rules.md",
      "text": "引用或摘要片段"
    }
  ],
  "message": ""
}
```

### 4.2 数据问答接口

```http
POST /data_qa
```

operationId：

```text
data_qa
```

请求体：

```json
{
  "question": "训练集中平均销售额是多少？",
  "csv_path": "source_data/train.csv"
}
```

字段说明：

| 字段 | 必填 | 说明 |
|---|---|---|
| `question` | 是 | 数据统计问题 |
| `csv_path` | 否 | 待分析 CSV 路径，baseline 默认使用 `source_data/train.csv` |
| `output_dir` | 否 | 如实现需要，可用于保存中间结果 |

推荐响应：

```json
{
  "status": "success",
  "answer": "训练集 Sales 平均值为 5773.82。",
  "calculation": "pandas descriptive statistics",
  "result": {
    "sales_mean": 5773.82
  },
  "message": ""
}
```

失败响应：

```json
{
  "status": "failed",
  "answer": "",
  "result": {},
  "message": "错误原因说明"
}
```

### 4.3 工作人员评测脚本

正式隐藏题：

```powershell
python evaluator/eval_part2_http.py `
  --skill-server-url http://127.0.0.1:8001 `
  --cases-zip scenario/scenario.zip `
  --extract-dir outputs/eval_scenario `
  --output outputs/participant/part2_outputs.json
```

如果已有解压后的 case 目录：

```powershell
python evaluator/eval_part2_http.py `
  --skill-server-url http://127.0.0.1:8001 `
  --cases-dir scenario/scenario `
  --output outputs/participant/part2_outputs.json
```

如果要自动评分 `data_qa`，需要提供数据问答标准答案：

```powershell
python evaluator/eval_part2_http.py `
  --skill-server-url http://127.0.0.1:8001 `
  --cases-zip scenario/scenario.zip `
  --extract-dir outputs/eval_scenario `
  --gold-answers outputs/gold_answers.json `
  --output outputs/participant/part2_outputs.json
```

可调评分参数：

| 参数 | 默认值 | 说明 |
|---|---:|---|
| `--timeout` | `300` | 单次工具调用超时时间，单位秒 |
| `--similarity-threshold` | `0.08` | 文档问答 unsupported claim 判断阈值 |
| `--unsupported-ratio-threshold` | `0.5` | 文档问答疑似幻觉占比阈值 |
| `--answer-keyword-weight` | `0.7` | 文档问答关键词得分权重 |
| `--answer-similarity-weight` | `0.3` | 文档问答语义相似度权重 |

### 4.4 Case 输入结构

`eval_part2_http.py` 会读取每个 case 下的：

```text
questions.json
rubric.json
gold_answer_template.json
```

`questions.json` 中每个 task 的结构示例：

```json
{
  "task_id": "doc_qa_01",
  "module": "doc_qa",
  "question": "本赛题第一部分评价指标是什么？",
  "input": {
    "corpus_dir": "public"
  }
}
```

评测器会把 `question` 合并进 `input`，然后调用：

```text
{skill_server_url}/{module}
```

也就是：

```text
http://127.0.0.1:8001/doc_qa
http://127.0.0.1:8001/data_qa
```

### 4.5 评测输出

`part2_outputs.json` 主要字段：

```json
{
  "status": "success",
  "skill_server_url": "http://127.0.0.1:8001",
  "case_count": 5,
  "total_score": 18.0,
  "total_scored_max": 20.0,
  "scored_modules": ["doc_qa", "data_qa"],
  "scoring_note": "doc_qa uses weighted keyword/TF-IDF answer scoring plus no-hallucination scoring; data_qa uses exact-match scoring.",
  "cases": [
    {
      "case_id": "case_01",
      "difficulty": "easy",
      "task_outputs": [
        {
          "task_id": "doc_qa_01",
          "module": "doc_qa",
          "question": "问题文本",
          "status": "success",
          "result": {
            "status": "success",
            "answer": "回答文本"
          },
          "scoring": {
            "score": 2.0,
            "max_score": 2.0
          }
        }
      ],
      "case_score": 2.0,
      "case_scored_max": 2.0
    }
  ]
}
```

## 5. Part 3：智能体报告测评

### 5.1 被测 Agent 接口

第三部分评测脚本不固定路径，只要求工作人员通过 `--agent-url` 传入一个可 POST 的 Agent 或 wrapper 地址。

推荐 wrapper：

```http
POST /generate_report
```

baseline smoke test 使用：

```http
POST /generate_report_mock
```

### 5.2 请求体

请求体来自：

```text
supplementary_materials/agent_inputs_example.json
```

示例：

```json
{
  "task_id": "part3_report_generation",
  "requirement_doc_path": "report_requirements/agent_requirement.docx",
  "template_doc_path": "report_requirements/report_template.docx",
  "overview_path": "public/overview.txt",
  "data_schema_path": "public/data_schema.md",
  "pipeline_mcp_spec_path": "public/pipeline_mcp_spec.md",
  "scenario_dir": "scenario/",
  "train_csv_path": "source_data/train.csv",
  "unlabelled_csv_path": "hidden/unlabelled.csv",
  "tool_endpoints": {
    "predict_sales_pipeline": "http://127.0.0.1:8001/predict_sales_pipeline",
    "doc_qa": "http://127.0.0.1:8001/doc_qa",
    "data_qa": "http://127.0.0.1:8001/data_qa"
  },
  "output_dir": "outputs/part3/"
}
```

### 5.3 推荐响应

```json
{
  "status": "success",
  "report_path": "outputs/part3/final_report.md",
  "assets_dir": "outputs/part3/assets",
  "run_log_path": "outputs/part3/run_log.json",
  "message": ""
}
```

失败响应：

```json
{
  "status": "failed",
  "report_path": "",
  "assets_dir": "",
  "run_log_path": "",
  "message": "错误原因说明"
}
```

`report_path` 支持 `.md`、`.txt`、`.docx`。`run_log_path` 应记录工具调用，评测器会检查其中是否出现：

```text
predict_sales_pipeline
doc_qa
data_qa
```

### 5.4 工作人员评测脚本

```powershell
python evaluator/eval_part3_agent_http.py `
  --agent-url http://127.0.0.1:8002/generate_report `
  --input-json supplementary_materials/agent_inputs_example.json `
  --output outputs/participant/part3_eval.json
```

如果 wrapper 需要鉴权：

```powershell
python evaluator/eval_part3_agent_http.py `
  --agent-url http://127.0.0.1:8002/generate_report `
  --input-json supplementary_materials/agent_inputs_example.json `
  --output outputs/participant/part3_eval.json `
  --api-key YOUR_API_KEY
```

### 5.5 评测输出

`part3_eval.json` 主要字段：

```json
{
  "status": "success",
  "agent_result": {
    "status": "success",
    "report_path": "outputs/part3/final_report.md",
    "run_log_path": "outputs/part3/run_log.json"
  },
  "automatic_checks": {
    "report_exists": true,
    "run_log_exists": true,
    "missing_sections": [],
    "missing_tool_calls": [],
    "automatic_check_pass": true
  },
  "score_placeholder": {
    "total_score": null,
    "note": "Final score should follow report_scoring_rubric.md with manual or LLM-assisted review."
  }
}
```

自动检查的报告章节关键词：

```text
任务理解
数据说明
预测方法
预测结果
结论
```

最终分数仍应结合 `public/report_scoring_rubric.md` 进行人工或 LLM 辅助复核。

## 6. Baseline 全链路验收

### 6.1 启动 baseline 服务

```powershell
python -m uvicorn dify_support.baseline_service:app --host 0.0.0.0 --port 8001
```

### 6.2 运行冒烟测试

```powershell
python dify_support/smoke_test.py
```

成功后输出目录：

```text
outputs/smoke_test/
```

主要产物：

```text
outputs/smoke_test/smoke_test_summary.json
outputs/smoke_test/part1/result.csv
outputs/smoke_test/report/baseline_report.md
outputs/smoke_test/report/run_log.json
```

## 7. 工作人员常见检查点

评测前确认：

1. 参赛者服务能通过 `GET /health` 或等价方式确认可用；
2. `POST /predict_sales_pipeline` 能生成合法 `result.csv`；
3. `POST /doc_qa` 返回可读的 `answer`，最好包含 `evidence`；
4. `POST /data_qa` 返回可读的 `answer`，并在 `result` 中保留结构化计算结果；
5. 第三部分 wrapper 能返回真实存在的 `report_path` 和 `run_log_path`；
6. `run_log_path` 中能检索到 `predict_sales_pipeline`、`doc_qa`、`data_qa`；
7. 评测输出统一保存到 `outputs/participant/` 或同类归档目录。

