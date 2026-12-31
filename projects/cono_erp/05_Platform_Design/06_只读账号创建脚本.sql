/* ============================================================================
   CONO ERP 集成平台 —— 金蝶账套只读账号：诊断、修复、新建

   用途：给数据集成平台准备一个"能读数据、能看表结构、绝对写不了"的账号
   执行身份：sysadmin 或 securityadmin
   影响范围：只涉及登录名/用户/权限，不修改任何业务数据、不改动业务对象
   目标实例：192.168.1.201  （SQL Server 2008 R2）
   目标账套：AIS20240315112719

   ----------------------------------------------------------------------------
   重要背景：登录名 ≠ 数据库用户名

   这台机器上的实际映射是：
       登录名 cono_erp_ro  →  数据库用户 cono_reader

   程序连接时用登录名，SQL Server 自动找到对应的数据库用户。
   授权时必须对【数据库用户名】授权，写登录名会报：
       15151 无法对用户 'cono_erp_ro' 执行查找，因为它不存在

   ----------------------------------------------------------------------------
   语法按 SQL Server 2008 R2 编写：
   - 用 sp_addrolemember，而不是 ALTER ROLE ... ADD MEMBER（2012+ 才支持）
   - 用 IF EXISTS 判断，而不是 DROP ... IF EXISTS（2016+ 才支持）

   使用方式：全选整个脚本再按 F5。不要只选中某一段执行，
             否则会跳过前置步骤，报错行号也对不上。
   ============================================================================ */


/* ============================================================================
   第 0 步：诊断 —— 先搞清楚现状，不要急着改
   ============================================================================ */

USE master;
GO

-- 0.1 实例认证模式：1 = 仅 Windows 认证（SQL 账号无法登录），0 = 混合认证
SELECT SERVERPROPERTY('IsIntegratedSecurityOnly') AS only_windows_auth;
GO

-- 0.2 登录名 → 数据库用户名 的映射关系
SELECT sp.name        AS login_name,
       sp.type_desc   AS login_type,
       sp.is_disabled AS login_disabled,
       dp.name        AS db_user_name,
       dp.type_desc   AS db_user_type
FROM sys.server_principals sp
LEFT JOIN [AIS20240315112719].sys.database_principals dp ON dp.sid = sp.sid
WHERE sp.name IN ('cono_erp_ro', 'cono_erp_sync');
GO

USE [AIS20240315112719];
GO

-- 0.3 该数据库用户当前的角色成员关系
SELECT u.name AS db_user, r.name AS role_name
FROM sys.database_role_members rm
JOIN sys.database_principals r ON r.principal_id = rm.role_principal_id
JOIN sys.database_principals u ON u.principal_id = rm.member_principal_id
WHERE u.name = 'cono_reader';
GO

-- 0.4 该数据库用户的显式授权/拒绝记录
SELECT class_desc, permission_name, state_desc
FROM sys.database_permissions
WHERE grantee_principal_id = USER_ID('cono_reader')
ORDER BY state_desc, permission_name;
GO

-- 0.5 以该用户身份实测权限（最准，比看角色列表可靠）
EXECUTE AS USER = 'cono_reader';
SELECT IS_MEMBER('db_owner')                                       AS is_db_owner,
       IS_MEMBER('db_datareader')                                  AS is_datareader,
       IS_MEMBER('db_datawriter')                                  AS is_datawriter,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'SELECT')          AS can_select,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'VIEW DEFINITION') AS can_view_definition,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'INSERT')          AS can_insert,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'UPDATE')          AS can_update,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'DELETE')          AS can_delete,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'ALTER')           AS can_alter;
REVERT;
GO


/* ============================================================================
   方案 A：修复现有账号（推荐，改动最小）

   适用：登录名 cono_erp_ro / 数据库用户 cono_reader 已经存在，
         只是缺少 VIEW DEFINITION（读表结构）权限。

   2026-12-31 首次探测报的就是这个：
       42000 拒绝了对对象 'schemas' 的 SELECT 权限 (229)
   ============================================================================ */

USE [AIS20240315112719];
GO

-- A.1 确保有读数据的角色（已是成员时跳过，不报错）
IF NOT EXISTS (
    SELECT 1
    FROM sys.database_role_members rm
    JOIN sys.database_principals r ON r.principal_id = rm.role_principal_id
    JOIN sys.database_principals u ON u.principal_id = rm.member_principal_id
    WHERE r.name = 'db_datareader' AND u.name = 'cono_reader')
BEGIN
    EXEC sp_addrolemember 'db_datareader', 'cono_reader';
    PRINT '已把 cono_reader 加入 db_datareader';
END
ELSE
    PRINT 'cono_reader 已在 db_datareader 中';
GO

-- A.2 授予读元数据的权限（读 sys.objects / sys.columns / sys.indexes 必需）
GRANT VIEW DEFINITION TO cono_reader;
PRINT '已授予 cono_reader VIEW DEFINITION';
GO

-- A.3 显式拒绝写操作（双保险：将来误加进高权限角色也写不了）
DENY INSERT, UPDATE, DELETE, ALTER, TAKE OWNERSHIP TO cono_reader;
PRINT '已拒绝 cono_reader 的写操作';
GO

-- A.4 复测
EXECUTE AS USER = 'cono_reader';
SELECT IS_MEMBER('db_datareader')                                  AS is_datareader,
       IS_MEMBER('db_owner')                                       AS is_db_owner,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'VIEW DEFINITION') AS can_view_definition,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'INSERT')          AS can_insert,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'ALTER')           AS can_alter;
REVERT;
GO

-- A.5 元数据可读性验证：三条都应返回数字，不能报 229
SELECT COUNT(*) AS object_count FROM sys.objects WHERE is_ms_shipped = 0;
SELECT COUNT(*) AS table_count  FROM sys.tables;
SELECT COUNT(*) AS column_count FROM sys.columns;
GO


