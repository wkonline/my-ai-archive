CONO 金蝶业务样本采集器

运行目标
Windows 7 SP1，Python 3.8.10，SQL Server 2008 R2。
本包已在开发机完成模拟测试。尚未在 Windows 7 或真实 SQL Server 上运行。
Windows 7 和 Python 3.8 已停止常规支持，请由系统负责人确认现有环境可用性。

准备
1. 确认 python 命令指向 Python 3.8.10。
2. 准备与 Python 位数一致的 SQL Server ODBC 驱动。配置模板使用
   SQL Server Native Client 10.0，实际驱动名称应与本机已安装名称一致。
   驱动需由管理员按现有环境提供。安装脚本不会安装数据库驱动。
3. 运行 install.bat 安装 pyodbc 4.0.35，并生成 config.ini。
   安装需要可用的 Python 包源。离线环境需预先准备匹配位数的安装包。
4. 在 config.ini 中填写现有只读账号的用户名。密码在运行时交互输入，
   不写入配置。账号权限由数据库管理员在程序外管理。

运行
run.bat --test-connection
run.bat --table dbo.POOrder
run.bat
run.bat --priority all

默认采集 P1 任务涉及的对象，每对象最多 20 条。可在 config.ini 调整
sample_limit，范围 1 至 1000。单表模式仅采集指定对象。程序不保证
样本按业务时间排序。对象不可见与不存在在目录结果中无法区分。
独立截取样本未命中不能证明全库关系失败。

输出
每次运行在 CONO_Kingdee_Sample_Reports 下创建独立时间目录。
samples.json 为 objects 字典，每个键为 dbo.对象，值为字段字典列表。
每对象另有 CSV，relationship_results.csv 为样本匹配结果，
collection_outcomes.json 和 collection_summary.csv 记录采集状态，
execution.log 记录执行过程。时间类型输出 ISO 格式，十进制数输出字符串，
二进制值输出 Base64。结果仅包含 09 清单中所选对象的字段。

离线分析器
若同级目录存在 CONO_Kingdee_Offline_Analyzer/analyze_samples.py，
采集完成后会调用它，结果写入 offline_analysis。使用 --no-analyze
可跳过。离线分析器未找到时，samples.json 仍可手动交给它处理。

测试
python -m unittest -v test_collector
此命令使用模拟数据库，不连接服务器。实际驱动、网络、账号权限、
SQL Server 版本兼容性及真实单据类型仍需在授权环境中验证。
本程序不修改原始分析文件。报告可能含业务资料，请按组织规定保存。

V2 说明
目录未返回对象时标为未能确认对象。Schema 不匹配时不会自动改用其他 Schema。
详细变更与模拟测试见 REPAIR_NOTES.md 和 TEST_REPORT.md。
