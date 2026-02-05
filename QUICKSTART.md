# TrialIQ Quick Start Guide

## Prerequisites

Before starting, ensure you have:
- **Python 3.9+** installed
- **PostgreSQL 14+** installed and running
- **Anthropic API key** (for trial classification)

## Step-by-Step Setup

### 1. Clone and Navigate
```bash
cd c:\Users\Utkarsh\trialiq
```

### 2. Create Virtual Environment
```bash
python -m venv venv
venv\Scripts\activate
```

### 3. Install Dependencies
```bash
cd backend
pip install -r requirements.txt
```

### 4. Setup PostgreSQL Database
```bash
# Create database
createdb trialiq_dev

# Initialize schema
psql trialiq_dev < database/schema.sql
```

### 5. Configure Environment Variables
```bash
# Copy template
copy .env.example .env

# Edit .env and add:
# - DATABASE_URL=postgresql://user:password@localhost/trialiq_dev
# - ANTHROPIC_API_KEY=sk-ant-api-your-key-here
# - JWT_SECRET_KEY=your-secret-key-minimum-32-characters-long
```

### 6. Run Setup Script
```bash
python scripts/setup.py
```

This will:
- ✓ Initialize database schema
- ✓ Scrape ~1,700 clinical trials (optional)
- ✓ Classify trials with Claude AI (optional, uses API credits)
- ✓ Train ML model (optional)

**Note:** You can skip scraping/classification and use the API without ML predictions initially.

### 7. Start the API Server
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 8. Test the API

Visit: **http://localhost:8000/docs**

You'll see the interactive Swagger UI with all endpoints.

#### Test Authentication:

**Register a user:**
```bash
curl -X POST "http://localhost:8000/auth/register" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "test@example.com",
    "password": "testpassword123",
    "company_name": "Test Company"
  }'
```

**Response:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "user": {
    "id": 1,
    "email": "test@example.com",
    "company_name": "Test Company"
  }
}
```

#### Test Prediction:

```bash
curl -X POST "http://localhost:8000/predict" \
  -H "Authorization: Bearer YOUR_TOKEN_HERE" \
  -H "Content-Type: application/json" \
  -d '{
    "indication": "Type 2 Diabetes",
    "phase": 2,
    "enrollment": 240,
    "primary_outcome": "HbA1c reduction ≥0.5%",
    "duration_months": 6
  }'
```

**Response:**
```json
{
  "success_probability": 0.43,
  "confidence_interval": [0.35, 0.51],
  "similar_trials": [...],
  "risk_factors": [...],
  "recommendations": [...]
}
```

## Next Steps

### Option A: Full ML Pipeline (Recommended)

1. **Scrape more data:**
```bash
python -c "from scrapers import ClinicalTrialsScraper; s = ClinicalTrialsScraper(); s.scrape_and_save('diabetes', ['PHASE2', 'PHASE3'], 1000)"
```

2. **Classify trials:**
```bash
python -c "from classifiers import ClaudeClassifier; c = ClaudeClassifier(); c.classify_batch(100, 0.7, 1.0)"
```

3. **Train model:**
```bash
python -c "from features import TrialFeatureExtractor; from models import TrialSuccessPredictor; e = TrialFeatureExtractor(); X, y = e.create_training_dataset(); p = TrialSuccessPredictor(); p.train(X, y); p.save_model()"
```

### Option B: Quick Demo (No ML)

The API will work without ML predictions, returning mock data. Good for testing the API structure.

### Option C: Use Pre-trained Model

If you have a pre-trained model file (`models/trial_predictor.pkl`), place it in the `backend/models/` directory.

## Troubleshooting

**Database connection failed:**
- Ensure PostgreSQL is running
- Check DATABASE_URL in .env
- Verify database exists: `psql -l`

**Import errors:**
- Ensure you're in the backend directory
- Activate virtual environment
- Reinstall dependencies: `pip install -r requirements.txt`

**API key errors:**
- Verify ANTHROPIC_API_KEY in .env
- Check key is valid at https://console.anthropic.com

**Model not found:**
- Run setup script: `python scripts/setup.py`
- Or train manually (see Option A above)

## Development Workflow

1. **Make code changes**
2. **API auto-reloads** (thanks to `--reload` flag)
3. **Test at** http://localhost:8000/docs
4. **Check logs** in terminal

## Production Deployment

See `README.md` for full deployment instructions to AWS EC2 and Vercel.

---

**Questions?** Check the full README.md or create an issue.
