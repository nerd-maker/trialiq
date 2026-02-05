# TrialIQ Tests

## Running Tests

```bash
cd backend
pytest tests/ -v
```

## Test Coverage

Run with coverage report:
```bash
pytest tests/ -v --cov=. --cov-report=html
```

View coverage report:
```bash
open htmlcov/index.html
```

## Test Structure

- `test_api.py` - Main test file
  - Health endpoint tests
  - Authentication tests (register, login)
  - Prediction endpoint tests
  - Scraper tests
  - Classifier tests
  - Feature extraction tests
  - ML model tests

## Writing New Tests

Follow pytest conventions:
- Test classes start with `Test`
- Test methods start with `test_`
- Use fixtures for setup
- Use assertions for validation

Example:
```python
class TestNewFeature:
    def test_feature_works(self):
        result = my_function()
        assert result == expected_value
```
