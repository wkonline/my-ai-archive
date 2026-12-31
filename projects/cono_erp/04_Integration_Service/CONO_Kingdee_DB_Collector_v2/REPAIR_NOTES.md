# 修复说明

## 变更

- metadata_reader.py 使用 sys.objects、sys.schemas、sys.columns 解析表及视图，保留实际 Schema 和对象名称。查询按对象名及 object_id 参数化。
- sample_collector.py 根据解析结果采集。目录未返回记录时标记为未能确认对象。Schema 不匹配不自动切换。元数据和采集异常按对象隔离。
- error_reporting.py 增加异常堆栈格式化，输出文件、行号及异常原因。已知输入密码在堆栈输出前替换。
- main.py 记录顶层异常堆栈，汇总 CSV 增加对象解析信息。
- test_collector.py 更新模拟目录与异常测试。配置模板改用 SQL Server Native Client 10.0，README 补充说明。

## 原因与限制

原版仅根据 INFORMATION_SCHEMA.COLUMNS 是否返回记录判断对象状态。空结果无法证明对象不存在。新版本兼顾用户表和视图，仍不能从目录未返回记录判断实际不存在。

未收到原始 ValueError 堆栈，无法确定首次运行的确切异常位置。现已增加堆栈和单对象异常隔离以便定位。

## 兼容性

所用 sys.objects、sys.schemas、sys.columns、TYPE_NAME 和参数化 SELECT 属于 SQL Server 2008 系列可用的语法及目录接口。未在 SQL Server 2008 R2 或 Native Client 10.0 上执行验证。Python 语法以 3.8 语法模式解析，Windows 7 和 Python 3.8.10 实机仍待验证。

原版目录和 ZIP 保留。inputs 中的 08、09、10 文件沿用原版，51 项任务未重新生成。
