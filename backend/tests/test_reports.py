import pytest
from test_history import setup_users, Retrieval, Offline

def test_admin_overview_before_first_analysis_service(tmp_path):
    from backend.detector.auth import Auth
    from backend.detector.admin import provision_admin, overview
    auth = Auth(tmp_path / 'fresh.sqlite3')
    provision_admin(auth, 'admin@example.com', 'a secure admin password')
    token = auth.login('admin@example.com', 'a secure admin password')
    assert overview(auth, token) == {'total_users': 1, 'total_checks': 0, 'recent': []}

def test_admin_provisioning_and_authorization(tmp_path):
    from backend.detector.admin import provision_admin, overview
    auth, service, (alice,bob) = setup_users(tmp_path)
    with pytest.raises(PermissionError): overview(auth,bob)
    provision_admin(auth,'admin@example.com','a different secure password')
    admin = auth.login('admin@example.com','a different secure password')
    assert auth.resolve(admin)['is_admin'] == 1
    report = overview(auth,admin)
    assert report['total_users'] == 3 and report['total_checks'] == 0
    with pytest.raises(ValueError): provision_admin(auth,'alice@example.com','do not replace password')
    auth.logout(admin)
    with pytest.raises(PermissionError): overview(auth,admin)

def test_report_download_is_owner_scoped_and_utf8(tmp_path):
    from backend.detector.reports import download_report
    auth, service, (alice,bob) = setup_users(tmp_path)
    id_ = service.analyze(alice,'Assistant job with enough detail. <script>alert(1)</script>',
                          'සිංහල','report',retriever=Retrieval(),llm=Offline())
    report = download_report(service,alice,id_).decode('utf-8')
    assert '60.0%' in report and 'High risk' in report and 'සිංහල' in report
    assert 'not a verified probability' in report
    assert 'Record #0' in report
    with pytest.raises(PermissionError): download_report(service,bob,id_)

def test_deferred_report_rechecks_revoked_session(tmp_path):
    from backend.detector.reports import report_loader
    auth, service, (alice,_) = setup_users(tmp_path)
    id_ = service.analyze(alice,'We need an assistant for office work. Apply with your experience.',
                          'English','deferred',retriever=Retrieval(),llm=Offline())
    load = report_loader(service,alice,id_)
    assert b'60.0%' in load()
    auth.logout(alice)
    with pytest.raises(PermissionError): load()
