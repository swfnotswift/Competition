# 固定答案文件夹协议 1.0

文件和目录名称区分大小写。除报告外，不接受其他文件名替代。

## submission.json

```json
{
  "format_version": "1.0",
  "participant_id": "team-001",
  "created_at": "2026-07-14T12:00:00+08:00"
}
```

`participant_id` 必须非空。`created_at` 用于审计，可省略。

## part1/result.csv

```csv
Id,Sales
1,4202.0
2,4926.0
```

必须满足原接口规范：

- 列严格为 `Id,Sales`；
- 行数和 Id 顺序与评测输入一致；
- Sales 为有限非负数。

## part2/answers.json

```json
{
  "format_version": "1.0",
  "answers": [
    {
      "task_id": "case_01_easy_doc_qa",
      "result": {
        "status": "success",
        "answer": "工具返回的答案"
      }
    },
    {
      "task_id": "case_01_easy_data_qa",
      "result": {
        "status": "success",
        "answer": "可读答案",
        "calculation": "计算过程",
        "result": {
          "max_sales_row": {
            "Id": 1,
            "Store": 1,
            "Date": "2015-01-01",
            "Sales": 10000
          }
        }
      }
    }
  ]
}
```

`result` 必须保留原 `doc_qa` 或 `data_qa` 接口的响应结构。重复的 `task_id` 会导致提交校验失败；缺失任务按调用失败计 0 分；额外 task ID 会记录在结果中但不计分。

## part3/report.*

按以下优先顺序查找一个报告：

1. `report.md`
2. `report.docx`
3. `report.txt`

报告章节和内容要求不变。

## part3/run_log.json

推荐格式：

```json
{
  "format_version": "1.0",
  "tool_calls": [
    {"tool": "predict_sales_pipeline", "status": "success", "input": {}, "output": {}},
    {"tool": "doc_qa", "status": "success", "input": {}, "output": {}},
    {"tool": "data_qa", "status": "success", "input": {}, "output": {}}
  ]
}
```

文件可以缺失，但 Part 3 的工具调用日志检查会受到影响。

