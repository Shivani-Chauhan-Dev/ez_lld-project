# Translation Service POC

Simple translation service built with Flask.

## Clone Repository

```bash
git clone https://github.com/Shivani-Chauhan-Dev/ez_lld-project.git
cd ez_lld-project
```

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Run application
python app.py
```

Server starts at: http://localhost:5000

## API Endpoints

```
POST   /api/translations              → Submit job
GET    /api/translations              → List jobs
GET    /api/translations/{id}/status  → Get status
GET    /api/translations/{id}/result  → Get result
DELETE /api/translations/{id}         → Cancel job
```

## Test API Keys

```
free-api-key-12345        → free (10/day)
pro-api-key-67890         → pro (100/day)
enterprise-api-key-11111  → enterprise (1000/day)
```

## Example Usage

**Submit Translation:**
```bash
curl -X POST http://localhost:5000/api/translations \
  -H "Content-Type: application/json" \
  -H "X-API-Key: free-api-key-12345" \
  -d '{"source_language": "en", "target_language": "es", "text": "Hello"}'
```

**Check Status:**
```bash
curl http://localhost:5000/api/translations/{job_id}/status \
  -H "X-API-Key: free-api-key-12345"
```

**Get Result:**
```bash
curl http://localhost:5000/api/translations/{job_id}/result \
  -H "X-API-Key: free-api-key-12345"
```

## Project Structure

```
app.py              ← Main application
requirements.txt    ← Dependencies
README.md           ← This file
LLD.md              ← Design document
translations.db     ← Database (auto-created)
```

## Documentation

See `LLD.md` for detailed design documentation.
