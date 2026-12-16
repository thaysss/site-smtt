from app.extensions import db


class LimiteRequisicao(db.Model):
    """Contador compartilhado do limitador de requisições.

    Cada linha guarda quantas requisições uma chave fez em uma janela fixa.
    A chave é um HMAC-SHA256 (IP, método e rota), então o IP não fica gravado.
    """
    __tablename__ = 'limites_requisicoes'

    chave = db.Column(db.String(64), primary_key=True)
    janela_inicio = db.Column(db.BigInteger, primary_key=True)
    contagem = db.Column(db.Integer, nullable=False, default=0)
    expira_em = db.Column(db.BigInteger, nullable=False, index=True)
