import json

from backend.detector.auth import Auth
from backend.detector.explanation import explain, LANGUAGES
from backend.detector.rag import Retriever, validate_job
from backend.detector.risk import score_matches
from backend.detector.storage import connect

class AnalysisService:
    def __init__(self, auth=None):
        self.auth = auth if auth is not None else Auth()
        self.path = self.auth.path

    def analyze(self, token, job, language, request_id, retriever=None, llm=None):
        user = self.auth.require(token)
        job = validate_job(job)
        if language not in LANGUAGES:
            raise ValueError('Choose English or Sinhala.')
        if not isinstance(request_id, str) or not 1 <= len(request_id) <= 128:
            raise ValueError('Invalid request identifier.')
        with connect(self.path) as db:
            existing = db.execute('SELECT id,job_text,language FROM analyses WHERE user_id=? AND request_id=?',
                                  (user['id'],request_id)).fetchone()
            if existing:
                if existing['job_text'] != job or existing['language'] != language:
                    raise ValueError('This request identifier already belongs to a different analysis.')
                return existing['id']
        matches = (retriever if retriever is not None else Retriever()).retrieve(job)
        risk = score_matches(matches)
        explanation = explain(job, matches, language, client=llm)
        self.auth.require(token)  # Generation can take long enough for a session to expire.
        with connect(self.path) as db:
            db.execute('''INSERT OR IGNORE INTO analyses
                (user_id,request_id,job_text,score,result,explanation,explanation_status,language,matches_json)
                VALUES (?,?,?,?,?,?,?,?,?)''', (user['id'],request_id,job,risk['score'],risk['result'],
                explanation['text'],explanation['status'],language,json.dumps(matches,ensure_ascii=False)))
            saved = db.execute('SELECT id,job_text,language FROM analyses WHERE user_id=? AND request_id=?',
                               (user['id'],request_id)).fetchone()
            if saved['job_text'] != job or saved['language'] != language:
                raise ValueError('This request identifier already belongs to a different analysis.')
            return saved['id']

    def history(self, token, limit=100, offset=0):
        user = self.auth.require(token)
        with connect(self.path) as db:
            return [dict(r) for r in db.execute('''SELECT id,substr(job_text,1,100) AS preview,score,result,language,created_at
                FROM analyses WHERE user_id=? ORDER BY id DESC LIMIT ? OFFSET ?''',
                (user['id'],max(1,min(int(limit),100)),max(0,int(offset))))]

    def retry_explanation(self, token, analysis_id, llm=None):
        row = self.get(token, analysis_id)
        if row['explanation_status'] != 'fallback':
            return
        explanation = explain(row['job_text'],row['matches'],row['language'],client=llm)
        user = self.auth.require(token)
        with connect(self.path) as db:
            db.execute("UPDATE analyses SET explanation=?,explanation_status=? WHERE id=? AND user_id=? AND explanation_status='fallback'",
                       (explanation['text'],explanation['status'],analysis_id,user['id']))

    def get(self, token, analysis_id):
        user = self.auth.require(token)
        with connect(self.path) as db:
            row = db.execute('SELECT * FROM analyses WHERE id=? AND user_id=?', (analysis_id,user['id'])).fetchone()
        if not row:
            raise PermissionError('This report is not available to your account.')
        result = dict(row)
        result['matches'] = json.loads(result.pop('matches_json'))
        return result

    def stats(self, token):
        user = self.auth.require(token)
        with connect(self.path) as db:
            row = db.execute('''SELECT COUNT(*) total,
                COALESCE(SUM(result='High risk'),0) high,
                COALESCE(SUM(result='Low risk'),0) low,
                COALESCE(SUM(result='Insufficient evidence'),0) insufficient
                FROM analyses WHERE user_id=?''', (user['id'],)).fetchone()
        return dict(row)
