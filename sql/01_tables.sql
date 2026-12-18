/*
    Star schema for monthly financial performance.

    Grain of both fact tables: one row per month, branch and GL account.
      - P&L accounts hold the amount for the month (a flow).
      - Balance-sheet accounts hold the month-end balance (a stock).
    All amounts are positive; dim_gl_account.line_type says how they combine
    (income, interest expense, operating expense, impairment, asset, liability).
*/
CREATE SCHEMA dw;
GO
CREATE SCHEMA rpt;
GO

CREATE TABLE dw.dim_branch
(
    branch_code VARCHAR(10)   NOT NULL CONSTRAINT pk_dim_branch PRIMARY KEY,
    branch_name NVARCHAR(100) NOT NULL,
    region      NVARCHAR(50)  NOT NULL,
    opened_date DATE          NOT NULL
);

CREATE TABLE dw.dim_gl_account
(
    gl_account_code CHAR(4)       NOT NULL CONSTRAINT pk_dim_gl_account PRIMARY KEY,
    gl_account_name NVARCHAR(100) NOT NULL,
    statement       CHAR(2)       NOT NULL CONSTRAINT ck_dim_gl_account_statement CHECK (statement IN ('PL', 'BS')),
    report_line     NVARCHAR(50)  NOT NULL,
    line_type       VARCHAR(20)   NOT NULL CONSTRAINT ck_dim_gl_account_line_type CHECK (line_type IN
                        ('Income', 'Interest expense', 'Operating expense', 'Impairment', 'Asset', 'Liability')),
    line_order      TINYINT       NOT NULL
);

CREATE TABLE dw.dim_date
(
    [date]       DATE       NOT NULL CONSTRAINT pk_dim_date PRIMARY KEY,
    [year]       SMALLINT   NOT NULL,
    [quarter]    CHAR(2)    NOT NULL,
    month_number TINYINT    NOT NULL,
    month_name   CHAR(3)    NOT NULL,
    year_month   CHAR(7)    NOT NULL,
    month_start  DATE       NOT NULL
);

CREATE TABLE dw.fact_gl_actual
(
    month_start     DATE           NOT NULL CONSTRAINT fk_fact_gl_actual_date REFERENCES dw.dim_date ([date]),
    branch_code     VARCHAR(10)    NOT NULL CONSTRAINT fk_fact_gl_actual_branch REFERENCES dw.dim_branch (branch_code),
    gl_account_code CHAR(4)        NOT NULL CONSTRAINT fk_fact_gl_actual_account REFERENCES dw.dim_gl_account (gl_account_code),
    amount          DECIMAL(18, 2) NOT NULL,
    CONSTRAINT pk_fact_gl_actual PRIMARY KEY (month_start, branch_code, gl_account_code),
    CONSTRAINT ck_fact_gl_actual_month_start CHECK (DAY(month_start) = 1)
);

CREATE TABLE dw.fact_budget
(
    month_start     DATE           NOT NULL CONSTRAINT fk_fact_budget_date REFERENCES dw.dim_date ([date]),
    branch_code     VARCHAR(10)    NOT NULL CONSTRAINT fk_fact_budget_branch REFERENCES dw.dim_branch (branch_code),
    gl_account_code CHAR(4)        NOT NULL CONSTRAINT fk_fact_budget_account REFERENCES dw.dim_gl_account (gl_account_code),
    amount          DECIMAL(18, 2) NOT NULL,
    CONSTRAINT pk_fact_budget PRIMARY KEY (month_start, branch_code, gl_account_code),
    CONSTRAINT ck_fact_budget_month_start CHECK (DAY(month_start) = 1)
);
GO

/*
    Reloads every table from the CSV files in @data_path.
    CHECK_CONSTRAINTS makes BULK INSERT enforce the foreign keys and checks above,
    so a fact row for an unknown branch or account stops the load.
*/
CREATE OR ALTER PROCEDURE dw.usp_load_from_csv
    @data_path NVARCHAR(400)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    DECLARE @tables TABLE (load_order INT, table_name SYSNAME, file_name NVARCHAR(100));
    INSERT @tables VALUES
        (1, N'dw.dim_branch', N'dim_branch.csv'),
        (2, N'dw.dim_gl_account', N'dim_gl_account.csv'),
        (3, N'dw.dim_date', N'dim_date.csv'),
        (4, N'dw.fact_gl_actual', N'fact_gl_actual.csv'),
        (5, N'dw.fact_budget', N'fact_budget.csv');

    BEGIN TRANSACTION;

    DELETE dw.fact_gl_actual;
    DELETE dw.fact_budget;
    DELETE dw.dim_date;
    DELETE dw.dim_gl_account;
    DELETE dw.dim_branch;

    DECLARE @order INT = 1, @table SYSNAME, @file NVARCHAR(500), @sql NVARCHAR(MAX);
    WHILE @order <= 5
    BEGIN
        SELECT @table = table_name, @file = @data_path + N'/' + file_name FROM @tables WHERE load_order = @order;
        SET @sql = N'BULK INSERT ' + QUOTENAME(PARSENAME(@table, 2)) + N'.' + QUOTENAME(PARSENAME(@table, 1)) +
                   N' FROM ''' + REPLACE(@file, N'''', N'''''') + N'''' +
                   N' WITH (FORMAT = ''CSV'', FIRSTROW = 2, ROWTERMINATOR = ''0x0a'', CHECK_CONSTRAINTS, TABLOCK);';
        EXEC sys.sp_executesql @sql;
        SET @order += 1;
    END;

    COMMIT TRANSACTION;
END;
GO
