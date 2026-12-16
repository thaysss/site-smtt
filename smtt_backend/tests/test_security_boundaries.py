from app import create_app


def test_invalid_json():
    client = create_app({'TESTING': True, 'SQLALCHEMY_DATABASE_URI': 'sqlite:///:memory:'}).test_client()
    for body in ('[]', '"text"', '123', 'null', '{broken'):
        response = client.post('/api/auth/login', data=body, content_type='application/json')
        assert response.status_code == 400
        assert response.headers['X-Request-ID'] != '-'


def test_forwarded_header_cannot_bypass_rate_limit():
    client = create_app({'TESTING': True, 'SQLALCHEMY_DATABASE_URI': 'sqlite:///:memory:'}).test_client()
    for index in range(8):
        response = client.post('/api/auth/login', json={'cpf': 'invalid'}, headers={'X-Forwarded-For': f'192.0.2.{index}'})
        assert response.status_code == 401
    response = client.post('/api/auth/login', json={'cpf': 'invalid'}, headers={'X-Forwarded-For': '192.0.2.99'})
    assert response.status_code == 429
    assert response.headers['X-Request-ID'] != '-'
