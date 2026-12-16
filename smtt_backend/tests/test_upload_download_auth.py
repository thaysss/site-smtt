"""Autorização dos downloads em /api/uploads e /static/uploads."""
import time
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import pytest
from flask import jsonify
from flask_jwt_extended import create_access_token
from itsdangerous import URLSafeTimedSerializer

from app import create_app
from app.extensions import db
from app.models.cidadao import Cidadao
from app.models.servicos import AutoInfracao, Protocolo, RecursoMulta, Veiculo
from app.utils.uploads import (
    create_download_token,
    download_token_is_valid,
    is_public_upload,
    normalize_upload_path,
    sign_upload_url,
    sign_upload_urls,
)

PDF = b"%PDF-1.4 documento pessoal"
PNG = b"\x89PNG\r\n\x1a\nimagem publica"


@pytest.fixture
def app():
    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "STORAGE_BACKEND": "local",
        "SECRET_KEY": "s" * 40,
        "JWT_SECRET_KEY": "j" * 40,
    })
    uploads = Path(app.static_folder) / "uploads"
    criados = []
    for relativo, conteudo in (("cidadao/teste_privado.pdf", PDF), ("noticias/teste_publica.png", PNG)):
        destino = uploads / relativo
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(conteudo)
        criados.append(destino)

    @app.route("/api/teste/anexos")
    def anexos_de_teste():
        return jsonify({
            "documento": "/static/uploads/cidadao/teste_privado.pdf",
            "lista": [{"caminho_arquivo": "/api/uploads/cidadao/teste_privado.pdf"}],
            "foto": "/static/uploads/noticias/teste_publica.png",
            "texto": "sem link",
        })

    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()
    for arquivo in criados:
        arquivo.unlink(missing_ok=True)


@pytest.fixture
def client(app):
    return app.test_client()


# ---------------------------------------------------------------- helpers

def test_caminhos_com_traversal_sao_rejeitados():
    assert normalize_upload_path("cidadao/doc.pdf") == "cidadao/doc.pdf"
    assert normalize_upload_path("/cidadao/doc.pdf") == "cidadao/doc.pdf"
    for invalido in ("", "../segredo", "cidadao/../../x", "cidadao//doc.pdf", "cidadao/./doc.pdf"):
        assert normalize_upload_path(invalido) is None


def test_somente_midia_do_portal_e_publica():
    assert is_public_upload("noticias/foto.png")
    assert is_public_upload("popup/popup_1.png")
    for privado in ("cidadao/a.pdf", "alvaras/a.pdf", "eventos/a.pdf", "eventos/respostas/a.pdf",
                    "emitidos/a.pdf", "revisoes/a.pdf", "resposta_1_oficio.pdf", "noticias/../cidadao/a.pdf"):
        assert not is_public_upload(privado)


def test_token_vale_apenas_para_o_proprio_arquivo(app):
    token = create_download_token("cidadao/a.pdf")
    assert download_token_is_valid("cidadao/a.pdf", token)
    assert not download_token_is_valid("cidadao/b.pdf", token)
    assert not download_token_is_valid("cidadao/a.pdf", token + "x")
    assert not download_token_is_valid("cidadao/a.pdf", None)


def test_token_assinado_com_outra_chave_e_rejeitado(app):
    falso = URLSafeTimedSerializer("outra-chave" * 4, salt="smtt-upload-download-v1").dumps("cidadao/a.pdf")
    assert not download_token_is_valid("cidadao/a.pdf", falso)


def test_token_expira(app):
    app.config["UPLOAD_DOWNLOAD_TOKEN_EXPIRES"] = 60
    agora = time.time()
    with patch("itsdangerous.timed.time.time", return_value=agora - 120):
        token = create_download_token("cidadao/a.pdf")
    assert not download_token_is_valid("cidadao/a.pdf", token)


def test_assinatura_preserva_urls_publicas_e_externas(app):
    assert sign_upload_url("/static/uploads/noticias/f.png") == "/static/uploads/noticias/f.png"
    assert sign_upload_url("https://exemplo.invalid/x.pdf") == "https://exemplo.invalid/x.pdf"
    assert sign_upload_url(None) is None
    assinada = sign_upload_url("/api/uploads/cidadao/a.pdf")
    assert assinada.startswith("/api/uploads/cidadao/a.pdf?token=")
    dados, alterado = sign_upload_urls({"a": ["/static/uploads/alvaras/x.pdf", 3], "b": True})
    assert alterado and dados["a"][0].startswith("/static/uploads/alvaras/x.pdf?token=") and dados["a"][1] == 3


# ---------------------------------------------------------------- rotas de download

@pytest.mark.parametrize("prefixo", ["/static/uploads/", "/api/uploads/"])
def test_documento_privado_sem_token_e_negado(client, prefixo):
    response = client.get(f"{prefixo}cidadao/teste_privado.pdf")
    assert response.status_code == 403
    assert PDF not in response.data


