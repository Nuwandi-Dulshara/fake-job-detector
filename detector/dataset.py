"""CSV validation and deterministic, label-free document preparation."""
import hashlib
import re
from html import unescape
from html.parser import HTMLParser

import pandas as pd

FIELDS = ['title', 'description', 'requirements', 'company_profile', 'benefits',
          'location', 'department', 'salary_range', 'employment_type',
          'required_experience', 'required_education', 'industry', 'function',
          'telecommuting', 'has_company_logo', 'has_questions']

class PlainText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
    def handle_data(self, data):
        self.parts.append(data)
    def handle_starttag(self, tag, attrs):
        self.parts.append(' ')
    def handle_endtag(self, tag):
        self.parts.append(' ')

def clean_text(value):
    parser = PlainText()
    parser.feed(str(value))
    return re.sub(r'\s+', ' ', unescape(''.join(parser.parts))).strip()

def load_jobs(path):
    frame = pd.read_csv(path, dtype=str, keep_default_na=False)
    required = {'job_id', 'title', 'description', 'fraudulent'}
    if not required.issubset(frame.columns):
        raise ValueError(f'Dataset is missing required columns: {sorted(required - set(frame.columns))}')
    labels = frame['fraudulent'].str.strip()
    if not labels.isin(['0', '1']).all():
        raise ValueError('Every fraud label must be exactly 0 or 1.')
    ids = frame['job_id'].str.strip()
    if ids.eq('').any() or ids.duplicated().any():
        raise ValueError('Job IDs must be nonempty and unique.')
    if frame.empty:
        raise ValueError('The dataset contains no jobs.')
    jobs = []
    for row in frame.to_dict('records'):
        fields = {key: clean_text(row.get(key, '')) for key in FIELDS}
        text = '\n'.join(f"{key.replace('_', ' ').capitalize()}: {value}" for key, value in fields.items() if value)
        if not fields['title'] and not fields['description']:
            raise ValueError(f"Job {row['job_id']} has neither title nor description.")
        jobs.append({'id': row['job_id'].strip(), 'title': fields['title'] or 'Untitled job',
                     'text': text, 'fraudulent': int(row['fraudulent'])})
    return jobs

def dataset_digest(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as source:
        for block in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()
