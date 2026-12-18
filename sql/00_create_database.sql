/* Runs against master. bankfin/deploy.py drops and recreates the database with --recreate. */
IF DB_ID(N'BankFinance') IS NULL
    CREATE DATABASE BankFinance;
GO
