# 评测系统接口使用指南

本文档覆盖三个部分的评测服务，包括启动方式、接口说明和 curl 测试命令。

---

## 系统概览

| 部分 | 评测服务文件 | 端口 | 满分 | 评测方式 |
|---|---|---|---|---|
| Part 1 预测 Pipeline | `evaluator/eval_part1_service.py` | 8011 | 40 | 接收 result.csv 或调用选手预测服务，计算 RMSPE |
| Part 2 技能接口 | `evaluator/eval_part2_service.py` | 8012 | 20 | 调用选手 doc_qa / data_qa 接口，对比 gold_answers |
| Part 3 报告评测 | `evaluator/part3_report_evaluator/report_eval_service.py` | 8013 | 40 | 检查报告结构 + LLM 内容评分 |

> **选手服务**（baseline 在 `dify_support/baseline_service.py`）跑在 **8001** 端口，提供 `/predict_sales_pipeline`、`/doc_qa`、`/data_qa`、`/generate_report_mock`。评测服务调用选手服务完成评测，两者分开部署。

---

## 启动方式

在**项目根目录**，使用包含 fastapi / uvicorn 的 conda 环境：

```bash
conda activate exam
cd /Users/mac/实验室项目/电网出题/Competition
```

三个服务可同时启动（各占一个终端）：

```bash
# Part 1 评测服务（端口 8011）
python -m uvicorn evaluator.eval_part1_service:app --host 127.0.0.1 --port 8011

# Part 2 评测服务（端口 8012）
python -m uvicorn evaluator.eval_part2_service:app --host 127.0.0.1 --port 8012

# Part 3 报告评测服务（端口 8013）
python -m uvicorn evaluator.part3_report_evaluator.report_eval_service:app --host 127.0.0.1 --port 8013
```

---

## Part 1 — 预测 Pipeline 评测（端口 8011）

### `GET /health`

```bash
curl http://127.0.0.1:8011/health
```

正常返回：`{"status":"success","message":"part1 prediction evaluator is ready"}`

---

### `POST /evaluate` — 评测预测结果

#### 请求字段

| 字段 | 类型 | 必填 | 默认值 | 说明 |
|---|---|---|---|---|
| `result_csv_path` | string | 二选一 | — | 已有 result.csv 的路径 |
| `predict_url` | string | 二选一 | — | 选手预测服务地址（服务会调用它获取 result.csv） |
| `input_csv_path` | string | 否 | `hidden/unlabelled.csv` | 待预测输入 CSV |
| `label_csv_path` | string | 否 | `hidden/label.csv` | 隐藏标签 CSV（出题方保管） |
| `output_path` | string | 否 | — | 评测结果 JSON 保存路径 |
| `participant_id` | string | 否 | — | 选手 ID，写入结果 |
| `allow_extra_columns` | bool | 否 | false | 是否允许 result.csv 含额外列 |
| `timeout_seconds` | int | 否 | 600 | 调用预测服务超时秒数 |

#### curl — 方式一：直接评测已有 result.csv

```bash
curl -s -X POST http://127.0.0.1:8011/evaluate \
  -H "Content-Type: application/json" \
  -d '{
    "result_csv_path": "/Users/mac/实验室项目/电网出题/Competition/outputs/result.csv",
    "input_csv_path": "/Users/mac/实验室项目/电网出题/Competition/hidden/unlabelled.csv",
    "label_csv_path": "/Users/mac/实验室项目/电网出题/Competition/hidden/label.csv",
    "output_path": "/Users/mac/实验室项目/电网出题/Competition/outputs/part1/metrics.json",
    "participant_id": "team_001"
  }' | python3 -m json.tool
```

#### curl — 方式二：调用选手预测服务实时评测

```bash
curl -s -X POST http://127.0.0.1:8011/evaluate \
  -H "Content-Type: application/json" \
  -d '{
    "predict_url": "http://127.0.0.1:8001/predict_sales_pipeline",
    "input_csv_path": "/Users/mac/实验室项目/电网出题/Competition/hidden/unlabelled.csv",
    "label_csv_path": "/Users/mac/实验室项目/电网出题/Competition/hidden/label.csv",
    "output_path": "/Users/mac/实验室项目/电网出题/Competition/outputs/part1/metrics.json",
    "participant_id": "team_001",
    "timeout_seconds": 600
  }' | python3 -m json.tool
```

