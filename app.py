from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import threading
import time
import uuid

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///translations.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)


class User(db.Model):
    __tablename__ = 'user'
    id = db.Column(db.String(36), primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    api_key = db.Column(db.String(64), unique=True, nullable=False)
    plan = db.Column(db.String(20), default='free')
    requests_today = db.Column(db.Integer, default=0)
    last_request_date = db.Column(db.Date, default=datetime.utcnow().date)


class TranslationJob(db.Model):
    __tablename__ = 'translation_job'
    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(db.String(36), db.ForeignKey('user.id'), nullable=False)
    source_language = db.Column(db.String(5), nullable=False)
    target_language = db.Column(db.String(5), nullable=False)
    original_text = db.Column(db.Text, nullable=False)
    translated_text = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), default='queued')
    progress = db.Column(db.Integer, default=0)
    error_message = db.Column(db.Text, nullable=True)
    priority = db.Column(db.Integer, default=2)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    started_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    
    def to_dict(self):
        return {
            'job_id': self.id,
            'status': self.status,
            'progress': self.progress,
            'source_language': self.source_language,
            'target_language': self.target_language,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'error': self.error_message
        }


task_queue = []
queue_lock = threading.Lock()
RATE_LIMITS = {'free': 10, 'pro': 100, 'enterprise': 1000}
LANGUAGES = ['en', 'es', 'fr', 'de', 'it', 'pt', 'zh', 'ja', 'ko', 'hi', 'ar', 'ru']


def add_to_queue(job_id, priority):
    with queue_lock:
        task_queue.append({'job_id': job_id, 'priority': priority, 'added_at': datetime.utcnow()})
        task_queue.sort(key=lambda x: (-x['priority'], x['added_at']))


def get_next_job():
    with queue_lock:
        return task_queue.pop(0) if task_queue else None


def require_auth():
    api_key = request.headers.get('X-API-Key')
    if not api_key:
        return None, jsonify({'error': 'API_KEY_MISSING', 'message': 'X-API-Key header required'}), 401
    
    user = User.query.filter_by(api_key=api_key).first()
    if not user:
        return None, jsonify({'error': 'INVALID_API_KEY', 'message': 'Invalid API key'}), 401
    
    return user, None, None


def check_rate_limit(user):
    today = datetime.utcnow().date()
    if user.last_request_date != today:
        user.requests_today = 0
        user.last_request_date = today
    
    limit = RATE_LIMITS.get(user.plan, 10)
    if user.requests_today >= limit:
        return False
    
    user.requests_today += 1
    db.session.commit()
    return True


def validate_request(data):
    if not data or not all(k in data for k in ['source_language', 'target_language', 'text']):
        return False, "Missing required fields"
    if data['source_language'] not in LANGUAGES or data['target_language'] not in LANGUAGES:
        return False, f"Invalid language. Supported: {LANGUAGES}"
    if data['source_language'] == data['target_language']:
        return False, "Source and target languages cannot be the same"
    if not (1 <= len(data['text']) <= 10000):
        return False, "Text must be 1-10000 characters"
    return True, None


@app.route('/api/translations', methods=['POST'])
def submit_translation():
    user, error, status = require_auth()
    if error:
        return error, status
    
    if not check_rate_limit(user):
        return jsonify({'error': 'RATE_LIMIT_EXCEEDED', 'message': 'Daily limit reached'}), 429
    
    data = request.get_json()
    valid, msg = validate_request(data)
    if not valid:
        return jsonify({'error': 'VALIDATION_ERROR', 'message': msg}), 400
    
    priority = {'low': 1, 'normal': 2, 'high': 3}.get(data.get('priority', 'normal'), 2)
    
    job = TranslationJob(
        id=str(uuid.uuid4()),
        user_id=user.id,
        source_language=data['source_language'],
        target_language=data['target_language'],
        original_text=data['text'],
        priority=priority
    )
    
    db.session.add(job)
    db.session.commit()
    add_to_queue(job.id, priority)
    
    return jsonify({'job_id': job.id, 'status': 'queued'}), 201


