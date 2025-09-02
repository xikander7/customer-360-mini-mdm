
-- Schemas
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS mdm;
CREATE SCHEMA IF NOT EXISTS dq;

-- Staging tables
CREATE TABLE IF NOT EXISTS staging.customers_a (
  source_system TEXT DEFAULT 'A',
  source_record_id TEXT PRIMARY KEY,
  first_name TEXT, last_name TEXT, email TEXT, phone TEXT,
  address1 TEXT, address2 TEXT, city TEXT, state TEXT, postal_code TEXT, country_code TEXT,
  updated_at TIMESTAMP,
  is_email_verified BOOLEAN DEFAULT FALSE,
  is_phone_verified BOOLEAN DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS staging.customers_b (
  source_system TEXT DEFAULT 'B',
  source_record_id TEXT PRIMARY KEY,
  first_name TEXT, last_name TEXT, email TEXT, phone TEXT,
  address1 TEXT, address2 TEXT, city TEXT, state TEXT, postal_code TEXT, country_code TEXT,
  updated_at TIMESTAMP,
  is_email_verified BOOLEAN DEFAULT FALSE,
  is_phone_verified BOOLEAN DEFAULT FALSE
);

-- MDM: cluster assignments (many source → one cluster_id)
CREATE TABLE IF NOT EXISTS mdm.record_clusters (
  source_system TEXT,
  source_record_id TEXT,
  cluster_id BIGINT,
  match_probability DOUBLE PRECISION,
  PRIMARY KEY (source_system, source_record_id)
);

-- MDM: mapping from source to golden id (stable surrogate key)
CREATE TABLE IF NOT EXISTS mdm.source_to_golden (
  source_system TEXT,
  source_record_id TEXT,
  golden_customer_id BIGSERIAL,
  PRIMARY KEY (source_system, source_record_id)
);

-- MDM: golden customers SCD2
CREATE TABLE IF NOT EXISTS mdm.golden_customers (
  golden_customer_id BIGINT,
  version INT,
  valid_from TIMESTAMP,
  valid_to TIMESTAMP,
  is_current BOOLEAN,
  -- attributes
  first_name TEXT, last_name TEXT, email TEXT, phone TEXT,
  address1 TEXT, address2 TEXT, city TEXT, state TEXT, postal_code TEXT, country_code TEXT,
  trust_score DOUBLE PRECISION,
  source_record_ids JSONB,
  change_reason TEXT,
  PRIMARY KEY (golden_customer_id, version)
);

CREATE INDEX IF NOT EXISTS idx_golden_current ON mdm.golden_customers (golden_customer_id, is_current);

-- DQ results
CREATE TABLE IF NOT EXISTS dq.golden_checks (
  check_time TIMESTAMP,
  check_name TEXT,
  status TEXT,
  details JSONB
);