#### 返回示例

```json
{
  "status": "success",
  "participant_id": "team_001",
  "rmspe": 0.1523,
  "rmse": 412.5,
  "mae": 280.3,
  "row_count_input": 41088,
  "row_count_result": 41088,
  "sales_pred_min": 0.0,
  "sales_pred_max": 38500.0,
  "sales_pred_mean": 5102.3,
  "errors": [],
  "input_csv": "...",
  "label_csv": "...",
  "result_csv": "..."
}
```

---

### `POST /normalize` — 批量归一化多选手分数

收集所有选手的 metrics JSON 后，按 RMSPE 归一化为 0-40 分：

```bash
curl -s -X POST http://127.0.0.1:8011/normalize \
  -H "Content-Type: application/json" \
  -d '{
    "metrics_paths": [
      "/Users/mac/实验室项目/电网出题/Competition/outputs/part1/team_001_metrics.json",
      "/Users/mac/实验室项目/电网出题/Competition/outputs/part1/team_002_metrics.json"
    ],
    "output_csv_path": "/Users/mac/实验室项目/电网出题/Competition/outputs/part1/normalized_scores.csv",
    "max_score": 40.0
  }' | python3 -m json.tool
```

---

### CLI 方式（不起服务）

```bash
# 方式一：直接评测 result.csv
python evaluator/eval_part1_prediction.py \
  --result-csv outputs/result.csv \
  --input-csv hidden/unlabelled.csv \
  --label-csv hidden/label.csv \
  --output-json outputs/part1/metrics.json \
  --participant-id team_001

# 方式二：调用选手预测服务
python evaluator/eval_part1_prediction.py \
  --predict-url http://127.0.0.1:8001/predict_sales_pipeline \
  --input-csv hidden/unlabelled.csv \
  --label-csv hidden/label.csv \
  --output-json outputs/part1/metrics.json

# 批量归一化
python evaluator/eval_part1_prediction.py \
  --normalize outputs/part1/team_001_metrics.json outputs/part1/team_002_metrics.json \
  --normalized-output-csv outputs/part1/normalized_scores.csv
```

---

## Part 2 — 技能接口评测（端口 8012）

### `GET /health`

```bash
curl http://127.0.0.1:8012/health
```

正常返回：`{"status":"success","message":"part2 skills evaluator is ready"}`

---

### `POST /evaluate` — 评测 doc_qa / data_qa 技能

#### 请求字段

| 字段 | 类型 | 必填 | 默认值 | 说明 |
|---|---|---|---|---|
| `skill_server_url` | string | **是** | — | 选手技能服务地址，如 `http://127.0.0.1:8001` |
| `cases_dir` | string | 二选一 | — | 题目目录路径（含多个 case 子目录） |
| `cases_zip` | string | 二选一 | — | 题目 ZIP 包路径 |
| `extract_dir` | string | 否 | — | ZIP 解压目标目录 |
| `gold_answers_path` | string | 否 | — | `gold_answers.json` 路径；不填则只评 doc_qa（data_qa 跳过） |
| `output_path` | string | 否 | — | 评测结果 JSON 保存路径 |
| `timeout_seconds` | int | 否 | 300 | 调用选手服务超时秒数 |
| `similarity_threshold` | float | 否 | 0.08 | TF-IDF 相似度阈值 |
| `unsupported_ratio_threshold` | float | 否 | 0.5 | 幻觉检测阈值 |
| `answer_keyword_weight` | float | 否 | 0.7 | 答案评分中关键词权重 |
| `answer_similarity_weight` | float | 否 | 0.3 | 答案评分中语义相似度权重 |

#### 题目目录结构

```
cases_dir/
├── case_01_easy/
│   ├── questions.json          # 题目（doc_qa + data_qa 问题）
│   ├── gold_answer_template.json  # 参考答案关键词和 data_qa 标准答案 key
│   └── rubric.json             # 每题评分权重
├── case_02_medium/
│   └── ...
```

