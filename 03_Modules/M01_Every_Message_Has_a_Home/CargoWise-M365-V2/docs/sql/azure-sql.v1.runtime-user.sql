-- Every Message Has a Home, V2 · the runtime identity's database user (docs/permissions.md) · C5 v4
-- Run once per environment, after azure-sql.v1.sql and its checks, by a person in the Entra admin group of the server,
-- with sqlcmd -b and three values from the change record (docs/runbook.md, "The SQL store", step 4):
--   RUNTIME_IDENTITY   the database user's name: the identity's display name, or that name with a suffix when it is
--                      not unique in the tenant (Azure SQL needs unique names; EM20-04)
--   RUNTIME_OBJECT_ID  the object ID of the identity's service principal: the user is bound to it, not to a name
--   RUNTIME_CLIENT_ID  the identity's client ID, which the app signs in with (UID of its connection string)
-- It stops before it changes anything when the role is missing, when a principal of that name exists, or when the
-- object ID is not a GUID; afterwards it refuses unless Azure SQL bound the user to that client ID. The user takes its
-- rights from the role emh_runtime alone: read every table, insert, update the columns V2 sets, delete nothing, no DDL.
IF DATABASE_PRINCIPAL_ID('emh_runtime') IS NULL
  THROW 50001, 'the role emh_runtime is missing: apply azure-sql.v1.sql first', 1;
IF DATABASE_PRINCIPAL_ID('$(RUNTIME_IDENTITY)') IS NOT NULL
  THROW 50002, 'a database principal of that name exists: stop, and follow the runbook', 1;
IF TRY_CAST('$(RUNTIME_OBJECT_ID)' AS UNIQUEIDENTIFIER) IS NULL OR TRY_CAST('$(RUNTIME_CLIENT_ID)' AS UNIQUEIDENTIFIER) IS NULL
  THROW 50003, 'the object ID and the client ID are GUIDs', 1;
CREATE USER [$(RUNTIME_IDENTITY)] FROM EXTERNAL PROVIDER WITH OBJECT_ID = '$(RUNTIME_OBJECT_ID)';
-- For a service principal, a managed identity's included, Azure SQL keeps the application (client) ID as the SID.
IF (SELECT CAST(sid AS UNIQUEIDENTIFIER) FROM sys.database_principals WHERE name = '$(RUNTIME_IDENTITY)')
   <> CAST('$(RUNTIME_CLIENT_ID)' AS UNIQUEIDENTIFIER)
BEGIN
  DROP USER [$(RUNTIME_IDENTITY)];
  THROW 50004, 'the user is bound to another application: removed again, stop and check the identity', 1;
END;
ALTER ROLE emh_runtime ADD MEMBER [$(RUNTIME_IDENTITY)];
-- For the change record: the user, its kind, the client ID its SID carries, and its roles (emh_runtime only).
SELECT dp.name, dp.type_desc, CAST(dp.sid AS UNIQUEIDENTIFIER) AS client_id, r.name AS role_name
FROM sys.database_principals AS dp
LEFT JOIN sys.database_role_members AS m ON m.member_principal_id = dp.principal_id
LEFT JOIN sys.database_principals AS r ON r.principal_id = m.role_principal_id
WHERE dp.name = '$(RUNTIME_IDENTITY)';
