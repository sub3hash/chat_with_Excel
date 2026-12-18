-- Creates the two BigQuery datasets and their empty tables for Matrix Assistant. Safe to run again.
-- Run: bq query --project_id=YOUR_PROJECT --location=asia-south1 --use_legacy_sql=false < create_tables.sql
-- "in_" is the country code for India. For another country, replace it and run the script again.
-- If you change a dataset name or the location, change it in .env too.

-- 1. product_matrix: the mother matrix and cross category
CREATE SCHEMA IF NOT EXISTS product_matrix OPTIONS (location = 'asia-south1');

-- One row per product class. av_table, first_row and last_row tell the agent where the details are.
CREATE TABLE IF NOT EXISTS product_matrix.in_mother_matrix (
  product_segment STRING OPTIONS (description = 'Product segment, such as Laundry'),
  product_class   STRING OPTIONS (description = 'Product class, such as Dryers'),
  link_to_av      STRING OPTIONS (description = 'AV file name shown in Excel, such as AV_Laundry.xlsx'),
  frequency       STRING OPTIONS (description = 'Frequency, such as Monthly'),
  index_row       INT64  OPTIONS (description = 'Row in the AV file where this class starts'),
  excel_row       INT64  OPTIONS (description = 'Row in the Mother Matrix sheet'),
  av_table        STRING OPTIONS (description = 'Table in product_av that holds the AV file, such as in_av_laundry'),
  first_row       INT64  OPTIONS (description = 'First excel_row of this class in av_table'),
  last_row        INT64  OPTIONS (description = 'Last excel_row of this class in av_table')
);

-- How two product classes compare on a shared attribute.
CREATE TABLE IF NOT EXISTS product_matrix.in_cross_category (
  attribute       STRING OPTIONS (description = 'Shared attribute, such as Capacity'),
  product_class_1 STRING,
  product_class_2 STRING,
  relationship    STRING OPTIONS (description = 'Such as Same unit or Not comparable'),
  remarks         STRING,
  excel_row       INT64  OPTIONS (description = 'Row in the Cross Category sheet')
);

-- 2. product_av: one table per AV file
CREATE SCHEMA IF NOT EXISTS product_av OPTIONS (location = 'asia-south1');

-- The table name is the file name in lower case: IN_AV_Home_Care.xlsx is in_av_home_care.
-- Change this list and the columns to match your own AV files.
FOR av IN (
  SELECT name FROM UNNEST([
    'in_av_electronics', 'in_av_home_care', 'in_av_home_comfort',
    'in_av_kitchen_appliances', 'in_av_laundry', 'in_av_personal_care'
  ]) AS name
)
DO
  EXECUTE IMMEDIATE FORMAT("""
    CREATE TABLE IF NOT EXISTS product_av.%s (
      product_class     STRING,
      attribute         STRING,
      value             STRING,
      unit              STRING,
      mandatory         STRING,
      product_count     INT64,
      share_of_products FLOAT64 OPTIONS (description = 'Percent, from 0 to 100'),
      last_updated      TIMESTAMP,
      excel_row         INT64 OPTIONS (description = 'Row in the AV file')
    )""", av.name);
END FOR;
