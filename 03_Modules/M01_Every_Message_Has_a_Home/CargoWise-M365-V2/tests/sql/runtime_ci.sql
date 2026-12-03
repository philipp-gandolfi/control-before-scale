-- The CI job's principals, so each test runs with one role's rights only. The password comes from the job (sqlcmd -v
-- CI_PASSWORD=...), derived from the run, never a secret of the repository.
-- - emh_ci, a login for the conformance suite (tests/store): emh_runtime, and emh_loader for the snapshot tests, since
--   the runtime itself only reads snapshots (C5 v4, EM20-10);
-- - emh_ci_runtime and emh_ci_reader, users without a login, for the checks of schema_test.sql (EXECUTE AS): the
--   runtime's rights alone, and on-call's (C5 v4, EM20-11, EM20-23).
CREATE LOGIN emh_ci WITH PASSWORD = '$(CI_PASSWORD)', CHECK_POLICY = OFF;
GO
USE emh;
GO
CREATE USER emh_ci FOR LOGIN emh_ci;
ALTER ROLE emh_runtime ADD MEMBER emh_ci;
ALTER ROLE emh_loader ADD MEMBER emh_ci;
CREATE USER emh_ci_runtime WITHOUT LOGIN;
ALTER ROLE emh_runtime ADD MEMBER emh_ci_runtime;
CREATE USER emh_ci_reader WITHOUT LOGIN;
ALTER ROLE emh_reader ADD MEMBER emh_ci_reader;
GO