#### curl — 使用目录路径 + gold_answers

```bash
curl -s -X POST http://127.0.0.1:8012/evaluate \
  -H "Content-Type: application/json" \
  -d '{
    "skill_server_url": "http://127.0.0.1:8001",
    "cases_dir": "/Users/mac/实验室项目/电网出题/Competition/scenario/scenario",
    "gold_answers_path": "/Users/mac/实验室项目/电网出题/Competition/outputs/gold_answers.json",
    "output_path": "/Users/mac/实验室项目/电网出题/Competition/outputs/part2/eval_result.json",
    "timeout_seconds": 300
  }' | python3 -m json.tool
```

#### curl — 使用调试题目（test 目录，仅 doc_qa）

```bash
curl -s -X POST http://127.0.0.1:8012/evaluate \
  -H "Content-Type: application/json" \
  -d '{
    "skill_server_url": "http://127.0.0.1:8001",
    "cases_dir": "/Users/mac/实验室项目/电网出题/Competition/test/test",
    "output_path": "/Users/mac/实验室项目/电网出题/Competition/outputs/part2/test_result.json"
  }' | python3 -m json.tool
```

#### curl — 使用 ZIP 包

```bash
curl -s -X POST http://127.0.0.1:8012/evaluate \
  -H "Content-Type: application/json" \
  -d '{
    "skill_server_url": "http://127.0.0.1:8001",
    "cases_zip": "/Users/mac/实验室项目/电网出题/Competition/scenario/scenario.zip",
    "extract_dir": "/Users/mac/实验室项目/电网出题/Competition/scenario/extracted",
    "gold_answers_path": "/Users/mac/实验室项目/电网出题/Competition/outputs/gold_answers.json",
    "output_path": "/Users/mac/实验室项目/电网出题/Competition/outputs/part2/eval_result.json"
  }' | python3 -m json.tool
```

#### 返回示例

```json
{
  "status": "success",
  "skill_server_url": "http://127.0.0.1:8001",
  "case_count": 5,
  "total_score": 16.5,
  "total_scored_max": 20.0,
  "scored_modules": ["doc_qa", "data_qa"],
  "cases": [
    {
      "case_id": "case_01_easy",
      "difficulty": "easy",
      "case_score": 3.8,
      "case_scored_max": 4.0,
      "task_outputs": [
        {
          "task_id": "case_01_easy_doc_qa",
          "module": "doc_qa",
          "status": "success",
          "scoring": {
            "score": 1.9,
            "max_score": 2.0,
            "matched_keywords": ["RMSPE", "越低越好"],
            "missing_keywords": []
          }
        }
      ]
    }
  ]
}
```

---

### CLI 方式（不起服务）

```bash
# 使用目录路径
python evaluator/eval_part2_http.py \
  --skill-server-url http://127.0.0.1:8001 \
  --cases-dir scenario/scenario \
  --gold-answers outputs/gold_answers.json \
  --output outputs/part2/eval_result.json

# 使用 ZIP 包
python evaluator/eval_part2_http.py \
  --skill-server-url http://127.0.0.1:8001 \
  --cases-zip scenario/scenario.zip \
  --extract-dir scenario/extracted \
  --gold-answers outputs/gold_answers.json \
  --output outputs/part2/eval_result.json
```

---

## Part 3 — 报告评测（端口 8013）

### `GET /health`

```bash
curl http://127.0.0.1:8013/health
```

---

### `POST /evaluate_report` — 按文件路径评测

#### 请求字段

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `report_path` | string | **是** | 报告文件路径，支持 `.md` / `.txt` / `.docx` |
| `run_log_path` | string | 否 | 工具调用日志 `run_log.json` |
| `questions_path` | string | 否 | 当前 case 的 `questions.json` |
| `gold_answer_path` | string | 否 | 当前 case 的 `gold_answer_template.json` |
| `result_csv_path` | string | 否 | 预测 Pipeline 输出的 `result.csv` |
| `output_path` | string | 否 | 评测结果 JSON 保存路径 |
| `llm` | object | 否 | LLM 评审模型配置（见下方） |

