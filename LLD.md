# Low-Level Design (LLD) Document

## Translation Service API

---

## 1. System Overview

**Purpose:** RESTful API service for translating text between languages with job queue management.

**Technology Stack:**
- Flask (Python)
- SQLite (SQLAlchemy ORM)
- In-memory queue (Python list)
- Background worker thread

---

## 2. Database Design

### 2.1 Entity Relationship Diagram

```
┌─────────────────────┐         ┌─────────────────────────┐
│        User         │         │    TranslationJob       │
├─────────────────────┤         ├─────────────────────────┤
│ id (PK)             │◀───────▶│ id (PK)                 │
│ name                │         │ user_id (FK)            │
│ api_key             │   1:N   │ source_language         │
│ plan                │         │ target_language         │
│ requests_today      │         │ original_text           │
│ last_request_date   │         │ translated_text         │
└─────────────────────┘         │ status                  │
                                │ progress                │
                                │ priority                │
                                │ error_message           │
                                │ created_at              │
                                │ started_at              │
                                │ completed_at            │
                                └─────────────────────────┘
```

### 2.2 Tables

**User:**
- id (VARCHAR(36), PK)
- name (VARCHAR(100))
- api_key (VARCHAR(64), UNIQUE)
- plan (VARCHAR(20), default='free')
- requests_today (INTEGER, default=0)
- last_request_date (DATE)

**TranslationJob:**
- id (VARCHAR(36), PK)
- user_id (VARCHAR(36), FK)
- source_language (VARCHAR(5))
- target_language (VARCHAR(5))
- original_text (TEXT)
- translated_text (TEXT, nullable)
- status (VARCHAR(20), default='queued')
- progress (INTEGER, default=0)
- error_message (TEXT, nullable)
- priority (INTEGER, default=2)
- created_at, started_at, completed_at (DATETIME)

---

## 3. API Design

### 3.1 Endpoints

```
POST   /api/translations              → Submit job
GET    /api/translations              → List all jobs
GET    /api/translations/{id}/status  → Get job status
GET    /api/translations/{id}/result  → Get result
DELETE /api/translations/{id}         → Cancel job
```

### 3.2 Request/Response

**POST /api/translations**
```json
Request: {
  "source_language": "en",
  "target_language": "es",
  "text": "Hello World",
  "priority": "normal"
}
Response: {"job_id": "abc-123", "status": "queued"}
```

**GET /api/translations/{id}/status**
```json
Response: {
  "job_id": "abc-123",
  "status": "processing",
  "progress": 60
}
```

**GET /api/translations/{id}/result**
```json
Response: {
  "job_id": "abc-123",
  "original_text": "Hello World",
  "translated_text": "[ES] Hello World"
}
```

---

## 4. Component Design

### 4.1 Architecture

```
Client → Flask API → [Auth → Rate Limit → Validate] → Database/Queue/Worker
```

### 4.2 Core Functions

- **require_auth()** → Validate API key, return user
- **check_rate_limit(user)** → Check daily limit, return boolean
- **validate_request(data)** → Validate input, return (is_valid, error)
- **add_to_queue(job_id, priority)** → Add to priority queue
- **get_next_job()** → Get highest priority job
- **translate(text, target_lang)** → Perform translation

---

## 5. Job Status Flow

```
START → QUEUED → PROCESSING → COMPLETED/FAILED
                ↑            ↓
                └────────────┘ (retry)
                
CANCELLED (user cancel)
```

---

## 6. Priority Queue

**Data Structure:**
```python
task_queue = [
    {'job_id': 'abc', 'priority': 3, 'added_at': datetime},  # HIGH
    {'job_id': 'def', 'priority': 2, 'added_at': datetime},  # NORMAL
    {'job_id': 'ghi', 'priority': 1, 'added_at': datetime}   # LOW
]
Sorted by: priority DESC, added_at ASC
```

**Priority Values:**
- low: 1
- normal: 2
- high: 3

---

## 7. Rate Limiting

```
free: 10/day
pro: 100/day
enterprise: 1000/day
```

**Logic:** Check if new day → reset counter → compare with limit → allow/reject

---

## 8. Worker Process

**Steps:**
1. Get job from queue
2. Update status: `queued` → `processing`
3. Update progress: 30% → 60% → 90% (1 sec intervals)
4. Translate text
5. Update status: `processing` → `completed`, progress: 100%

---

## 9. Validation Rules

- source_language: Required, valid ISO code
- target_language: Required, valid ISO code, different from source
- text: Required, 1-10000 characters
- priority: Optional (low, normal, high)

**Supported Languages:** en, es, fr, de, it, pt, zh, ja, ko, hi, ar, ru

---

## 10. Error Codes

```
400: VALIDATION_ERROR, NOT_READY, CANNOT_CANCEL
401: API_KEY_MISSING, INVALID_API_KEY
404: JOB_NOT_FOUND
429: RATE_LIMIT_EXCEEDED
```

---

## 11. Constants

```python
RATE_LIMITS = {'free': 10, 'pro': 100, 'enterprise': 1000}
LANGUAGES = ['en', 'es', 'fr', 'de', 'it', 'pt', 'zh', 'ja', 'ko', 'hi', 'ar', 'ru']
PRIORITY = {'low': 1, 'normal': 2, 'high': 3}
```

---

## 12. Thread Safety

Queue operations use `queue_lock` (threading.Lock) to prevent race conditions.

---

## 13. Test API Keys

```
free-api-key-12345        → free
pro-api-key-67890         → pro
enterprise-api-key-11111  → enterprise
```

---

## 14. File Structure

```
app.py              ← Main application
LLD.md              ← This document
requirements.txt    ← Dependencies
translations.db     ← Database (auto-created)
```
