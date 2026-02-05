-- TrialIQ Database Schema
-- PostgreSQL 14+

-- Drop existing tables if they exist (for development)
DROP TABLE IF EXISTS predictions CASCADE;

DROP TABLE IF EXISTS trial_molecules CASCADE;

DROP TABLE IF EXISTS molecules CASCADE;

DROP TABLE IF EXISTS trial_outcomes CASCADE;

DROP TABLE IF EXISTS trial_interventions CASCADE;

DROP TABLE IF EXISTS trial_conditions CASCADE;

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
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_users_email ON users (email);

-- Main trials table
CREATE TABLE trials (
    nct_id VARCHAR(20) PRIMARY KEY,
    title TEXT NOT NULL,
    status VARCHAR(50),
    phase VARCHAR(20),
    enrollment INTEGER,
    start_date DATE,
    completion_date DATE,
    study_type VARCHAR(50),
    has_results BOOLEAN DEFAULT FALSE,

-- Classification fields
success BOOLEAN,
success_confidence FLOAT,
success_reasoning TEXT,
classified_at TIMESTAMP,

-- Metadata
scraped_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_trials_phase ON trials (phase);

CREATE INDEX idx_trials_status ON trials (status);

CREATE INDEX idx_trials_success ON trials (success)
WHERE
    success IS NOT NULL;

CREATE INDEX idx_trials_start_date ON trials (start_date);

-- Trial conditions (many-to-many)
CREATE TABLE trial_conditions (
    id SERIAL PRIMARY KEY,
    nct_id VARCHAR(20) REFERENCES trials (nct_id) ON DELETE CASCADE,
    condition_name VARCHAR(500) NOT NULL,
    is_primary BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_trial_conditions_nct ON trial_conditions (nct_id);

CREATE INDEX idx_trial_conditions_name ON trial_conditions (condition_name);

-- Trial interventions (many-to-many)
CREATE TABLE trial_interventions (
    id SERIAL PRIMARY KEY,
    nct_id VARCHAR(20) REFERENCES trials (nct_id) ON DELETE CASCADE,
    intervention_type VARCHAR(50),
    intervention_name VARCHAR(500) NOT NULL,
    description TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_trial_interventions_nct ON trial_interventions (nct_id);

CREATE INDEX idx_trial_interventions_type ON trial_interventions (intervention_type);

-- Trial outcomes (primary and secondary endpoints)
CREATE TABLE trial_outcomes (
    id SERIAL PRIMARY KEY,
    nct_id VARCHAR(20) REFERENCES trials (nct_id) ON DELETE CASCADE,
    outcome_type VARCHAR(20) CHECK (
        outcome_type IN ('primary', 'secondary')
    ),
    measure TEXT NOT NULL,
    time_frame VARCHAR(200),
    description TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_trial_outcomes_nct ON trial_outcomes (nct_id);

CREATE INDEX idx_trial_outcomes_type ON trial_outcomes (outcome_type);

-- Molecules table (from DrugBank)
CREATE TABLE molecules (
    id SERIAL PRIMARY KEY,
    drugbank_id VARCHAR(20) UNIQUE,
    name VARCHAR(500) NOT NULL,
    smiles TEXT NOT NULL,
    morgan_fingerprint TEXT, -- 2048-bit fingerprint as string
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_molecules_drugbank ON molecules (drugbank_id);

CREATE INDEX idx_molecules_name ON molecules (name);

-- Trial-Molecule linking table
CREATE TABLE trial_molecules (
    id SERIAL PRIMARY KEY,
    nct_id VARCHAR(20) REFERENCES trials (nct_id) ON DELETE CASCADE,
    molecule_id INTEGER REFERENCES molecules (id) ON DELETE CASCADE,
    confidence FLOAT DEFAULT 1.0, -- Matching confidence
    created_at TIMESTAMP DEFAULT NOW(),
    UNIQUE (nct_id, molecule_id)
);

CREATE INDEX idx_trial_molecules_nct ON trial_molecules (nct_id);

CREATE INDEX idx_trial_molecules_mol ON trial_molecules (molecule_id);

-- Predictions log (for analytics)
CREATE TABLE predictions (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    input_data JSONB NOT NULL,
    predicted_probability FLOAT NOT NULL,
    confidence_interval FLOAT[],
    similar_trials JSONB,
    risk_factors JSONB,
    recommendations JSONB,
    model_version VARCHAR(20),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_predictions_user ON predictions (user_id);

CREATE INDEX idx_predictions_created ON predictions (created_at);

CREATE INDEX idx_predictions_input ON predictions USING GIN (input_data);

-- Model metrics tracking (for retraining)
CREATE TABLE model_metrics (
    id SERIAL PRIMARY KEY,
    model_version VARCHAR(20) NOT NULL,
    accuracy FLOAT,
    precision_score FLOAT,
    recall FLOAT,
    auc_roc FLOAT,
    training_samples INTEGER,
    feature_importance JSONB,
    trained_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_model_metrics_version ON model_metrics (model_version);

CREATE INDEX idx_model_metrics_trained ON model_metrics (trained_at);

-- Create views for common queries

-- View: Successful trials by phase and condition
CREATE VIEW successful_trials_by_phase AS
SELECT 
    phase,
    tc.condition_name,
    COUNT(*) as total_trials,
    SUM(CASE WHEN success = TRUE THEN 1 ELSE 0 END) as successful_trials,
    ROUND(AVG(CASE WHEN success = TRUE THEN 1.0 ELSE 0.0 END)::numeric, 3) as success_rate
FROM trials t
LEFT JOIN trial_conditions tc ON t.nct_id = tc.nct_id
WHERE success IS NOT NULL AND tc.is_primary = TRUE
GROUP BY phase, tc.condition_name
HAVING COUNT(*) >= 5  -- Only show conditions with 5+ trials
ORDER BY phase, success_rate DESC;

-- View: Recent predictions summary
CREATE VIEW recent_predictions AS
SELECT
    p.id,
    u.email as user_email,
    p.input_data ->> 'indication' as indication,
    p.input_data ->> 'phase' as phase,
    p.predicted_probability,
    p.model_version,
    p.created_at
FROM predictions p
    LEFT JOIN users u ON p.user_id = u.id
ORDER BY p.created_at DESC
LIMIT 100;

-- Function: Update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Triggers for updated_at
CREATE TRIGGER update_users_updated_at BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_trials_updated_at BEFORE UPDATE ON trials
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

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
TABLE trial_conditions IS 'Medical conditions being studied in each trial';

COMMENT ON
TABLE trial_interventions IS 'Drugs, devices, or procedures being tested';

COMMENT ON
TABLE trial_outcomes IS 'Primary and secondary endpoints measured';

COMMENT ON
TABLE molecules IS 'Drug molecules with SMILES and fingerprints from DrugBank';

COMMENT ON
TABLE predictions IS 'Log of all predictions made by the API for analytics';

COMMENT ON TABLE users IS 'User accounts for API authentication';