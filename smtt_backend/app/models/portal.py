# app/models/portal.py
from app.extensions import db
from datetime import datetime
from app.utils.timezone import get_brasilia_time


class PopupInicio(db.Model):
    __tablename__ = 'popup_inicio'
    __table_args__ = (
        db.CheckConstraint('id = 1', name='popup_inicio_unico'),
        db.CheckConstraint("NOT ativo OR NULLIF(imagem_url, '') IS NOT NULL", name='popup_inicio_imagem_ativa'),
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=False, default=1)
    titulo = db.Column(db.String(255), nullable=False, default='Aviso importante')
    imagem_url = db.Column(db.String(255))
    link_url = db.Column(db.String(2048), nullable=False, default='')
    ativo = db.Column(db.Boolean, nullable=False, default=False)

    def to_dict(self):
        return {campo: getattr(self, campo) for campo in
                ('id', 'titulo', 'imagem_url', 'link_url', 'ativo')}

class AlertaTransito(db.Model):
    __tablename__ = 'alertas_transito'
    
    id = db.Column(db.Integer, primary_key=True)
    descricao = db.Column(db.Text, nullable=False)
    rua_bairro = db.Column(db.String(150), nullable=False)
    data_inicio = db.Column(db.DateTime, nullable=False)
    data_fim = db.Column(db.DateTime)
    interdicao_inicio = db.Column(db.DateTime)
    interdicao_fim = db.Column(db.DateTime)
    status = db.Column(db.String(20), default='Ativo')

    # Uma função para facilitar transformar o resultado em JSON depois
    def to_dict(self):
        return {
            "id": self.id,
            "descricao": self.descricao,
            "rua_bairro": self.rua_bairro,
            "status": self.status,
            "interdicao_inicio": self.interdicao_inicio.strftime("%d/%m/%Y %H:%M") if self.interdicao_inicio else None,
            "interdicao_fim": self.interdicao_fim.strftime("%d/%m/%Y %H:%M") if self.interdicao_fim else None,
            "fuso_horario": "America/Sao_Paulo",
            "data_inicio": self.data_inicio.strftime("%d/%m/%Y %H:%M") if self.data_inicio else None
        }


class Noticia(db.Model):
    __tablename__ = 'noticias'
    
    id = db.Column(db.Integer, primary_key=True)
    titulo = db.Column(db.String(255), nullable=False)
    subtitulo = db.Column(db.String(255))
    conteudo = db.Column(db.Text, nullable=False)
    categoria = db.Column(db.String(100), default='Geral')
    imagem_url = db.Column(db.String(255))
    imagens_urls = db.Column(db.JSON, nullable=False, default=list, server_default='[]')
    criado_em = db.Column(db.DateTime, default=get_brasilia_time)

    def to_dict(self):
        return {
            "id": self.id,
            "titulo": self.titulo,
            "subtitulo": self.subtitulo,
            "conteudo": self.conteudo,
            "categoria": self.categoria,
            "imagem_url": self.imagem_url,
            "imagens_urls": self.imagens_urls or [],
            "criado_em": self.criado_em.strftime("%d/%m/%Y %H:%M") if self.criado_em else None
        }
