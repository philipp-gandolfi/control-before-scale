-- C5 (EM16 G-F55): the prepared Azure SQL journal keeps the rules of the SQLite store. Each block must fail where it says
-- so, or the script stops with an error (sqlcmd -b). Runs after prepare.sql, docs/sql/azure-sql.v1.sql and
-- runtime_ci.sql, as sa: the probes switch to the job's users without a login (EXECUTE AS).
USE emh;
GO
SET NOCOUNT ON;
DECLARE @failures INT = 0;

-- an address in the mailbox column is refused
BEGIN TRY
  INSERT INTO dbo.fail_open_episode (mailbox, opened_at) VALUES ('clerk@example.com', SYSDATETIMEOFFSET());
  SET @failures += 1; PRINT 'accepted an address as a mailbox';
END TRY BEGIN CATCH END CATCH;

-- an episode that closes before it opened is refused
BEGIN TRY
  INSERT INTO dbo.fail_open_episode (mailbox, opened_at, closed_at) VALUES ('OCEAN-IMPORT-HOU01', '2026-11-29T14:00:00Z', '2026-11-29T13:00:00Z');
  SET @failures += 1; PRINT 'accepted an episode that ends before it starts';
END TRY BEGIN CATCH END CATCH;

-- one open episode per mailbox
INSERT INTO dbo.fail_open_episode (mailbox, opened_at) VALUES ('OCEAN-IMPORT-HOU01', '2026-11-29T14:00:00Z');
BEGIN TRY
  INSERT INTO dbo.fail_open_episode (mailbox, opened_at) VALUES ('OCEAN-IMPORT-HOU01', '2026-11-29T14:05:00Z');
  SET @failures += 1; PRINT 'accepted a second open episode';
END TRY BEGIN CATCH END CATCH;

-- a delta round's folder is a code
BEGIN TRY
  INSERT INTO dbo.delta_run (mailbox, folder, completed_at) VALUES ('OCEAN-IMPORT-HOU01', 'Inbox/Sub folder', SYSDATETIMEOFFSET());
  SET @failures += 1; PRINT 'accepted a folder that is no code';
END TRY BEGIN CATCH END CATCH;

-- the filing journal is append-only
IF OBJECT_ID('dbo.tr_filing_journal_append_only', 'TR') IS NULL BEGIN SET @failures += 1; PRINT 'no append-only trigger'; END;
IF NOT EXISTS (
  SELECT 1 FROM sys.database_permissions p JOIN sys.database_principals u ON p.grantee_principal_id = u.principal_id
  WHERE u.name = 'emh_runtime' AND p.permission_name = 'DELETE' AND p.state = 'D' AND p.major_id = OBJECT_ID('dbo.filing_journal')
) BEGIN SET @failures += 1; PRINT 'the runtime may delete from the filing journal'; END;

-- the deny is there for both: DELETE and UPDATE (the trigger is the second guard, not the only one)
IF (SELECT COUNT(*) FROM sys.database_permissions p JOIN sys.database_principals u ON p.grantee_principal_id = u.principal_id
    WHERE u.name = 'emh_runtime' AND p.state = 'D' AND p.major_id = OBJECT_ID('dbo.filing_journal')
      AND p.permission_name IN ('DELETE', 'UPDATE')) <> 2
BEGIN SET @failures += 1; PRINT 'the deny on the filing journal is not DELETE and UPDATE'; END;

-- C5 v3 and v4: the runtime role reads, inserts and updates the columns V2 sets; it deletes nothing, changes no key,
-- writes no snapshot and creates nothing. Each probe must be refused for a permission (229, 230 or 262), not by a
-- trigger or a constraint, so a missing deny cannot hide behind them (EM19 G-F78, EM20-23).
DECLARE @probes TABLE (what NVARCHAR(200), probe NVARCHAR(400));
INSERT INTO @probes VALUES
  (N'delete work items', N'DELETE FROM dbo.workitem'),
  (N'delete journal entries', N'DELETE FROM dbo.journal'),
  (N'delete thread entries', N'DELETE FROM dbo.thread_entry'),
  (N'update the filing journal', N'UPDATE dbo.filing_journal SET code = code'),
  (N'change a journal key', N'UPDATE dbo.journal SET immutable_id_hash = change_key_hash'),
  (N'change an action key', N'UPDATE dbo.action SET key_hash = key_hash'),
  (N'change the tuple of an action', N'UPDATE dbo.action SET canonical_tuple = canonical_tuple'),
  (N'replace a thread entry', N'UPDATE dbo.thread_entry SET immutable_id = immutable_id'),
  (N'change a dead letter', N'UPDATE dbo.dead_letter SET reason = reason'),
  (N'write a snapshot', N'INSERT INTO dbo.snapshot (environment, export, control) VALUES (N''fixture'', 0x00, N''{}'')'),
  (N'replace a snapshot', N'UPDATE dbo.snapshot SET control = control'),
  (N'create a table', N'CREATE TABLE dbo.emh_ci_probe (x INT)');
DECLARE @what NVARCHAR(200), @probe NVARCHAR(400);
DECLARE probes CURSOR LOCAL FAST_FORWARD FOR SELECT what, probe FROM @probes;
OPEN probes;
FETCH NEXT FROM probes INTO @what, @probe;
WHILE @@FETCH_STATUS = 0
BEGIN
  EXECUTE AS USER = 'emh_ci_runtime';
  BEGIN TRY
    EXEC (@probe);
    REVERT;
    SET @failures += 1; PRINT CONCAT('the runtime role may ', @what);
  END TRY
  BEGIN CATCH
    REVERT;
    IF ERROR_NUMBER() NOT IN (229, 230, 262)
    BEGIN SET @failures += 1; PRINT CONCAT('refused for another reason (', ERROR_NUMBER(), '): ', @what); END;
  END CATCH;
  FETCH NEXT FROM probes INTO @what, @probe;
END;
CLOSE probes;
DEALLOCATE probes;

EXECUTE AS USER = 'emh_ci_runtime';
BEGIN TRY
  INSERT INTO dbo.open_request (workitem_id, document_type) VALUES ('00000000-0000-4000-8000-00000000c1c1', 'commercial_invoice');
  UPDATE dbo.open_request SET document_type = 'packing_list' WHERE workitem_id = '00000000-0000-4000-8000-00000000c1c1';
  UPDATE dbo.action SET status = status, fence = fence, calls = calls WHERE key_hash = REPLICATE('0', 64);
  SELECT TOP (1) environment FROM dbo.snapshot;
END TRY BEGIN CATCH SET @failures += 1; PRINT CONCAT('the runtime role may not do its work: ', ERROR_MESSAGE()); END CATCH;
REVERT;

-- on-call reads the views and no table
EXECUTE AS USER = 'emh_ci_reader';
BEGIN TRY
  SELECT TOP (1) * FROM dbo.ops_progress;
  SELECT TOP (1) * FROM dbo.ops_journal;
  SELECT TOP (1) * FROM dbo.ops_actions;
  SELECT TOP (1) * FROM dbo.ops_dead_letters;
  SELECT * FROM dbo.ops_store;
END TRY BEGIN CATCH SET @failures += 1; PRINT CONCAT('on-call may not read its views: ', ERROR_MESSAGE()); END CATCH;
BEGIN TRY
  SELECT TOP (1) immutable_id FROM dbo.thread_entry;
  SET @failures += 1; PRINT 'on-call may read a table';
END TRY BEGIN CATCH END CATCH;
REVERT;

IF @failures > 0 THROW 51001, 'the T-SQL schema does not keep the rules of the SQLite store', 1;
PRINT 'the T-SQL schema keeps the rules';
GO