#### LLM 配置

```json
{
  "llm": {
    "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    "api_key": "YOUR_DASHSCOPE_API_KEY",
    "model": "qwen-plus",
    "temperature": 0,
    "timeout_seconds": 120,
    "max_tokens": 4096
  }
}
```

不填 `llm` 时只返回结构分（`content_score.status` 为 `skipped`）。

#### curl — 最小请求（仅结构分）

```bash
curl -s -X POST http://127.0.0.1:8013/evaluate_report \
  -H "Content-Type: application/json" \
  -d '{
    "report_path": "/Users/mac/实验室项目/电网出题/Competition/evaluator/part3_report_evaluator/examples/sample_report.md"
  }' | python3 -m json.tool
```

#### curl — 完整请求（含 LLM 内容评分）

```bash
curl -s -X POST http://127.0.0.1:8013/evaluate_report \
  -H "Content-Type: application/json" \
  -d '{
    "report_path": "/Users/mac/实验室项目/电网出题/Competition/evaluator/part3_report_evaluator/examples/sample_report.md",
    "questions_path": "/Users/mac/实验室项目/电网出题/Competition/Part3/case_03_hard/questions.json",
    "gold_answer_path": "/Users/mac/实验室项目/电网出题/Competition/Part3/case_03_hard/gold_answer_template.json",
    "output_path": "/Users/mac/实验室项目/电网出题/Competition/outputs/part3/eval_result.json",
    "llm": {
      "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
      "api_key": "YOUR_DASHSCOPE_API_KEY",
      "model": "qwen-plus"
    }
  }' | python3 -m json.tool
```

---

### `POST /evaluate_text` — 直接传报告文本

```bash
curl -s -X POST http://127.0.0.1:8013/evaluate_text \
  -H "Content-Type: application/json" \
  -d "$(python3 -c "
import json
text = open('/Users/mac/实验室项目/电网出题/Competition/evaluator/part3_report_evaluator/examples/sample_report.md').read()
questions = json.load(open('/Users/mac/实验室项目/电网出题/Competition/Part3/case_03_hard/questions.json'))
gold = json.load(open('/Users/mac/实验室项目/电网出题/Competition/Part3/case_03_hard/gold_answer_template.json'))
print(json.dumps({'report_text': text, 'questions': questions, 'gold_answer': gold}))
")" | python3 -m json.tool
```

#### 返回示例

```json
{
  "status": "success",
  "total_score": 36.5,
  "max_score": 40.0,
  "structure_score": {
    "score": 19.0,
    "max_score": 20.0,
    "missing_sections": []
  },
  "content_score": {
    "status": "success",
    "score": 17.5,
    "max_score": 20.0,
    "model": "qwen-plus"
  },
  "automatic_checks": {
    "report_tool_hits": {
      "predict_sales_pipeline": true,
      "doc_qa": true,
      "data_qa": true
    }
  }
}
```

---

### CLI 方式（不起服务）

```bash
python evaluator/part3_report_evaluator/report_eval_service.py \
  --report-path evaluator/part3_report_evaluator/examples/sample_report.md \
  --questions-path Part3/case_03_hard/questions.json \
  --gold-answer-path Part3/case_03_hard/gold_answer_template.json \
  --llm-api-key "YOUR_DASHSCOPE_API_KEY" \
  --output outputs/part3/eval_result.json
```

---

## 关键文件索引

| 文件 | 说明 |
|---|---|
| `hidden/unlabelled.csv` | Part 1 隐藏评测输入（出题方保管） |
| `hidden/label.csv` | Part 1 隐藏标签（出题方保管） |
| `outputs/gold_answers.json` | Part 2 data_qa 标准答案 |
| `scenario/scenario/` | Part 2 正式题目目录（5 个 case） |
| `test/test/` | Part 2 调试题目目录（3 个 case） |
| `Part3/case_XX_*/questions.json` | Part 3 当前 case 的问答题目 |
| `Part3/case_XX_*/gold_answer_template.json` | Part 3 标准答案模板 |
| `evaluator/part3_report_evaluator/examples/sample_report.md` | Part 3 样例报告（用于测试） |
