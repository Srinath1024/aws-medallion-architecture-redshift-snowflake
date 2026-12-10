-- Snowflake database, schemas, and warehouse setup.
-- Change warehouse sizing/settings if your account has different constraints.

CREATE DATABASE IF NOT EXISTS MEDALLION_DB;

CREATE SCHEMA IF NOT EXISTS MEDALLION_DB.STAGING;
CREATE SCHEMA IF NOT EXISTS MEDALLION_DB.GOLD;

CREATE WAREHOUSE IF NOT EXISTS MEDALLION_WH
    WAREHOUSE_SIZE = XSMALL
    AUTO_SUSPEND = 60
    AUTO_RESUME = TRUE
    INITIALLY_SUSPENDED = TRUE;

USE WAREHOUSE MEDALLION_WH;
USE DATABASE MEDALLION_DB;

-- The storage integration is created separately by an ACCOUNTADMIN.
-- This script assumes AWS_S3_INTEGRATION already exists.
