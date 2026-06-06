# 参赛者使用教程

本文档面向参赛者，说明如何基于 Dify 完成本赛题。

## 1. 你需要完成什么

最终提交物分三部分：

1. 预测 Pipeline：输入 `unlabelled.csv`，输出 `result.csv`；
2. Skills/OpenAPI 工具：实现文档问答、数据问答、数据可视化；
3. Dify 智能体应用：调用前两部分工具，生成销售额预测研究报告。

推荐最终结构：

```text
submission/
  README.md
  requirements.txt
  docker-compose.yaml
  part1_pipeline/
  part2_tools/
  part3_dify/
    dify_app_export.yml
    openapi_tools.yaml
    prompts.md
```

## 2. 本地准备

安装依赖：

```powershell
cd Competition
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

如果只是先跑 baseline：

```powershell
pip install pandas numpy fastapi uvicorn requests pyyaml matplotlib
```

## 3. 先跑通 baseline

```powershell
cd Competition
python dify_support/smoke_test.py
```

如果输出 `status: success`，说明本地数据、工具接口和评测链路是通的。

## 4. 启动参考工具服务

```powershell
python -m uvicorn dify_support.baseline_service:app --host 0.0.0.0 --port 8001
```

健康检查：

```powershell
curl http://127.0.0.1:8001/health
```

你可以先把这个 baseline 导入 Dify，确认 Dify 能调用工具，再替换成自己的实现。

## 5. 实现你的预测 Pipeline

必须实现接口：

```text
POST /predict_sales_pipeline
```

请求：

```json
{
  "input_csv_path": "hidden/unlabelled.csv",
  "output_dir": "outputs/part1",
  "train_csv_path": "source_data/train.csv"
}
```

响应：

```json
{
  "status": "success",
  "result_csv_path": "outputs/part1/result.csv",
  "row_count": 41088,
  "message": ""
}
```

`result.csv` 必须只有两列：

```csv
Id,Sales
```

要求：

- 行数与输入 `unlabelled.csv` 一致；
- `Id` 顺序不能改变；
- `Sales` 必须是非负数；
- 不能输出额外列。

## 6. 实现三个 Skills/OpenAPI 工具

必须实现：

```text
POST /doc_qa
POST /data_qa
POST /visualize
```

`doc_qa` 示例：

```json
{
  "question": "本赛题第一部分评价指标是什么？",
  "corpus_dir": "public"
}
```

`data_qa` 示例：

```json
{
  "question": "训练集中平均销售额是多少？",
  "csv_path": "source_data/train.csv"
}
```

`visualize` 示例：

```json
{
  "question": "生成销售额分布图",
  "csv_path": "source_data/train.csv",
  "output_dir": "outputs/charts"
}
```

## 7. 在 Dify 中导入工具

将 `dify_support/openapi_tools.yaml` 复制到你的提交目录并按你的服务地址修改 `servers.url`。

如果 Dify 在 Docker 中运行，而你的工具服务在宿主机运行：

```text
http://host.docker.internal:8001
```

如果 Dify 和工具服务在同一宿主机非 Docker 环境：

```text
http://127.0.0.1:8001
```

在 Dify 中导入 OpenAPI 后，应看到：

```text
predict_sales_pipeline
doc_qa
data_qa
visualize
```

## 8. 搭建 Dify Workflow

推荐节点：

1. Start：输入文件路径、输出目录、报告要求；
2. Tool：调用 `predict_sales_pipeline`；
3. Tool：调用 `doc_qa`；
4. Tool：调用 `data_qa`；
5. Tool：调用 `visualize`；
6. LLM：整合结果生成报告；
7. End：输出报告文本、文件路径和工具调用摘要。

建议在提示词中明确要求：

- 只引用工具返回的预测结果和统计结果；
- 报告必须包含任务理解、数据说明、预测方法、预测结果、问答分析、可视化分析、结论建议；
- 输出工具调用摘要，便于评测。

## 9. 导出 Dify 应用

完成 Workflow 后，在 Dify 中导出应用 DSL，放到：

```text
submission/part3_dify/dify_app_export.yml
```

同时提交：

```text
submission/part3_dify/openapi_tools.yaml
submission/part3_dify/prompts.md
submission/part3_dify/README.md
```

## 10. 本地自测

自测第一部分：

```powershell
python evaluator/eval_part1_prediction.py `
  --input-csv source_data/unlabelled.csv `
  --label-csv hidden/label.csv `
  --predict-url http://127.0.0.1:8001/predict_sales_pipeline `
  --prediction-output-dir outputs/local_part1 `
  --output-json outputs/local_part1_metrics.json
```

正式参赛包通常不会给你 `hidden/label.csv`。如果没有标签，只检查 `result.csv` 格式即可。

自测工具服务：

```powershell
curl -X POST http://127.0.0.1:8001/data_qa `
  -H "Content-Type: application/json" `
  -d "{\"question\":\"训练集中平均销售额是多少？\",\"csv_path\":\"source_data/train.csv\"}"
```

## 11. 提交前检查

提交前确认：

- 工具服务可启动；
- OpenAPI 文件中的 server URL 可被 Dify 访问；
- `predict_sales_pipeline` 能生成合法 `result.csv`；
- `doc_qa`、`data_qa`、`visualize` 都能返回 `status=success`；
- Dify Workflow 确实调用了工具，而不是只靠大模型生成；
- 已导出 `dify_app_export.yml`；
- README 写清启动命令、端口、依赖、模型文件位置。

## 12. 常见问题

如果 Dify 调不到本机工具服务，优先检查：

- Dify 是否运行在 Docker 中；
- OpenAPI server URL 是否应该使用 `host.docker.internal`；
- Windows 防火墙是否阻止 8001 端口；
- 工具服务是否绑定 `0.0.0.0` 而不是只绑定 `127.0.0.1`。

如果评测器找不到输出文件，检查：

- 响应字段是否为 `result_csv_path`；
- 输出目录是否真实存在；
- 工具服务是否有权限写入该目录；
- 是否使用了相对路径但工作目录不一致。
