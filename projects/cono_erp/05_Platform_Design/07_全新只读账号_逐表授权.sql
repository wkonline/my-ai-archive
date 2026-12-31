/* ============================================================================
   CONO ERP 集成平台 —— 全新只读账号（一次性建好并验证）

   账号名：cono_erp_reader（生产使用的正式只读账号）
   历史账号：cono_erp_ro / cono_reader 曾误入 db_denydatareader 角色，
             问题已修复，但该账号有历史包袱，仅作备用
   执行身份：sysadmin 或数据库所有者
   影响范围：只新增登录名、用户和授权，不修改任何业务数据

   为什么逐表授权：该账套兼容级别为 80（SQL Server 2000 语义），
   库级 GRANT SELECT 与 db_datareader 角色均不生效，只有对象级授权有效。

   使用方式：全选整个脚本，按 F5。每一步都有 PRINT，按顺序看输出。
   ============================================================================ */

USE master;
GO

/* ---------------------------------------------------------------------------
   第 1 步：清理同名对象（若不存在则跳过）
   --------------------------------------------------------------------------- */
IF EXISTS (SELECT 1 FROM sys.server_principals WHERE name = 'cono_erp_reader')
BEGIN
    PRINT '1) 发现同名登录名，先删除';
    -- 先解除数据库用户映射，否则 DROP LOGIN 会因用户仍存在而失败
    IF EXISTS (SELECT 1 FROM [AIS20240315112719].sys.database_principals
               WHERE name = 'cono_erp_reader')
    BEGIN
        USE [AIS20240315112719];
        DROP USER [cono_erp_reader];
        USE master;
    END
    DROP LOGIN [cono_erp_reader];
END
ELSE
    PRINT '1) 无同名登录名，跳过清理';
GO

/* ---------------------------------------------------------------------------
   第 2 步：创建登录名
   CHECK_EXPIRATION = OFF 必须关：无人值守服务的密码过期会导致同步静默停止
   --------------------------------------------------------------------------- */
CREATE LOGIN [cono_erp_reader]
    WITH PASSWORD = N'CHANGE_ME_Cono2026!x',
         CHECK_POLICY = ON,
         CHECK_EXPIRATION = OFF,
         DEFAULT_DATABASE = [AIS20240315112719];
PRINT '2) 登录名 cono_erp_reader 创建完成';
GO

/* ---------------------------------------------------------------------------
   第 3 步：创建数据库用户
   --------------------------------------------------------------------------- */
USE [AIS20240315112719];
GO
CREATE USER [cono_erp_reader] FOR LOGIN [cono_erp_reader] WITH DEFAULT_SCHEMA = [dbo];
PRINT '3) 数据库用户 cono_erp_reader 创建完成';
GO

/* ---------------------------------------------------------------------------
   第 4 步：授予读元数据权限（库级，该级别下有效）
   --------------------------------------------------------------------------- */
GRANT VIEW DEFINITION TO [cono_erp_reader];
PRINT '4) 已授予 VIEW DEFINITION';
GO

/* ---------------------------------------------------------------------------
   第 5 步：逐表授予读数据权限（22 张表）
   --------------------------------------------------------------------------- */
GRANT SELECT ON dbo.t_ICItemCore TO [cono_erp_reader];
GRANT SELECT ON dbo.t_ICItemBase TO [cono_erp_reader];
GRANT SELECT ON dbo.t_ICItemPlan TO [cono_erp_reader];
GRANT SELECT ON dbo.t_ICItemMaterial TO [cono_erp_reader];
GRANT SELECT ON dbo.t_ICItemDesign TO [cono_erp_reader];
GRANT SELECT ON dbo.t_ICItemQuality TO [cono_erp_reader];
GRANT SELECT ON dbo.t_ICItemStandard TO [cono_erp_reader];
GRANT SELECT ON dbo.t_ICItemCustom TO [cono_erp_reader];
GRANT SELECT ON dbo.t_Organization TO [cono_erp_reader];
GRANT SELECT ON dbo.t_Supplier TO [cono_erp_reader];
GRANT SELECT ON dbo.t_Stock TO [cono_erp_reader];
GRANT SELECT ON dbo.t_StockPlace TO [cono_erp_reader];
GRANT SELECT ON dbo.t_StockPlaceGroup TO [cono_erp_reader];
GRANT SELECT ON dbo.t_MeasureUnit TO [cono_erp_reader];
GRANT SELECT ON dbo.t_ItemClass TO [cono_erp_reader];
GRANT SELECT ON dbo.t_Department TO [cono_erp_reader];
GRANT SELECT ON dbo.t_Emp TO [cono_erp_reader];
GRANT SELECT ON dbo.t_Currency TO [cono_erp_reader];
GRANT SELECT ON dbo.ICInventory TO [cono_erp_reader];
GRANT SELECT ON dbo.ICInvBal TO [cono_erp_reader];
GRANT SELECT ON dbo.SEOrder TO [cono_erp_reader];
GRANT SELECT ON dbo.SEOrderEntry TO [cono_erp_reader];
PRINT '5) 已逐表授予 SELECT（22 张表）';
GO

/* ---------------------------------------------------------------------------
   第 6 步：确认授权落库
   --------------------------------------------------------------------------- */
SELECT dp.name AS 主体, COUNT(*) AS 权限条数
FROM sys.database_permissions p
JOIN sys.database_principals dp ON dp.principal_id = p.grantee_principal_id
WHERE dp.name = 'cono_erp_reader'
GROUP BY dp.name;
GO

/* ---------------------------------------------------------------------------
   第 7 步：以新账号身份实测（关键一步）
   --------------------------------------------------------------------------- */
EXECUTE AS LOGIN = 'cono_erp_reader';
GO
PRINT '7) 当前身份：' + SUSER_SNAME() + ' / ' + USER_NAME();

SELECT permission_name AS 有效权限
FROM fn_my_permissions('dbo.t_ICItemCore', 'OBJECT');
GO

BEGIN TRY
    SELECT TOP 1 FItemID AS 读到的主键 FROM dbo.t_ICItemCore;
    PRINT '7) 结果：成功读到数据';
END TRY
BEGIN CATCH
    PRINT '7) 结果：读取失败 -> ' + ERROR_MESSAGE();
END CATCH
GO
REVERT;
GO

/* ---------------------------------------------------------------------------
   第 8 步：程序侧验证
   probe.bat --user cono_erp_reader
   --------------------------------------------------------------------------- */