/* ============================================================================
   方案 B：新建独立账号（仅当方案 A 不可用，或希望与旧账号彻底隔离）

   账号名用 cono_erp_sync，避免与现有 cono_erp_ro / cono_reader 纠缠。
   建好后程序加参数：probe.bat --user cono_erp_sync
   ============================================================================ */

/*
USE master;
GO

CREATE LOGIN cono_erp_sync
    WITH PASSWORD = N'在此填写强密码至少12位含大小写数字',
         CHECK_POLICY = ON,
         CHECK_EXPIRATION = OFF,
         DEFAULT_DATABASE = [AIS20240315112719];
GO

USE [AIS20240315112719];
GO

CREATE USER cono_erp_sync FOR LOGIN cono_erp_sync WITH DEFAULT_SCHEMA = dbo;
GO

EXEC sp_addrolemember 'db_datareader', 'cono_erp_sync';
GRANT VIEW DEFINITION TO cono_erp_sync;
DENY INSERT, UPDATE, DELETE, ALTER, TAKE OWNERSHIP TO cono_erp_sync;
GO

EXECUTE AS USER = 'cono_erp_sync';
SELECT IS_MEMBER('db_datareader')                                  AS is_datareader,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'VIEW DEFINITION') AS can_view_definition,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'INSERT')          AS can_insert;
REVERT;
GO
*/



/* ============================================================================
   注意：生产环境请优先使用 07_全新只读账号_逐表授权.sql 中的 cono_erp_reader。
   本脚本面向历史账号 cono_erp_ro / cono_reader，保留作为备用与参考。

   方案 C：逐表授权（库级授权不生效时的最终手段）

   2026-12-31 实测：cono_reader 持有数据库级 SELECT、VIEW DEFINITION，
   无任何 DENY，登录映射正确，但 SELECT 业务表仍报 229。
   该库兼容级别为 80（SQL Server 2000 语义），权限按对象所有者解析，
   库级授权未必覆盖。逐表授权可绕开所有层级解析问题。

   额外好处：权限范围恰好是集成平台需要的表，比库级 SELECT 更符合最小权限。
   新增实体时，同步在本节追加对应 GRANT。
   ============================================================================ */

USE [AIS20240315112719];
GO

GRANT SELECT ON dbo.t_ICItemCore TO cono_reader;
GRANT SELECT ON dbo.t_ICItemBase TO cono_reader;
GRANT SELECT ON dbo.t_ICItemPlan TO cono_reader;
GRANT SELECT ON dbo.t_ICItemMaterial TO cono_reader;
GRANT SELECT ON dbo.t_ICItemDesign TO cono_reader;
GRANT SELECT ON dbo.t_ICItemQuality TO cono_reader;
GRANT SELECT ON dbo.t_ICItemStandard TO cono_reader;
GRANT SELECT ON dbo.t_ICItemCustom TO cono_reader;
GRANT SELECT ON dbo.t_Organization TO cono_reader;
GRANT SELECT ON dbo.t_Supplier TO cono_reader;
GRANT SELECT ON dbo.t_Stock TO cono_reader;
GRANT SELECT ON dbo.t_StockPlace TO cono_reader;
GRANT SELECT ON dbo.t_StockPlaceGroup TO cono_reader;
GRANT SELECT ON dbo.t_MeasureUnit TO cono_reader;
GRANT SELECT ON dbo.t_ItemClass TO cono_reader;
GRANT SELECT ON dbo.t_Department TO cono_reader;
GRANT SELECT ON dbo.t_Emp TO cono_reader;
GRANT SELECT ON dbo.t_Currency TO cono_reader;
GRANT SELECT ON dbo.ICInventory TO cono_reader;
GRANT SELECT ON dbo.ICInvBal TO cono_reader;
GRANT SELECT ON dbo.SEOrder TO cono_reader;
GRANT SELECT ON dbo.SEOrderEntry TO cono_reader;
GO

-- 验证：以真实登录身份执行
EXECUTE AS LOGIN = 'cono_erp_ro';
GO
SELECT TOP 1 FItemID FROM dbo.t_ICItemCore;
GO
REVERT;
GO

/* ============================================================================
   附录：几个容易踩的坑

   1. CHECK_EXPIRATION = OFF 必须加。
      集成平台是无人值守服务，密码到期那天同步会静默停止——
      不报错、不告警，数据就是不更新。这类故障最难查。

   2. 不要给 sa 或 db_owner。
      程序启动时会自检，发现是 db_owner/sysadmin 会拒绝启动
      （除非显式加 --allow-admin，那只是临时探测用）。

   3. 2008 R2 不支持 ALTER ROLE ... ADD MEMBER。
      那是 2012+ 的语法，用了直接报语法错误。必须用 sp_addrolemember。

   4. 若实例仅允许 Windows 认证（第 0.1 步返回 1），SQL 账号无法登录，
      改用域账号：
         CREATE LOGIN [DOMAIN\svc_cono_erp] FROM WINDOWS
             WITH DEFAULT_DATABASE = [AIS20240315112719];
         USE [AIS20240315112719];
         CREATE USER [DOMAIN\svc_cono_erp] FOR LOGIN [DOMAIN\svc_cono_erp];
         EXEC sp_addrolemember 'db_datareader', 'DOMAIN\svc_cono_erp';
         GRANT VIEW DEFINITION TO [DOMAIN\svc_cono_erp];

   5. 密码只放在环境变量里，不写进配置文件、不进版本库：
         set CONO_ERP_SOURCE_PASSWORD=<密码>
         probe.bat --user cono_erp_ro --password-env CONO_ERP_SOURCE_PASSWORD
   ============================================================================ */
