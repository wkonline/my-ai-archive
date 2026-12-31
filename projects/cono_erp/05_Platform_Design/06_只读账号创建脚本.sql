/* ============================================================================
   CONO ERP 集成平台 —— 金蝶账套只读账号创建脚本

   用途：给数据集成平台创建一个"能读数据、能看表结构、绝对写不了"的账号
   执行身份：sysadmin 或 securityadmin
   影响范围：只新增登录名和数据库用户，不修改任何业务数据、不改动现有对象
   目标实例：192.168.1.201  （SQL Server 2008 R2）
   目标账套：AIS20240315112719

   语法按 SQL Server 2008 R2 编写：
   - 用 sp_addrolemember，而不是 ALTER ROLE ... ADD MEMBER（2012+ 才支持）
   - 用 IF EXISTS 判断，而不是 DROP ... IF EXISTS（2016+ 才支持）

   执行前请把下面三处改成实际值：
     1. 密码
     2. 数据库名（若不是 AIS20240315112719）
     3. 账号名（默认 cono_erp_ro，与程序默认值一致）
   ============================================================================ */

/* ---------------------------------------------------------------------------
   第 0 步：确认实例允许 SQL 账号登录
   返回 1 = 混合认证（可用），返回 0 = 仅 Windows 认证（见文件末尾替代方案）
   --------------------------------------------------------------------------- */
SELECT SERVERPROPERTY('IsIntegratedSecurityOnly') AS only_windows_auth;
GO

USE master;
GO

/* ---------------------------------------------------------------------------
   第 1 步：清理同名旧账号（可选，仅当之前建过且状态不明时执行）
   注意：若该登录名拥有作业、凭据或数据库对象，DROP 会失败，
         先转移所有权再删。不确定就跳过本步，直接改名新建。
   --------------------------------------------------------------------------- */
IF EXISTS (SELECT 1 FROM sys.server_principals WHERE name = 'cono_erp_ro')
BEGIN
    PRINT '发现同名登录名，正在删除 ...';
    DROP LOGIN [cono_erp_ro];
    PRINT '已删除';
END
ELSE
    PRINT '没有同名登录名，跳过';
GO

/* ---------------------------------------------------------------------------
   第 2 步：创建登录名

   CHECK_POLICY = ON    ：密码必须满足 Windows 密码策略（推荐）
   CHECK_EXPIRATION = OFF：密码永不过期。集成平台是无人值守服务，
                          密码到期会导致同步静默中断，必须关掉
   DEFAULT_DATABASE     ：登录后默认进入金蝶账套，避免误操作 master
   --------------------------------------------------------------------------- */
CREATE LOGIN [cono_erp_ro]
    WITH PASSWORD = N'在此填写强密码至少12位含大小写数字',
         CHECK_POLICY = ON,
         CHECK_EXPIRATION = OFF,
         DEFAULT_DATABASE = [AIS20240315112719];
GO

/* 若服务器密码策略过严导致创建失败，可临时改为：
   CREATE LOGIN [cono_erp_ro] WITH PASSWORD = N'...', CHECK_POLICY = OFF,
       DEFAULT_DATABASE = [AIS20240315112719];
   但之后请自行确保密码强度。 */

USE [AIS20240315112719];
GO

/* ---------------------------------------------------------------------------
   第 3 步：创建数据库用户，并授予只读权限
   --------------------------------------------------------------------------- */
IF EXISTS (SELECT 1 FROM sys.database_principals WHERE name = 'cono_erp_ro')
BEGIN
    PRINT '发现同名数据库用户，正在删除 ...';
    DROP USER [cono_erp_ro];
END
GO

CREATE USER [cono_erp_ro] FOR LOGIN [cono_erp_ro] WITH DEFAULT_SCHEMA = [dbo];
GO

/* 读所有业务表和视图 —— 同步程序需要读数据 */
EXEC sp_addrolemember 'db_datareader', 'cono_erp_ro';
GO

/* 读元数据（sys.objects / sys.columns / sys.indexes 等）—— 核对表结构需要
   没有这一条，程序查 sys.schemas 会报 229 权限拒绝 */
GRANT VIEW DEFINITION TO [cono_erp_ro];
GO

/* ---------------------------------------------------------------------------
   第 4 步：显式拒绝写操作（双保险）

   db_datareader 本身不含写权限，但显式 DENY 可以防止将来有人误把它
   加进 db_owner / db_datawriter 之类的角色。DENY 优先级高于 GRANT。
   --------------------------------------------------------------------------- */
DENY INSERT, UPDATE, DELETE, ALTER, TAKE OWNERSHIP TO [cono_erp_ro];
GO

/* ---------------------------------------------------------------------------
   第 5 步：验证权限快照

   期望结果：is_datareader=1, can_select=1, can_view_definition=1
             其余全部为 0
   --------------------------------------------------------------------------- */
SELECT IS_MEMBER('db_owner')                                        AS is_db_owner,
       IS_MEMBER('sysadmin')                                        AS is_sysadmin,
       IS_MEMBER('db_datareader')                                   AS is_datareader,
       IS_MEMBER('db_datawriter')                                   AS is_datawriter,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'SELECT')           AS can_select,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'INSERT')           AS can_insert,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'UPDATE')           AS can_update,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'DELETE')           AS can_delete,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'ALTER')            AS can_alter,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'CREATE TABLE')     AS can_create_table,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'VIEW DEFINITION')  AS can_view_definition;
GO

/* ---------------------------------------------------------------------------
   第 6 步：验证元数据可读、业务表可读

   三条都应返回数字或数据，不能报「拒绝了对对象 ... 的 SELECT 权限」
   --------------------------------------------------------------------------- */
SELECT COUNT(*) AS object_count FROM sys.objects WHERE is_ms_shipped = 0;
SELECT COUNT(*) AS table_count  FROM sys.tables;
SELECT COUNT(*) AS column_count FROM sys.columns;
SELECT TOP 5 name FROM sys.tables ORDER BY name;
GO

/* ---------------------------------------------------------------------------
   第 7 步：以新账号实测连接（可选，DBA 用 SQLCMD 验证）

   sqlcmd -S 192.168.1.201 -U cono_erp_ro -P <密码> -d AIS20240315112719 ^
          -Q "SELECT COUNT(*) FROM dbo.t_ICItemCore;"

   能返回数字即成功。
   --------------------------------------------------------------------------- */


/* ============================================================================
   替代方案：若实例仅允许 Windows 认证（第 0 步返回 1）

   用域账号或本机账号，程序侧改用 Windows 集成认证，配置里不写用户名密码：

   CREATE LOGIN [DOMAIN\svc_cono_erp] FROM WINDOWS
       WITH DEFAULT_DATABASE = [AIS20240315112719];
   GO

   USE [AIS20240315112719];
   CREATE USER [DOMAIN\svc_cono_erp] FOR LOGIN [DOMAIN\svc_cono_erp];
   EXEC sp_addrolemember 'db_datareader', 'DOMAIN\svc_cono_erp';
   GRANT VIEW DEFINITION TO [DOMAIN\svc_cono_erp];
   GO

   这种方式更安全（无密码可泄露），但要求运行服务的机器与账号在同一域内。
   ============================================================================ */
