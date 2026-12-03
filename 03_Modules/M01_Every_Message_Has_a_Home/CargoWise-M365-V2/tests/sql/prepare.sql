-- C5: what the CI job sql-server does before the schema, on a SQL Server container. C5 v3: the schema creates the roles
-- itself; runtime_ci.sql then adds the job's own principals to them, in place of the database users that Azure SQL
-- makes from Entra principals (docs/sql/azure-sql.v1.runtime-user.sql and role-member.sql, FROM EXTERNAL PROVIDER).
-- C5 v4 (EM19 G-F78): read-committed snapshot on, as Azure SQL Database runs it. A SQL Server container defaults to
-- locking read committed, where a missing UPDLOCK, HOLDLOCK would still pass; with row versions it would not.
IF DB_ID('emh') IS NULL CREATE DATABASE emh;
GO
ALTER DATABASE emh SET READ_COMMITTED_SNAPSHOT ON WITH ROLLBACK IMMEDIATE;
GO
IF (SELECT is_read_committed_snapshot_on FROM sys.databases WHERE name = 'emh') <> 1
  THROW 51002, 'read-committed snapshot is not on', 1;
GO
