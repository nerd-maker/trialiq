-- TrialIQ Database Schema - Aligned with Specification
-- PostgreSQL 14+

-- Drop existing tables if they exist (for development)
DROP TABLE IF EXISTS predictions CASCADE;

DROP TABLE IF EXISTS trial_molecules CASCADE;

DROP TABLE IF EXISTS molecules CASCADE;

DROP TABLE IF EXISTS trials CASCADE;

DROP TABLE IF EXISTS users CASCADE;

DROP TABLE IF EXISTS model_metrics CASCADE;

-- Users table for authentication
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    company_name VARCHAR(255),
    subscription_tier VARCHAR(50) DEFAULT 'free',
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_users_email ON users (email);

-- Main trials table (aligned with spec)
CREATE TABLE trials (
    id SERIAL PRIMARY KEY,
    nct_id VARCHAR(20) UNIQUE NOT NULL,
    title TEXT,
    brief_summary TEXT,
    phase VARCHAR(20),
    enrollment INTEGER,
    primary_outcome TEXT,
    conditions JSONB,
    interventions JSONB,
    start_date DATE,
    completion_date DATE,
    success BOOLEAN,
    success_confidence FLOAT,
    failure_reason VARCHAR(200),
    molecule_smiles TEXT,
    scraped_at TIMESTAMP,
    processed_at TIMESTAMP
);

CREATE INDEX idx_trials_nct ON trials (nct_id);

CREATE INDEX idx_trials_phase ON trials (phase);

CREATE INDEX idx_trials_conditions ON trials USING GIN (conditions);

CREATE INDEX idx_trials_success ON trials (success)
WHERE
    success IS NOT NULL;

-- Molecules table
CREATE TABLE molecules (
    id SERIAL PRIMARY KEY,
    smiles TEXT UNIQUE NOT NULL,
    inchi TEXT,
    molecular_weight FLOAT,
    fingerprint BYTEA,
    targets JSONB,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_molecules_smiles ON molecules (smiles);

-- Link trials to molecules
CREATE TABLE trial_molecules (
    trial_id INTEGER REFERENCES trials (id) ON DELETE CASCADE,
    molecule_id INTEGER REFERENCES molecules (id) ON DELETE CASCADE,
    PRIMARY KEY (trial_id, molecule_id)
);

-- User predictions (analytics)
CREATE TABLE predictions (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users (id) ON DELETE SET NULL,
    input_data JSONB NOT NULL,
    predicted_probability FLOAT,
    confidence_interval JSONB,
    similar_trials JSONB,
    risk_factors JSONB,
    recommendations JSONB,
    model_version VARCHAR(50),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_predictions_user ON predictions (user_id);

CREATE INDEX idx_predictions_created ON predictions (created_at);

CREATE INDEX idx_predictions_input ON predictions USING GIN (input_data);

-- Model metrics
CREATE TABLE model_metrics (
    id SERIAL PRIMARY KEY,
    model_version VARCHAR(50),
    accuracy FLOAT,
    precision FLOAT,
    recall FLOAT,
    f1_score FLOAT,
    evaluated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_model_metrics_version ON model_metrics (model_version);

-- Insert sample user for testing
INSERT INTO
    users (
        email,
        hashed_password,
        company_name,
        subscription_tier
    )
VALUES (
        'test@example.com',
        '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5GyYqVr/UZzrK',
        'Test Company',
        'free'
    );
-- Password is 'testpassword123'

COMMENT ON
TABLE trials IS 'Main table storing clinical trial data from ClinicalTrials.gov';

COMMENT ON
TABLE molecules IS 'Drug molecules with SMILES and fingerprints from DrugBank';

COMMENT ON
TABLE predictions IS 'Log of all predictions made by the API for analytics';

COMMENT ON TABLE users IS 'User accounts for API authentication';