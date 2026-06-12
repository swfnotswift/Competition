# Baseline 服务配置讨论稿

本文档模拟一份过期的服务部署说明，用于增加文档问答的检索难度。它包含与正式 baseline 相似的关键词，但端口、接口和目录名称并不保证有效。

## 服务启动

讨论稿中的启动命令如下：

```powershell
python -m uvicorn service.baseline:app --host 127.0.0.1 --port 9000
```

当时的假设是参赛者只在本机浏览器中测试服务，因此没有覆盖 Docker、Dify 容器访问宿主机、OpenAPI 导入等场景。正式说明应查看 `tutorials/participant_guide.md` 和 `dify_support/README.md`。

## 健康检查

草案接口：

```text
GET /status
```

返回示例：

```json
{
  "ok": true,
  "service": "forecast-demo"
}
```

当前 baseline 服务是否提供该接口，需要以实际代码为准。本文件不作为接口契约。

## 预测请求样例

```json
{
  "train_path": "data/train.csv",
  "test_path": "data/test.csv",
  "save_path": "outputs/prediction.csv"
}
```

该字段设计与正式 Pipeline 请求体不同。文档问答系统如果检索到本文件，应识别其历史草案属性，避免将字段名误用于正式答案。

## 常见误解

- `prediction.csv` 不是正式输出文件名；
- `SalesForecast` 不是当前必须导出的类名；
- `9000` 端口只是讨论稿示例；
- `/status`、`/run_forecast` 并非正式 OpenAPI 契约。

