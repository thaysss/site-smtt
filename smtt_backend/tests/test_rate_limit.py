import os

import pytest
from sqlalchemy import text

from app import create_app
from app.extensions import db
from app.utils.rate_limit import DatabaseRateLimiter, MemoryRateLimiter, LIMPEZA_INTERVALO_SEGUNDOS


class Relogio:
    def __init__(self, agora=1_000_000.0):
        self.agora = agora

    def __call__(self):
        return self.agora


def _app(uri, **extra):
    config = {'TESTING': True, 'SQLALCHEMY_DATABASE_URI': uri, 'RATE_LIMIT_STORAGE': 'database', 'SECRET_KEY': 'k' * 32}
    config.update(extra)
    app = create_app(config)
    with app.app_context():
        db.create_all()
    return app


def _login(client, ip='198.51.100.7'):
    return client.post('/api/auth/login', json={'cpf': 'invalid'}, environ_base={'REMOTE_ADDR': ip})


def test_limite_compartilhado_entre_processos(tmp_path):
    # Duas instâncias do app no mesmo banco simulam dois workers do Gunicorn.
    uri = f"sqlite:///{tmp_path / 'limites.db'}"
    worker_a, worker_b = _app(uri).test_client(), _app(uri).test_client()
    for index in range(8):
        assert _login(worker_a if index % 2 else worker_b).status_code == 401
    bloqueada = _login(worker_a)
    assert bloqueada.status_code == 429
    assert 1 <= int(bloqueada.headers['Retry-After']) <= 60
    assert _login(worker_b).status_code == 429
    # Outro IP tem seu próprio limite.
    assert _login(worker_b, ip='198.51.100.8').status_code == 401


def test_banco_guarda_apenas_hash_do_ip(tmp_path):
    app = _app(f"sqlite:///{tmp_path / 'limites.db'}")
    _login(app.test_client())
    with app.app_context():
        linhas = db.session.execute(text('SELECT chave, contagem FROM limites_requisicoes')).all()
    assert len(linhas) == 1
    chave, contagem = linhas[0]
    assert contagem == 1 and len(chave) == 64 and '198.51.100.7' not in chave


def test_janela_deslizante_e_tentativas_bloqueadas_nao_contam():
    app = _app('sqlite:///:memory:')
    relogio = Relogio(600.0)  # início exato de uma janela de 60 s
    limiter = DatabaseRateLimiter('segredo', clock=relogio)
    chave = ('ip', 'POST', '/rota')
    with app.app_context():
        assert [limiter.hit(chave, 3, 60)[0] for _ in range(4)] == [False, False, False, True]
        # Metade da próxima janela: a anterior (3) pesa 0,5 => 1,5; cabem mais 2.
        relogio.agora = 690.0
        assert [limiter.hit(chave, 3, 60) for _ in range(3)] == [(False, 0), (False, 0), (True, 30)]
        # Duas janelas depois, a contagem antiga não pesa mais.
        relogio.agora = 780.0
        assert [limiter.hit(chave, 3, 60)[0] for _ in range(3)] == [False, False, False]
        contagens = db.session.execute(text('SELECT janela_inicio, contagem FROM limites_requisicoes ORDER BY janela_inicio')).all()
    assert [tuple(c) for c in contagens] == [(600, 3), (660, 2), (780, 3)]


def test_limpeza_remove_janelas_expiradas():
    app = _app('sqlite:///:memory:')
    relogio = Relogio(600.0)
    limiter = DatabaseRateLimiter('segredo', clock=relogio)
    with app.app_context():
        limiter.hit(('a',), 5, 60)
        relogio.agora += LIMPEZA_INTERVALO_SEGUNDOS + 1
        limiter.hit(('b',), 5, 60)
        total = db.session.execute(text('SELECT count(*) FROM limites_requisicoes')).scalar()
    assert total == 1


def test_falha_no_banco_usa_memoria_do_processo():
    # Sem create_all: a tabela não existe e o limitador cai para a memória.
    app = create_app({'TESTING': True, 'SQLALCHEMY_DATABASE_URI': 'sqlite:///:memory:', 'RATE_LIMIT_STORAGE': 'database'})
    client = app.test_client()
    assert [_login(client).status_code for _ in range(9)] == [401] * 8 + [429]


def test_armazenamento_invalido_falha_na_inicializacao():
    with pytest.raises(RuntimeError, match='RATE_LIMIT_STORAGE'):
        create_app({'TESTING': True, 'SQLALCHEMY_DATABASE_URI': 'sqlite:///:memory:', 'RATE_LIMIT_STORAGE': 'redis'})


def test_memoria_expira_chaves_ociosas():
    relogio = Relogio(0.0)
    limiter = MemoryRateLimiter(clock=relogio)
    for indice in range(50):
        limiter.hit(('ip', indice), 5, 60)
    assert len(limiter) == 50
    relogio.agora = LIMPEZA_INTERVALO_SEGUNDOS + 3600
    limiter.hit(('novo',), 5, 60)
    assert len(limiter) == 1


def test_proxy_confiavel_identifica_cliente_pelo_x_forwarded_for():
    app = create_app({'TESTING': True, 'SQLALCHEMY_DATABASE_URI': 'sqlite:///:memory:', 'TRUSTED_PROXY_HOPS': 1})
    client = app.test_client()
    for _ in range(8):
        _login_proxy = client.post('/api/auth/login', json={'cpf': 'invalid'},
                                   headers={'X-Forwarded-For': '203.0.113.1'}, environ_base={'REMOTE_ADDR': '172.18.0.2'})
        assert _login_proxy.status_code == 401
    bloqueado = client.post('/api/auth/login', json={'cpf': 'invalid'},
                            headers={'X-Forwarded-For': '203.0.113.1'}, environ_base={'REMOTE_ADDR': '172.18.0.2'})
    assert bloqueado.status_code == 429
    # Outro cliente atrás do mesmo proxy não é afetado.
    outro = client.post('/api/auth/login', json={'cpf': 'invalid'},
                        headers={'X-Forwarded-For': '203.0.113.2'}, environ_base={'REMOTE_ADDR': '172.18.0.2'})
    assert outro.status_code == 401


@pytest.mark.skipif(not os.getenv('TEST_POSTGRES_URL'), reason='Defina TEST_POSTGRES_URL para testar no PostgreSQL.')
def test_postgres_concorrente_nao_ultrapassa_limite():
    from concurrent.futures import ThreadPoolExecutor
    app = _app(os.environ['TEST_POSTGRES_URL'], SQLALCHEMY_ENGINE_OPTIONS={'pool_size': 20, 'max_overflow': 0})
    limiter = DatabaseRateLimiter('segredo', clock=Relogio(1_200_000.0))
    with app.app_context():
        db.session.execute(text('DELETE FROM limites_requisicoes'))
        db.session.commit()

    def tentativa(_):
        with app.app_context():
            return limiter.hit(('concorrente',), 10, 60)[0]

    with ThreadPoolExecutor(max_workers=20) as pool:
        bloqueadas = list(pool.map(tentativa, range(100)))
    assert bloqueadas.count(False) == 10
    with app.app_context():
        assert db.session.execute(text('SELECT contagem FROM limites_requisicoes')).scalar() == 10
        db.session.execute(text('DELETE FROM limites_requisicoes'))
        db.session.commit()
