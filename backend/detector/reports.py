from backend.detector.risk import DISCLAIMER

def report_loader(service, token, analysis_id):
    """Deferred Streamlit download: reauthorize when bytes are requested."""
    return lambda: download_report(service, token, analysis_id)

def download_report(service, token, analysis_id):
    row = service.get(token, analysis_id)
    score = 'Not available' if row['score'] is None else f"{row['score']:.1f}%"
    matches = row['matches']
    lines = ['FAKE JOB DETECTOR | ANALYSIS REPORT', f"Report #{row['id']}",
             f"Date (UTC): {row['created_at']}", f"Language: {row['language']}",
             f"Risk indicator: {score}", f"Classification: {row['result']}",
             f"Evidence: {sum(m['fraudulent'] for m in matches)} fraudulent / {len(matches)} retrieved records",
             DISCLAIMER, '', 'EXPLANATION', f"Generation status: {row['explanation_status']}",
             row['explanation'], '', 'SUBMITTED ADVERTISEMENT', row['job_text'], '', 'RETRIEVED EVIDENCE']
    for match in matches:
        lines.extend([f"Record #{match['id']} | {match['title']} | Dataset label: {'fraudulent' if match['fraudulent'] else 'real'}",
                      match['text'], ''])
    return '\n'.join(lines).encode('utf-8')
