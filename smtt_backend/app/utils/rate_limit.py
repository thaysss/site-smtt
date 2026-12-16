"""Limitador de requisições com armazenamento compartilhado.

Em produção os contadores ficam no PostgreSQL (tabela limites_requisicoes),
para que todos os workers do Gunicorn, réplicas e hospedagens paralelas
(Lightsail e Railway) apliquem o mesmo limite. O algoritmo é a janela
deslizante aproximada: a contagem da janela atual soma a da janela anterior,
ponderada pelo tempo que ainda falta para ela sair da janela.

Se o banco falhar, o limitador cai para a memória do processo e registra o
erro, em vez de bloquear todos os usuários ou liberar tudo.
"""
import hashlib
import hmac
import logging
import math
import time
from collections import defaultdict, deque
from threading import Lock

from sqlalchemy import text

from app.extensions import db
from app.models.limite_requisicao import LimiteRequisicao  # noqa: F401 (registra a tabela no create_all)

logger = logging.getLogger('app.rate_limit')

LIMPEZA_INTERVALO_SEGUNDOS = 300

_UPSERT = text("""
    INSERT INTO limites_requisicoes (chave, janela_inicio, contagem, expira_em)
    VALUES (:chave, :janela_inicio, 1, :expira_em)
    ON CONFLICT (chave, janela_inicio)
    DO UPDATE SET contagem = limites_requisicoes.contagem + 1
    WHERE limites_requisicoes.contagem < :teto
    RETURNING contagem
""")
_ANTERIOR = text("""
    SELECT contagem FROM limites_requisicoes
    WHERE chave = :chave AND janela_inicio = :janela_inicio
""")
_LIMPEZA = text("DELETE FROM limites_requisicoes WHERE expira_em < :agora")


class MemoryRateLimiter:
    """Janela deslizante exata, válida apenas dentro de um processo."""

    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._buckets = defaultdict(deque)
        self._lock = Lock()
        self._ultima_limpeza = clock()

    def clear(self):
        with self._lock:
            self._buckets.clear()

    def __len__(self):
        return len(self._buckets)

    def hit(self, key, limit, window_seconds):
        """Registra uma tentativa. Retorna (excedeu, segundos_para_tentar)."""
        now = self._clock()
        with self._lock:
            self._expirar(now, window_seconds)
            bucket = self._buckets[key]
            while bucket and now - bucket[0] >= window_seconds:
                bucket.popleft()
            if len(bucket) >= limit:
                return True, max(1, math.ceil(window_seconds - (now - bucket[0])))
            bucket.append(now)
            return False, 0

    def _expirar(self, now, window_seconds):
        # Remove chaves ociosas para a memória não crescer sem limite.
        if now - self._ultima_limpeza < LIMPEZA_INTERVALO_SEGUNDOS:
            return
        self._ultima_limpeza = now
        horizonte = max(window_seconds, 3600)
        for key in [k for k, b in self._buckets.items() if not b or now - b[-1] >= horizonte]:
            del self._buckets[key]


class DatabaseRateLimiter:
    """Contadores no banco, compartilhados entre processos e servidores."""

    def __init__(self, secret, fallback=None, clock=time.time):
        self._secret = (secret or '').encode()
        self._fallback = fallback or MemoryRateLimiter()
        self._clock = clock
        self._ultima_limpeza = 0.0
        self._lock = Lock()

    def _hash(self, key):
        bruto = '|'.join(str(parte) for parte in key).encode()
        return hmac.new(self._secret, bruto, hashlib.sha256).hexdigest()

    def hit(self, key, limit, window_seconds):
        now = self._clock()
        janela = int(now // window_seconds) * window_seconds
        decorrido = now - janela
        chave = self._hash(key)
        peso_anterior = (window_seconds - decorrido) / window_seconds
        try:
            with db.engine.begin() as conn:
                anterior = conn.execute(_ANTERIOR, {
                    'chave': chave, 'janela_inicio': janela - window_seconds,
                }).scalar() or 0
                # Permitido enquanto anterior * peso + atual < limite. O teto vai
                # no WHERE do upsert, então a checagem e o incremento são atômicos
                # e tentativas bloqueadas não são contadas.
                teto = limit - anterior * peso_anterior
                permitido = teto > 0 and conn.execute(_UPSERT, {
                    'chave': chave,
                    'janela_inicio': janela,
                    'expira_em': janela + 2 * window_seconds,
                    'teto': teto,
                }).scalar() is not None
                self._limpar_se_preciso(conn, now)
        except Exception:
            logger.warning('Limitador no banco indisponível; usando memória do processo.', exc_info=True)
            return self._fallback.hit(key, limit, window_seconds)

        if permitido:
            return False, 0
        return True, max(1, math.ceil(window_seconds - decorrido))

    def _limpar_se_preciso(self, conn, now):
        with self._lock:
            if now - self._ultima_limpeza < LIMPEZA_INTERVALO_SEGUNDOS:
                return
            self._ultima_limpeza = now
        conn.execute(_LIMPEZA, {'agora': int(now)})


def build_rate_limiter(app):
    storage = app.config.get('RATE_LIMIT_STORAGE', 'memory')
    if storage == 'database':
        return DatabaseRateLimiter(app.config['SECRET_KEY'])
    if storage != 'memory':
        raise RuntimeError(f'RATE_LIMIT_STORAGE inválido: {storage!r} (use "database" ou "memory").')
    return MemoryRateLimiter()