@pytest.mark.parametrize("prefixo", ["/static/uploads/", "/api/uploads/"])
def test_documento_privado_com_token_de_outro_arquivo_e_negado(client, prefixo):
    token = create_download_token("cidadao/outro.pdf")
    response = client.get(f"{prefixo}cidadao/teste_privado.pdf?token={token}")
    assert response.status_code == 403


@pytest.mark.parametrize("prefixo", ["/static/uploads/", "/api/uploads/"])
def test_documento_privado_com_token_valido_e_entregue(client, prefixo):
    token = create_download_token("cidadao/teste_privado.pdf")
    response = client.get(f"{prefixo}cidadao/teste_privado.pdf?token={token}")
    assert response.status_code == 200
    assert response.data == PDF
    assert "no-store" in response.headers["Cache-Control"]
    response.close()


def test_midia_publica_continua_aberta(client):
    response = client.get("/static/uploads/noticias/teste_publica.png")
    assert response.status_code == 200
    assert response.data == PNG
    response.close()


def test_traversal_na_rota_de_download_e_bloqueado(client):
    assert client.get("/api/uploads/noticias/../cidadao/teste_privado.pdf").status_code in (403, 404)


def test_s3_so_redireciona_com_token_valido(app):
    app.config["STORAGE_BACKEND"] = "s3"
    client = app.test_client()
    with patch("app.utils.uploads.presigned_download_url", return_value="https://signed.example/doc") as sign:
        negado = client.get("/static/uploads/eventos/doc.pdf")
        token = create_download_token("eventos/doc.pdf")
        liberado = client.get(f"/static/uploads/eventos/doc.pdf?token={token}")
    assert negado.status_code == 403
    assert liberado.status_code == 302
    assert liberado.headers["Location"] == "https://signed.example/doc"
    sign.assert_called_once_with("eventos/doc.pdf")


# ---------------------------------------------------------------- assinatura nas respostas da API

def test_respostas_json_da_api_recebem_links_assinados(client):
    response = client.get("/api/teste/anexos")
    dados = response.get_json()
    assert dados["documento"].startswith("/static/uploads/cidadao/teste_privado.pdf?token=")
    assert dados["lista"][0]["caminho_arquivo"].startswith("/api/uploads/cidadao/teste_privado.pdf?token=")
    assert dados["foto"] == "/static/uploads/noticias/teste_publica.png"
    assert dados["texto"] == "sem link"
    assert "no-store" in response.headers["Cache-Control"]
    baixado = client.get(dados["documento"])
    assert baixado.status_code == 200 and baixado.data == PDF
    baixado.close()


def _criar_recurso_de(cidadao_cpf, placa, anexo):
    cidadao = Cidadao(nome_completo="Cidadão", cpf=cidadao_cpf, email=f"{cidadao_cpf}@exemplo.invalid", senha_hash="x")
    db.session.add(cidadao)
    db.session.flush()
    veiculo = Veiculo(placa=placa, renavam=cidadao_cpf, cidadao_id=cidadao.id)
    db.session.add(veiculo)
    db.session.flush()
    infracao = AutoInfracao(numero_ait=f"AIT{placa}", veiculo_id=veiculo.id,
                            data_hora_infracao=datetime(2026, 1, 1, 10, 0), local_cometimento="Centro")
    db.session.add(infracao)
    db.session.flush()
    protocolo = Protocolo(numero_protocolo=f"REC{placa}", tipo_servico="Recurso JARI", status="Deferido")
    db.session.add(protocolo)
    db.session.flush()
    db.session.add(RecursoMulta(auto_infracao_id=infracao.id, protocolo_id=protocolo.id, tipo_recurso="Defesa",
                                resultado_julgamento="Deferido", anexo_resposta_jari=anexo))
    db.session.commit()
    return cidadao


def test_cidadao_so_recebe_link_dos_proprios_documentos(app, client):
    dono = _criar_recurso_de("11111111111", "AAA1A11", "/static/uploads/cidadao/teste_privado.pdf")
    _criar_recurso_de("22222222222", "BBB2B22", "/static/uploads/resposta_outro.pdf")
    token = create_access_token(identity=str(dono.id))

    response = client.get("/api/servicos/infracoes", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    infracoes = response.get_json()
    assert [i["placa_veiculo"] for i in infracoes] == ["AAA1A11"]
    link = infracoes[0]["recurso"]["anexo_resposta_jari"]
    assert link.startswith("/static/uploads/cidadao/teste_privado.pdf?token=")
    baixado = client.get(link)
    assert baixado.status_code == 200 and baixado.data == PDF
    baixado.close()

    # O link emitido para o dono não serve para o documento de outra pessoa.
    token_dono = link.split("token=", 1)[1]
    assert client.get(f"/static/uploads/resposta_outro.pdf?token={token_dono}").status_code == 403


def test_resposta_de_erro_nao_recebe_links_assinados(client):
    response = client.get("/api/servicos/infracoes")
    assert response.status_code == 401
    assert b"token=" not in response.data
