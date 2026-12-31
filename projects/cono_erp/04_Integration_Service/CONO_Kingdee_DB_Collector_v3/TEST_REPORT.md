# CSV 部分修复测试报告

5 项本地测试通过。覆盖目标对象字段保留、额外及缺失字段、CSV 写入失败后继续、全部采集失败时保存现有诊断结果、无效行报错。

尚未验证对象存在性、权限不足、Schema、游标字段提取及数据库异常行为。没有连接数据库或执行 SQL。Windows 7、Python 3.8.10、SQL Server 2008 R2 和 Native Client 10.0 实机均未验证。

测试命令为 python -m unittest -v test_csv_reports。
