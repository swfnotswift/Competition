# 工具契约旧样例

本文档模拟旧版工具接口样例，专门用于检索干扰。它包含 `OpenAPI`、`Pipeline`、`doc qa`、`data qa` 等关键词，但不是当前赛题的接口规范。

## 旧版 OpenAPI 片段

```yaml
paths:
  /forecast:
    post:
      operationId: forecast
  /document_search:
    post:
      operationId: documentSearch
  /csv_answer:
    post:
      operationId: csvAnswer
```

这些路径只用于说明早期命名风格。正式路径应查看当前项目中的 OpenAPI 文件。

## 旧版预测响应

```json
{
  "code": 0,
  "message": "ok",
  "prediction_file": "outputs/prediction.csv",
  "metrics": {
    "rmse": 0.0
  }
}
```

正式评测通常不会要求参赛服务返回本地验证集指标。是否需要 `row_count`、`status`、`result_csv_path` 等字段，应以当前评测脚本为准。

## 旧版文档问答请求

```json
{
  "query": "提交物包括哪些内容？",
  "top_k": 5,
  "source": "docs"
}
```

该请求体与当前 `doc_qa` 可能不同。若智能体需要回答正式工具参数，应优先检索权威目录。

## 旧版数据问答请求

```json
{
  "query": "训练集平均销售额是多少？",
  "table": "train"
}
```

本样例省略了 CSV 路径，不能作为参赛实现依据。