@app.route('/api/translations/<job_id>/status', methods=['GET'])
def get_status(job_id):
    user, error, status = require_auth()
    if error:
        return error, status
    
    job = TranslationJob.query.filter_by(id=job_id, user_id=user.id).first()
    if not job:
        return jsonify({'error': 'JOB_NOT_FOUND', 'message': 'Job not found'}), 404
    
    return jsonify(job.to_dict()), 200


@app.route('/api/translations/<job_id>/result', methods=['GET'])
def get_result(job_id):
    user, error, status = require_auth()
    if error:
        return error, status
    
    job = TranslationJob.query.filter_by(id=job_id, user_id=user.id).first()
    if not job:
        return jsonify({'error': 'JOB_NOT_FOUND', 'message': 'Job not found'}), 404
    
    if job.status != 'completed':
        return jsonify({'error': 'NOT_READY', 'message': f'Job status: {job.status}'}), 400
    
    return jsonify({
        'job_id': job.id,
        'original_text': job.original_text,
        'translated_text': job.translated_text,
        'source_language': job.source_language,
        'target_language': job.target_language
    }), 200


@app.route('/api/translations', methods=['GET'])
def list_jobs():
    user, error, status = require_auth()
    if error:
        return error, status
    
    jobs = TranslationJob.query.filter_by(user_id=user.id).order_by(TranslationJob.created_at.desc()).limit(50).all()
    return jsonify({'jobs': [job.to_dict() for job in jobs]}), 200


@app.route('/api/translations/<job_id>', methods=['DELETE'])
def cancel_job(job_id):
    user, error, status = require_auth()
    if error:
        return error, status
    
    job = TranslationJob.query.filter_by(id=job_id, user_id=user.id).first()
    if not job:
        return jsonify({'error': 'JOB_NOT_FOUND', 'message': 'Job not found'}), 404
    
    if job.status != 'queued':
        return jsonify({'error': 'CANNOT_CANCEL', 'message': f'Cannot cancel {job.status} job'}), 400
    
    job.status = 'cancelled'
    db.session.commit()
    
    with queue_lock:
        task_queue[:] = [t for t in task_queue if t['job_id'] != job_id]
    
    return jsonify({'message': 'Job cancelled'}), 200


def translate(text, target_lang):
    return f"[{target_lang.upper()}] {text}"


def worker_loop():
    while True:
        task = get_next_job()
        if not task:
            time.sleep(2)
            continue
        
        with app.app_context():
            job = TranslationJob.query.get(task['job_id'])
            if not job or job.status != 'queued':
                continue
            
            try:
                job.status = 'processing'
                job.started_at = datetime.utcnow()
                
                for progress in [30, 60, 90]:
                    time.sleep(1)
                    job.progress = progress
                    db.session.commit()
                
                job.translated_text = translate(job.original_text, job.target_language)
                job.status = 'completed'
                job.progress = 100
                job.completed_at = datetime.utcnow()
                db.session.commit()
                
            except Exception as e:
                job.status = 'failed'
                job.error_message = str(e)
                db.session.commit()


def create_sample_users():
    if User.query.count() > 0:
        return
    
    users = [
        User(id=str(uuid.uuid4()), name='Free User', api_key='free-api-key-12345', plan='free'),
        User(id=str(uuid.uuid4()), name='Pro User', api_key='pro-api-key-67890', plan='pro'),
        User(id=str(uuid.uuid4()), name='Enterprise User', api_key='enterprise-api-key-11111', plan='enterprise')
    ]
    
    db.session.add_all(users)
    db.session.commit()


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        create_sample_users()
    
    threading.Thread(target=worker_loop, daemon=True).start()
    app.run(debug=True, use_reloader=False, port=5000)
