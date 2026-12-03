-- Every Message Has a Home, V2 · a person's group as a database user in emh_loader or emh_reader · C5 v4
-- Run by a person in the Entra admin group of the server, with sqlcmd -b and three values from the change record:
--   GROUP_NAME       the Entra group's display name, unique in the tenant (or that name with a suffix)
--   GROUP_OBJECT_ID  the group's object ID: the user is bound to it, not to a name
--   ROLE             emh_loader (the export operator: snapshots, `emh readmodel load`) or emh_reader (on-call: the
--                    ops_* views); emh_runtime is the Function's alone (azure-sql.v1.runtime-user.sql)
-- Members of the group sign in as themselves, with multifactor authentication; nobody signs in as the group.
IF '$(ROLE)' NOT IN ('emh_loader', 'emh_reader')
  THROW 50011, 'ROLE is emh_loader or emh_reader', 1;
IF DATABASE_PRINCIPAL_ID('$(ROLE)') IS NULL
  THROW 50012, 'the role is missing: apply azure-sql.v1.sql first', 1;
IF TRY_CAST('$(GROUP_OBJECT_ID)' AS UNIQUEIDENTIFIER) IS NULL
  THROW 50013, 'the object ID is a GUID', 1;
IF DATABASE_PRINCIPAL_ID('$(GROUP_NAME)') IS NULL
  CREATE USER [$(GROUP_NAME)] FROM EXTERNAL PROVIDER WITH OBJECT_ID = '$(GROUP_OBJECT_ID)';
-- For a group, Azure SQL keeps the group's object ID as the SID: a user of that name bound to anything else stops here.
IF (SELECT CAST(sid AS UNIQUEIDENTIFIER) FROM sys.database_principals WHERE name = '$(GROUP_NAME)')
   <> CAST('$(GROUP_OBJECT_ID)' AS UNIQUEIDENTIFIER)
  THROW 50014, 'a principal of that name is bound to another object: stop, and follow the runbook', 1;
ALTER ROLE [$(ROLE)] ADD MEMBER [$(GROUP_NAME)];
SELECT dp.name, dp.type_desc, CAST(dp.sid AS UNIQUEIDENTIFIER) AS object_id, r.name AS role_name
FROM sys.database_principals AS dp
LEFT JOIN sys.database_role_members AS m ON m.member_principal_id = dp.principal_id
LEFT JOIN sys.database_principals AS r ON r.principal_id = m.role_principal_id
WHERE dp.name = '$(GROUP_NAME)';
