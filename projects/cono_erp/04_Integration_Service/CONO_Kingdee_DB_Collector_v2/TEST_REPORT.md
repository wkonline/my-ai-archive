# 测试报告

## 已执行

- Python 3.8 语法模式检查全部 Python 文件通过。
- unittest 模拟测试 11 项通过。
- 覆盖表和视图识别、非 dbo Schema、Schema 不匹配、目录未返回对象、元数据异常、单表失败后继续、ValueError 堆栈、空表、缺失字段、连接失败清理、关系匹配及任务清单数量。

运行方式为 python -m unittest -v test_collector。测试使用模拟数据库对象和模拟连接，不访问真实服务器。

## 尚未验证

- Windows 7 SP1 和 Python 3.8.10 实机运行。
- SQL Server 2008 R2、SQL Server Native Client 10.0 实际连接及查询行为。
- 金蝶对象的实际 Schema、对象类型及首次失败的根本原因。

目录未返回对象的模拟测试验证状态为未能确认，无法证明真实数据库中对象确实不存在。
