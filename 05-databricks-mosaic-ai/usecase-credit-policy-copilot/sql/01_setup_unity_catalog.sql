-- =============================================================================
-- Databricks Free Edition Setup: FinTech Credit & Policy Copilot
-- Run this script in Databricks SQL Editor (2X-Small Serverless SQL Warehouse).
-- Uses 100% synthetic records and mock underwriting rules.
-- =============================================================================

CREATE SCHEMA IF NOT EXISTS workspace.credit_copilot;
USE CATALOG workspace;
USE SCHEMA credit_copilot;

-- 1. Structured Applicant Table (Unity Catalog Delta Table)
CREATE OR REPLACE TABLE credit_applicants (
  applicant_id STRING NOT NULL,
  full_name STRING,
  city STRING,
  employment_type STRING,
  monthly_income_inr DOUBLE,
  existing_monthly_emi_inr DOUBLE,
  requested_limit_inr DOUBLE,
  credit_score INT,
  kyc_status STRING,
  account_tenure_months INT,
  application_notes STRING,
  ai_risk_tag STRING
)
USING DELTA;

INSERT INTO credit_applicants VALUES
  ('APP-1001', 'Aarav Mehta', 'Bengaluru', 'SALARIED', 120000, 18000, 300000, 778, 'VERIFIED', 42,
   'Clean repayment history across 3 years; primary salary account active.', NULL),
  ('APP-1002', 'Priya Sharma', 'Pune', 'SELF_EMPLOYED', 95000, 22000, 250000, 742, 'PENDING_VIDEO_KYC', 18,
   'Good bureau score but video KYC address proof still pending verification.', NULL),
  ('APP-1003', 'Rohan Verma', 'Delhi', 'SALARIED', 65000, 31000, 200000, 628, 'VERIFIED', 9,
   'High existing EMI load and recent unsecured inquiry spike.', NULL),
  ('APP-1004', 'Neha Kulkarni', 'Mumbai', 'SALARIED', 180000, 35000, 450000, 705, 'VERIFIED', 24,
   'Stable income; moderate credit score in 650-719 band requesting high limit.', NULL);

-- 2. Optional SQL AI Enrichment using ai_query() (Free Edition Foundation Model Pool)
-- Adjust endpoint name if needed based on models active in your AI Playground.
-- UPDATE credit_applicants
-- SET ai_risk_tag = ai_query(
--   'databricks-meta-llama-3-3-70b-instruct',
--   CONCAT('Classify credit application note into ONE tag (LOW_RISK, KYC_HOLD, HIGH_LEVERAGE): ', application_notes)
-- );

-- 3. Unstructured Policy Chunks Table (Source for 1 Delta Sync Vector Search Index)
CREATE OR REPLACE TABLE credit_policy_chunks (
  chunk_id STRING NOT NULL,
  policy_section STRING,
  title STRING,
  chunk_text STRING
)
USING DELTA
TBLPROPERTIES (delta.enableChangeDataFeed = true);

INSERT INTO credit_policy_chunks VALUES
  ('POL-01', 'KYC_GATE', 'Mandatory KYC Verification Gate',
   'Rule POL-01: Every applicant must have kyc_status equal to VERIFIED before automated approval. Any PENDING or MISMATCH status forces MANUAL_REVIEW regardless of credit score.'),
  ('POL-02', 'FOIR_LIMIT', 'Fixed Obligation to Income Ratio (FOIR) Thresholds',
   'Rule POL-02: FOIR = (existing_monthly_emi + estimated_new_emi) / monthly_income, where estimated_new_emi is 5% of requested_limit. FOIR > 0.55 triggers REJECT. FOIR between 0.45 and 0.55 triggers MANUAL_REVIEW. FOIR <= 0.45 is eligible.'),
  ('POL-03', 'SCORE_TIERS', 'Credit Score Underwriting Bands',
   'Rule POL-03: Credit score < 650 results in REJECT. Credit score between 650 and 719 requires MANUAL_REVIEW with starter cap <= 1.5x monthly income. Credit score >= 720 qualifies for auto-approval up to 3x monthly income if KYC and FOIR pass.'),
  ('POL-04', 'TENURE_BONUS', 'Account Tenure & Limit Multiplier',
   'Rule POL-04: Salaried applicants with tenure >= 24 months and score >= 750 qualify for standard 3x monthly income credit limit. Self-employed applicants require >= 12 months tenure for standard approval.');

-- 4. Governed Tool #1: Unity Catalog SQL Function for Applicant Lookup
CREATE OR REPLACE FUNCTION get_applicant_risk_profile(p_applicant_id STRING)
RETURNS TABLE (
  applicant_id STRING,
  full_name STRING,
  employment_type STRING,
  monthly_income_inr DOUBLE,
  existing_monthly_emi_inr DOUBLE,
  requested_limit_inr DOUBLE,
  credit_score INT,
  kyc_status STRING,
  account_tenure_months INT,
  application_notes STRING
)
RETURN
  SELECT
    applicant_id, full_name, employment_type, monthly_income_inr,
    existing_monthly_emi_inr, requested_limit_inr, credit_score,
    kyc_status, account_tenure_months, application_notes
  FROM workspace.credit_copilot.credit_applicants
  WHERE applicant_id = p_applicant_id;

-- 5. Governed Tool #2: Unity Catalog SQL Function for FOIR Calculation
CREATE OR REPLACE FUNCTION calculate_foir_eligibility(
  p_monthly_income DOUBLE,
  p_existing_emi DOUBLE,
  p_requested_limit DOUBLE
)
RETURNS STRUCT<
  estimated_new_emi: DOUBLE,
  total_emi: DOUBLE,
  foir_ratio: DOUBLE,
  foir_band: STRING,
  max_standard_limit: DOUBLE
>
RETURN
  NAMED_STRUCT(
    'estimated_new_emi', ROUND(p_requested_limit * 0.05, 2),
    'total_emi', ROUND(p_existing_emi + (p_requested_limit * 0.05), 2),
    'foir_ratio', ROUND((p_existing_emi + (p_requested_limit * 0.05)) / NULLIF(p_monthly_income, 0), 4),
    'foir_band', CASE
      WHEN ((p_existing_emi + (p_requested_limit * 0.05)) / NULLIF(p_monthly_income, 0)) > 0.55 THEN 'EXCEEDS_CAP_REJECT'
      WHEN ((p_existing_emi + (p_requested_limit * 0.05)) / NULLIF(p_monthly_income, 0)) > 0.45 THEN 'BORDERLINE_MANUAL_REVIEW'
      ELSE 'ELIGIBLE'
    END,
    'max_standard_limit', ROUND(p_monthly_income * 3.0, 2)
  );
