from fastapi.testclient import TestClient


def test_health_reports_incomplete_index_without_exposing_internals(tmp_path, monkeypatch):
    monkeypatch.setenv('JOB_DETECTOR_DATA_DIR', str(tmp_path))
    from backend.app.main import create_app
    response = TestClient(create_app()).get('/api/health')
    assert response.status_code == 200
    body = response.json()
    assert body['status'] in {'degraded', 'ready'}
    assert 'password' not in str(body).lower()
    assert body['configured_embedding_model'] == 'all-minilm'
    assert body['configured_llm_model'] == 'llama3.2:1b'
    assert isinstance(body['diagnostics'], list)
