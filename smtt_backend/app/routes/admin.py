# app/routes/admin.py
import os
import json
import uuid
from werkzeug.utils import secure_filename
from flask import Blueprint, jsonify, request
from app.extensions import db
from app.models.servicos import Veiculo, AutoInfracao, RecursoMulta, Protocolo, TipoInfracaoCTB, SolicitacaoEvento, SolicitacaoAlvara, MensagemOuvidoria
from app.models.portal import AlertaTransito, Noticia, PopupInicio
from urllib.parse import urlsplit
from datetime import datetime
from app.utils.timezone import get_brasilia_time
from app.services.email import enviar_resposta_ouvidoria, enviar_resposta_evento
from app.utils.uploads import delete_upload, save_upload, validate_upload
from app.utils.eventos import validar_periodo, validar_documentos
import random
from sqlalchemy.orm import contains_eager, joinedload, selectinload

admin_bp = Blueprint('admin', __name__, url_prefix='/api/admin')

from app.routes.admin_registros import registrar_gestao
registrar_gestao(admin_bp)

from flask_jwt_extended import verify_jwt_in_request, get_jwt
from app.utils.cargos import FASES_INFRACAO, cargo_das_claims, pode_acessar, pode_acessar_registro, promover_fase_infracao

def _recurso_da_requisicao():
    partes = [parte for parte in request.path.removeprefix('/api/admin/').split('/') if parte]
    if not partes:
        return None
    recurso = partes[0]
    if recurso == 'tipos-infracao':
        return 'infracoes'
    if recurso == 'registros':
        return 'registros' if len(partes) == 1 else partes[1]
    return recurso

@admin_bp.before_request
def verificar_se_eh_admin():
    # Ignora preflight do CORS
    if request.method == 'OPTIONS':
        return
        
    try:
        verify_jwt_in_request()
        claims = get_jwt()
        cargo = cargo_das_claims(claims)
        recurso = _recurso_da_requisicao()
        permitido = pode_acessar(cargo, recurso)
        if cargo == 'agente_transito' and recurso == 'eventos':
            permitido = request.method == 'GET' and request.path.rstrip('/') == '/api/admin/eventos'
        if cargo != 'administrador' and request.path.startswith('/api/admin/registros/'):
            permitido = pode_acessar_registro(cargo, recurso)
        if not cargo or not permitido:
            return jsonify({"erro": "Acesso negado para o seu cargo."}), 403
    except Exception as e:
        return jsonify({"erro": "Autenticação necessária.", "detalhes": str(e)}), 401


# ==========================================
# POPUP DA PÁGINA INICIAL
# ==========================================
@admin_bp.route('/popup-inicio', methods=['GET', 'PUT'])
def configurar_popup_inicio():
    popup = db.session.get(PopupInicio, 1)
    if request.method == 'GET':
        return jsonify(popup.to_dict() if popup else {
            'titulo': '', 'imagem_url': None, 'link_url': '', 'ativo': False,
        })

    titulo = request.form.get('titulo', '').strip()
    link = request.form.get('link_url', '').strip()
    ativo = request.form.get('ativo')
    if not titulo or len(titulo) > 255:
        return jsonify(erro='Informe uma descrição da imagem de até 255 caracteres.'), 400
    if ativo not in ('true', 'false'):
        return jsonify(erro='Informe se o popup está ativo.'), 400
    try:
        url = urlsplit(link)
        link_valido = (url.scheme.lower() in ('http', 'https') and url.hostname
                       and not url.username and not url.password)
    except ValueError:
        link_valido = False
    if link and (len(link) > 2048 or not link_valido or any(c.isspace() for c in link)
                 or '\\' in link or any(ord(c) < 32 for c in link)):
        return jsonify(erro='Informe um link completo válido, começando com https:// ou http://.'), 400
    imagem = request.files.get('imagem')
    if imagem and not validate_upload(imagem, {'.png', '.jpg', '.jpeg'}):
        return jsonify(erro='Envie uma imagem PNG ou JPG válida dentro do limite de upload.'), 400
    if ativo == 'true' and not imagem and not (popup and popup.imagem_url):
        return jsonify(erro='Envie uma imagem antes de ativar o popup.'), 400

    popup = popup or PopupInicio(id=1)
    antiga = popup.imagem_url
    nova = None
    try:
        if imagem:
            ext = os.path.splitext(imagem.filename)[1].lower()
            nova = save_upload(imagem, f'popup/popup_{uuid.uuid4().hex}{ext}')
            popup.imagem_url = nova
        popup.titulo, popup.link_url, popup.ativo = titulo, link, ativo == 'true'
        db.session.add(popup)
        db.session.commit()
    except Exception:
        db.session.rollback()
        if nova:
            try:
                delete_upload(nova)
            except Exception:
                pass
        raise
    if nova and antiga:
        try:
            delete_upload(antiga)
        except Exception:
            from flask import current_app
            current_app.logger.exception('Não foi possível remover a imagem antiga do popup')
    return jsonify(popup.to_dict())


# 1. INFRAÇÕES (Lançamento de Multas)
@admin_bp.route('/infracoes', methods=['POST'])
def registrar_infracao():
    dados = request.get_json()
    referencia = dados.get('ponto_referencia')
    if referencia is not None and (not isinstance(referencia, str) or len(referencia) > 255):
        return jsonify(erro='O ponto de referência deve ter até 255 caracteres.'), 400
    if dados.get('fase_atual', 'Autuação') not in FASES_INFRACAO:
        return jsonify({"erro": "Fase da multa inválida."}), 400
    placa = dados.get('placa', '').upper()
    codigo_ctb = dados.get('codigo_infracao')
    
    # 1. Verifica ou cria o Veículo
    veiculo = Veiculo.query.filter_by(placa=placa).first()
    if not veiculo:
        veiculo = Veiculo(placa=placa)
        db.session.add(veiculo)
        db.session.flush() 
        
    # Atualiza características físicas do veículo se fornecidas
    if dados.get('ano_fabricacao'):
        try:
            veiculo.ano_fabricacao = int(dados.get('ano_fabricacao'))
        except ValueError:
            pass
    if dados.get('marca_modelo'):
        veiculo.marca_modelo = dados.get('marca_modelo')
    if dados.get('cor'):
        veiculo.cor = dados.get('cor')
    if dados.get('uf'):
        veiculo.uf = dados.get('uf').upper()
        
    # 2. Verifica ou cria o TIPO de Infração (Evita erro de Foreign Key no Supabase)
    tipo_infracao = TipoInfracaoCTB.query.filter_by(codigo_infracao=codigo_ctb).first()
    if not tipo_infracao:
        tipo_infracao = TipoInfracaoCTB(
            codigo_infracao=codigo_ctb,
            descricao=dados.get('descricao_infracao', 'Descrição não informada'),
            amparo_legal=dados.get('amparo_legal', 'Art. 181, XVII'),
            gravidade=dados.get('gravidade', 'Média'),
            pontos=int(dados.get('pontos', 4)),
            valor_base=float(dados.get('valor_final', 0.00))
        )
        db.session.add(tipo_infracao)
        db.session.flush()

    numero_ait_input = dados.get('numero_ait', '').upper().strip()
    if numero_ait_input:
        if AutoInfracao.query.filter_by(numero_ait=numero_ait_input).first():
            return jsonify({"erro": f"O Auto de Infração {numero_ait_input} já está cadastrado."}), 400
        numero_gerado = numero_ait_input
    else:
        numero_gerado = f"AIT{random.randint(100000, 999999)}"
    
    try:
        data_hora_infracao = datetime.strptime(dados['data_hora_infracao'], "%Y-%m-%d %H:%M:%S")
        data_vencimento = None
        if dados.get('data_vencimento_defesa'):
            data_vencimento = datetime.strptime(dados['data_vencimento_defesa'], "%Y-%m-%d").date()
    except ValueError:
        return jsonify({"erro": "Formato de data inválido."}), 400
        
    # Parse de novas datas adicionais
    data_expedicao = None
    if dados.get('data_expedicao'):
        try:
            data_expedicao = datetime.strptime(dados['data_expedicao'], "%Y-%m-%d").date()
        except ValueError:
            pass
            
    data_vencimento_boleto = None
    if dados.get('data_vencimento_boleto'):
        try:
            data_vencimento_boleto = datetime.strptime(dados['data_vencimento_boleto'], "%Y-%m-%d").date()
        except ValueError:
            pass
    
    # 3. Grava o Auto de Infração
    nova_infracao = AutoInfracao(
        numero_ait=numero_gerado,
        veiculo_id=veiculo.id, 
        data_hora_infracao=data_hora_infracao,
        local_cometimento=dados.get('local_cometimento', 'Local não informado'),
        ponto_referencia=dados.get('ponto_referencia') or None,
        valor_final=dados.get('valor_final', 0.00),
        codigo_infracao=codigo_ctb,
        data_vencimento_defesa=data_vencimento,
        
        # Novos campos legais, fiscais e medições
        observacoes=dados.get('observacoes'),
        agente_aparelho=dados.get('agente_aparelho'),
        desdobramento=dados.get('desdobramento', '1'),
        medicao_aferida=dados.get('medicao_aferida'),
        medicao_considerada=dados.get('medicao_considerada'),
        medicao_regulamentada=dados.get('medicao_regulamentada'),
        codigo_renainf=dados.get('codigo_renainf'),
        numero_nait=dados.get('numero_nait'),
        numero_nip=dados.get('numero_nip'),
        data_expedicao=data_expedicao,
        linha_digitavel=dados.get('linha_digitavel'),
        nosso_numero=dados.get('nosso_numero'),
        data_vencimento_boleto=data_vencimento_boleto,
        fase_atual=promover_fase_infracao(
            dados.get('fase_atual', 'Autuação'),
            dados.get('numero_nait'),
            dados.get('numero_nip'),
        )
    )
    
    db.session.add(nova_infracao)
    db.session.commit()
    
    return jsonify({
        "mensagem": "Infração registrada com sucesso pelo equipamento/agente!",
        "numero_ait": numero_gerado
    }), 201


@admin_bp.route('/infracoes', methods=['GET'])
def listar_infracoes():
    infracoes = AutoInfracao.query.options(joinedload(AutoInfracao.veiculo), joinedload(AutoInfracao.tipo)).order_by(AutoInfracao.criado_em.desc()).all()
    return jsonify([i.to_dict() for i in infracoes]), 200


@admin_bp.route('/infracoes/<int:id>', methods=['PUT'])
def atualizar_infracao(id):
    infracao = AutoInfracao.query.get_or_404(id)
    dados = request.get_json()
    
    if 'numero_nait' in dados:
        infracao.numero_nait = dados['numero_nait']
    if 'numero_nip' in dados:
        infracao.numero_nip = dados['numero_nip']
    if 'data_expedicao' in dados:
        if dados['data_expedicao']:
            try:
                infracao.data_expedicao = datetime.strptime(dados['data_expedicao'], "%Y-%m-%d").date()
            except ValueError:
                pass
        else:
            infracao.data_expedicao = None
    if 'linha_digitavel' in dados:
        infracao.linha_digitavel = dados['linha_digitavel']
    if 'nosso_numero' in dados:
        infracao.nosso_numero = dados['nosso_numero']
    if 'data_vencimento_boleto' in dados:
        if dados['data_vencimento_boleto']:
            try:
                infracao.data_vencimento_boleto = datetime.strptime(dados['data_vencimento_boleto'], "%Y-%m-%d").date()
            except ValueError:
                pass
        else:
            infracao.data_vencimento_boleto = None
    if 'fase_atual' in dados:
        if dados['fase_atual'] not in FASES_INFRACAO:
            return jsonify({"erro": "Fase da multa inválida."}), 400
        infracao.fase_atual = dados['fase_atual']
    if 'valor_final' in dados:
        try:
            infracao.valor_final = float(dados['valor_final'])
        except (ValueError, TypeError):
            pass

    infracao.fase_atual = promover_fase_infracao(
        infracao.fase_atual,
        infracao.numero_nait,
        infracao.numero_nip,
    )
            
    db.session.commit()
    return jsonify({"mensagem": "Infração atualizada com sucesso!", "infracao": infracao.to_dict()}), 200


@admin_bp.route('/tipos-infracao', methods=['GET'])
def listar_tipos_infracao():
    codigo = request.args.get('codigo')
    if codigo:
        tipo = TipoInfracaoCTB.query.filter_by(codigo_infracao=codigo).first()
        if tipo:
            return jsonify(tipo.to_dict()), 200
        return jsonify({"erro": "Código de infração não cadastrado."}), 404
        
    tipos = TipoInfracaoCTB.query.all()
    return jsonify([t.to_dict() for t in tipos]), 200


# ==========================================
# 2. RECURSOS JARI (Análise e Julgamento)
# ==========================================
@admin_bp.route('/recursos', methods=['GET'])
def listar_recursos():
    recursos = RecursoMulta.query.outerjoin(RecursoMulta.protocolo).options(
        contains_eager(RecursoMulta.protocolo),
        joinedload(RecursoMulta.infracao).joinedload(AutoInfracao.veiculo),
        selectinload(RecursoMulta.anexos),
    ).order_by(Protocolo.criado_em.asc().nulls_last(), RecursoMulta.id.asc()).all()
    resultado = []
    
    for r in recursos:
        resultado.append({
            "id": r.id,
            "tipo_recurso": r.tipo_recurso,
            "resultado_julgamento": r.resultado_julgamento,
            "justificativa_julgamento": r.justificativa_julgamento,
            "data_julgamento": r.data_julgamento.strftime("%d/%m/%Y") if r.data_julgamento else None,
            "anexo_resposta_jari": r.anexo_resposta_jari,
            "arquivo_recurso_cidadao": r.arquivo_recurso_cidadao,
            "anexos": [{"caminho_arquivo": a.caminho_arquivo, "nome_original": a.nome_original} for a in r.anexos],
            "protocolo": {"numero_protocolo": r.protocolo.numero_protocolo} if r.protocolo else {},
            "criado_em": r.protocolo.criado_em.strftime("%d/%m/%Y %H:%M") if r.protocolo and r.protocolo.criado_em else None,
            "infracao": {
                "numero_ait": r.infracao.numero_ait if r.infracao else "N/A",
                "placa_veiculo": r.infracao.veiculo.placa if r.infracao and r.infracao.veiculo else "N/A"
            }
        })
    return jsonify(resultado), 200

@admin_bp.route('/recursos/<int:id>/julgar', methods=['PUT'])
def julgar_recurso(id):
    recurso = RecursoMulta.query.get_or_404(id)
    
    # Como agora enviamos arquivo, usamos request.form em vez de request.get_json()
    decisao = request.form.get('decisao')
    justificativa = request.form.get('justificativa_jari')
    
    # LÓGICA DE UPLOAD DE ARQUIVO
    arquivo = request.files.get('arquivo_resposta')
    if arquivo and arquivo.filename != '':
        # 1. Cria a pasta 'uploads' dentro de 'app/static' caso não exista
        
        # 2. Limpa o nome do arquivo (tira espaços e caracteres especiais) e salva
        nome_seguro = secure_filename(f"resposta_{id}_{arquivo.filename}")
        if not validate_upload(arquivo):
            return jsonify({"erro": "Envie um arquivo PDF, PNG ou JPEG válido de até 10 MB."}), 400
        recurso.anexo_resposta_jari = save_upload(arquivo, nome_seguro)

    # Atualiza as informações normais do julgamento
    recurso.resultado_julgamento = decisao
    recurso.justificativa_julgamento = justificativa
    recurso.data_julgamento = get_brasilia_time().date()
    
    if recurso.protocolo:
        recurso.protocolo.status = 'Concluído'
        
    if recurso.infracao:
        if decisao == 'Deferido':
            recurso.infracao.fase_atual = 'Defesa Deferida (Cancelada)'
        elif decisao == 'Indeferido':
            recurso.infracao.fase_atual = 'Defesa Indeferida'
            
    db.session.commit()
    
    return jsonify({"mensagem": "Julgamento e anexos registrados com sucesso!"}), 200


# ==========================================
# 3. VEÍCULOS (Detran Municipal)
# ==========================================
@admin_bp.route('/veiculos', methods=['POST'])
def registrar_veiculo_frota():
    dados = request.get_json()
    placa = dados.get('placa', '').upper()
    
    if Veiculo.query.filter_by(placa=placa).first():
        return jsonify({"erro": "Este veículo já está cadastrado na frota municipal."}), 400
        
    novo_veiculo = Veiculo(
        placa=placa,
        renavam=dados.get('renavam')
    )
    db.session.add(novo_veiculo)
    db.session.commit()
    
    return jsonify({"mensagem": "Veículo adicionado à base do município com sucesso!"}), 201


# ==========================================
# 4. GESTÃO DE ALERTAS (Vias Interditadas)
# ==========================================
@admin_bp.route('/alertas', methods=['GET'])
def listar_alertas_admin():
    alertas = AlertaTransito.query.order_by(AlertaTransito.id.desc()).all()
    return jsonify([a.to_dict() for a in alertas]), 200

@admin_bp.route('/alertas', methods=['POST'])
def publicar_alerta():
    dados = request.get_json(silent=True) or {}
    try:
        # datetime-local representa o horário civil de Brasília, sem conversão pelo navegador.
        inicio = datetime.strptime(dados.get('interdicao_inicio', ''), '%Y-%m-%dT%H:%M')
        fim = datetime.strptime(dados.get('interdicao_fim', ''), '%Y-%m-%dT%H:%M')
    except (ValueError, TypeError):
        return jsonify({"erro": "Informe data e hora de início e fim da interdição no horário de Brasília."}), 400
    if fim <= inicio:
        return jsonify({"erro": "O fim da interdição deve ser posterior ao início."}), 400
    novo_alerta = AlertaTransito(
        rua_bairro=dados.get('rua_bairro'),
        descricao=dados.get('descricao'),
        data_inicio=get_brasilia_time(),
        interdicao_inicio=inicio,
        interdicao_fim=fim,
        status='Ativo'
    )
    db.session.add(novo_alerta)
    db.session.commit()
    return jsonify({"mensagem": "Alerta publicado com sucesso!"}), 201

@admin_bp.route('/alertas/<int:alerta_id>/resolver', methods=['PUT'])
def resolver_alerta(alerta_id):
    alerta = AlertaTransito.query.get(alerta_id)
    if not alerta:
        return jsonify({"erro": "Alerta não encontrado"}), 404
        
    alerta.status = 'Resolvido'
    alerta.data_fim = get_brasilia_time()
    db.session.commit()
    return jsonify({"mensagem": "Alerta resolvido e removido do site."}), 200

@admin_bp.route('/alertas/<int:alerta_id>', methods=['DELETE'])
def excluir_alerta(alerta_id):
    alerta = AlertaTransito.query.get(alerta_id)
    if not alerta:
        return jsonify({"erro": "Alerta não encontrado"}), 404
        
    db.session.delete(alerta)
    db.session.commit()
    return jsonify({"mensagem": "Alerta excluído permanentemente do banco."}), 200

# ==========================================
# 5. CONSULTA DE PLACA EXTERNA (APIPlacas / Mock)
# ==========================================
@admin_bp.route('/veiculos/consulta/<placa>', methods=['GET'])
def consultar_placa_externa(placa):
    placa_limpa = placa.upper().replace('-', '').strip()
    
    # Busca o token nas variáveis de ambiente
    token = os.environ.get('APIPLACAS_TOKEN', 'placeholder')
    
    # 1. MOCK / SIMULAÇÃO DE TESTE
    if not token or token == 'placeholder' or token == '':
        print(f"[MOCK] Consultando placa {placa_limpa} sem token configurado.")
        
        # Simulação exata dos carros reais do usuário
        if placa_limpa == "QKV9D21":
            return jsonify({
                "marca_modelo": "I/CHARMING BULL KRC50",
                "cor": "PRETA",
                "ano_fabricacao": 2015,
                "renavam": "1125597916",
                "uf": "SE"
            }), 200
        elif placa_limpa == "QKZ1C12":
            return jsonify({
                "marca_modelo": "RENAULT/OROCH 16 EXP42",
                "cor": "CINZA",
                "ano_fabricacao": 2016,
                "renavam": "700320982",
                "uf": "SE"
            }), 200
        else:
            # Outros carros com dados realistas
            import random
            modelos = ["FIAT/UNO WAY 1.4", "CHEVROLET/ONIX 1.0T", "HYUNDAI/HB20 S", "TOYOTA/COROLLA XEI", "HONDA/CIVIC EXL"]
            cores = ["BRANCA", "PRETA", "PRATA", "VERMELHA", "AZUL", "CINZA"]
            return jsonify({
                "marca_modelo": random.choice(modelos),
                "cor": random.choice(cores),
                "ano_fabricacao": random.randint(2013, 2025),
                "renavam": f"00{random.randint(100000000, 999999999)}",
                "uf": random.choice(["SP", "RJ", "MG", "BA", "SE", "PE"])
            }), 200
            
    # 2. CHAMADA REAL PARA A APIPLACAS
    import requests
    url = f"https://wdapi2.com.br/consulta/{placa_limpa}/{token}"
    
    headers = {
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=7)
        if response.status_code == 200:
            dados = response.json()
            
            # Normalização dos retornos da APIPlacas
            marca = dados.get('marca', '').strip().upper()
            modelo = dados.get('modelo', '').strip().upper()
            marca_modelo = f"{marca}/{modelo}".strip().replace('  ', ' ') if (marca and modelo) else dados.get('marca_modelo', '').upper()
            
            cor = dados.get('cor', '').strip().upper()
            
            # Tenta pegar ano de fabricação ou ano do modelo
            ano = dados.get('ano', dados.get('ano_fabricacao', dados.get('anoFabricacao')))
            try:
                ano_fabricacao = int(ano) if ano else None
            except (ValueError, TypeError):
                ano_fabricacao = None
                
            renavam = dados.get('renavam', '')
            uf = dados.get('uf', '').strip().upper() or dados.get('estado', '').strip().upper() or 'SE'
            
            return jsonify({
                "marca_modelo": marca_modelo,
                "cor": cor,
                "ano_fabricacao": ano_fabricacao,
                "renavam": renavam,
                "uf": uf
            }), 200
        else:
            # Caso dê erro de cota ou token inválido, fallback para simulação
            print(f"[APIPlacas ERROR] Código {response.status_code}. Retornando fallback mock.")
            return jsonify({
                "marca_modelo": "FORD/KA SE 1.0",
                "cor": "BRANCA",
                "ano_fabricacao": 2018,
                "renavam": "00827361928",
                "uf": "SP"
            }), 200
            
    except Exception as e:
        print(f"[APIPlacas EXCEPTION] {str(e)}. Retornando fallback mock.")
        # Conexão falhou, fallback
        return jsonify({
            "marca_modelo": "VOLKSWAGEN/GOL 1.6",
            "cor": "PRATA",
            "ano_fabricacao": 2017,
            "renavam": "00736182917",
            "uf": "SE"
        }), 200


@admin_bp.route('/eventos', methods=['GET'])
def listar_eventos_admin():
    eventos = SolicitacaoEvento.query.options(joinedload(SolicitacaoEvento.protocolo)).order_by(SolicitacaoEvento.id.desc()).all()
    resultado = [e.to_dict() for e in eventos]
    if cargo_das_claims(get_jwt()) == 'agente_transito':
        for evento in resultado:
            documento = ''.join(c for c in (evento.get('cpf_cnpj') or '') if c.isdigit())
            if evento.get('cpf_cnpj') and len(documento) != 14:
                evento['cpf_cnpj'] = '***.***.***-**'
    return jsonify(resultado), 200


@admin_bp.route('/eventos', methods=['POST'])
def criar_evento_admin():
    limites = {'nome_solicitante': 150, 'cpf_cnpj': 20, 'email': 100,
               'telefone': 20, 'data_evento': 50, 'data_fim_evento': 50, 'ponto_referencia': 255, 'local_evento': 255, 'descricao': 2000}
    dados = {campo: request.form.get(campo, '').strip() for campo in limites}
    for campo, limite in limites.items():
        if (campo not in ('descricao', 'data_fim_evento', 'ponto_referencia') and not dados[campo]) or len(dados[campo]) > limite:
            return jsonify(erro=f'Preencha corretamente o campo {campo.replace("_", " ") }.'), 400
    documento = ''.join(c for c in dados['cpf_cnpj'] if c.isdigit())
    if len(documento) not in (11, 14):
        return jsonify(erro='Informe um CPF ou CNPJ com 11 ou 14 dígitos.'), 400
    dados['cpf_cnpj'] = documento
    if '@' not in dados['email'] or '.' not in dados['email'].rsplit('@', 1)[-1]:
        return jsonify(erro='Informe um e-mail válido.'), 400
    arquivos = request.files.getlist('arquivo')
    try:
        dados['data_evento'], dados['data_fim_evento'] = validar_periodo(dados['data_evento'], dados['data_fim_evento'])
        validar_documentos(arquivos)
    except ValueError as exc:
        return jsonify(erro=str(exc)), 400
    caminhos = []
    try:
        numero = f"EVE{get_brasilia_time().strftime('%Y%m%d')}{uuid.uuid4().hex[:9].upper()}"
        protocolo = Protocolo(numero_protocolo=numero, tipo_servico='Solicitação de Evento', status='Em Análise')
        db.session.add(protocolo)
        db.session.flush()
        anexos = []
        for arquivo in arquivos:
            extensao = os.path.splitext(secure_filename(arquivo.filename))[1].lower()
            caminho = save_upload(arquivo, f'eventos/evento_{numero}_{uuid.uuid4().hex}{extensao}')
            caminhos.append(caminho)
            anexos.append({'caminho_arquivo': caminho, 'nome_original': arquivo.filename[:150]})
        evento = SolicitacaoEvento(protocolo_id=protocolo.id, caminho_arquivo=caminhos[0], anexos_evento=anexos[1:], **dados)
        db.session.add(evento)
        db.session.commit()
    except Exception:
        db.session.rollback()
        for caminho in caminhos:
            delete_upload(caminho)
        return jsonify(erro='Não foi possível cadastrar o evento. Tente novamente.'), 500
    return jsonify(mensagem='Evento cadastrado com sucesso.', protocolo=numero, registro=evento.to_dict()), 201


@admin_bp.route('/ouvidoria', methods=['GET'])
def listar_ouvidoria_admin():
    mensagens = MensagemOuvidoria.query.options(joinedload(MensagemOuvidoria.protocolo)).order_by(MensagemOuvidoria.id.desc()).all()
    return jsonify([mensagem.to_dict() for mensagem in mensagens]), 200


@admin_bp.route('/ouvidoria/<int:id>', methods=['PUT'])
def atualizar_ouvidoria_admin(id):
    mensagem = db.get_or_404(MensagemOuvidoria, id)
    dados = request.get_json(silent=True) or {}
    status = str(dados.get('status', '')).strip()
    resposta = str(dados.get('resposta', '')).strip()
    status_permitidos = {'Recebida', 'Em atendimento', 'Respondida', 'Arquivada'}

    if status not in status_permitidos:
        return jsonify({"erro": "Status inválido."}), 400
    if len(resposta) > 4000:
        return jsonify({"erro": "A resposta deve ter no máximo 4000 caracteres."}), 400
    if status == 'Respondida' and not resposta:
        return jsonify({"erro": "Informe a resposta antes de concluir o atendimento."}), 400

    enviar_resposta = status == 'Respondida' and (
        mensagem.protocolo.status != 'Respondida' or mensagem.resposta != resposta
    )
    if enviar_resposta and not enviar_resposta_ouvidoria(
        mensagem.email, mensagem.nome, mensagem.protocolo.numero_protocolo, resposta
    ):
        return jsonify({"erro": "Não foi possível enviar a resposta por e-mail. O atendimento não foi alterado. Verifique a configuração de e-mail e tente novamente."}), 502

    mensagem.protocolo.status = status
    mensagem.resposta = resposta or None
    if status != 'Respondida':
        mensagem.respondido_em = None
    elif enviar_resposta:
        mensagem.respondido_em = get_brasilia_time()
    db.session.commit()
    aviso = "Resposta enviada por e-mail ao cidadão e atendimento atualizado." if enviar_resposta else "Atendimento atualizado com sucesso."
    return jsonify({"mensagem": aviso, "registro": mensagem.to_dict()}), 200


@admin_bp.route('/eventos/<int:id>/julgar', methods=['PUT'])
def julgar_evento(id):
    evento = SolicitacaoEvento.query.get_or_404(id)
    
    if request.is_json:
        dados = request.get_json()
        decisao = dados.get('decisao')
        parecer = dados.get('justificativa_jari')
    else:
        decisao = request.form.get('decisao')
        parecer = request.form.get('justificativa_jari')
        
    if not decisao:
        return jsonify({"erro": "A decisão é obrigatória."}), 400
    if decisao not in {'Aguardando Análise', 'Em Análise', 'Aprovado', 'Negado'}:
        return jsonify({"erro": "Status de análise inválido."}), 400
    finalizado = decisao in {'Aprovado', 'Negado'}
    parecer = (parecer or '').strip()
    if finalizado and not parecer:
        return jsonify({"erro": "Informe o parecer técnico para aprovar ou negar a solicitação."}), 400

    evento.resposta_analise = parecer
    arquivo_resposta = request.files.get('arquivo_resposta')
    if arquivo_resposta and arquivo_resposta.filename:
        if not validate_upload(arquivo_resposta):
            return jsonify({"erro": "Envie um anexo PDF, PNG ou JPEG válido de até 10 MB."}), 400
        arquivo_resposta.stream.seek(0, os.SEEK_END)
        tamanho = arquivo_resposta.stream.tell()
        arquivo_resposta.stream.seek(0)
        if tamanho > 10 * 1024 * 1024:
            return jsonify({"erro": "O anexo deve ter no máximo 10 MB."}), 400
        extensao = os.path.splitext(secure_filename(arquivo_resposta.filename))[1].lower()
        if extensao not in {'.pdf', '.png', '.jpg', '.jpeg', '.doc', '.docx'}:
            return jsonify({"erro": "Envie um anexo PDF, DOC, DOCX, PNG ou JPEG."}), 400
        numero_proto = evento.protocolo.numero_protocolo if evento.protocolo else f"EVENTO{id}"
        nome_seguro = secure_filename(f"resposta_{numero_proto}_{uuid.uuid4().hex}{extensao}")
        evento.anexo_resposta = save_upload(arquivo_resposta, f"eventos/respostas/{nome_seguro}")
    
    if evento.protocolo:
        evento.protocolo.status = decisao
        
    db.session.commit()
    if not finalizado:
        return jsonify({"mensagem": "Status da análise do evento atualizado com sucesso!"}), 200
    email_enviado = enviar_resposta_evento(
        evento.email, evento.nome_solicitante,
        evento.protocolo.numero_protocolo, decisao, evento.resposta_analise,
    )
    mensagem = (
        "Solicitação de evento julgada com sucesso! Resposta enviada por e-mail ao solicitante."
        if email_enviado else
        "Solicitação de evento julgada e salva, mas não foi possível enviar o e-mail. "
        "Tente salvar a decisão novamente para reenviar a resposta."
    )
    return jsonify({"mensagem": mensagem, "email_enviado": email_enviado}), 200


@admin_bp.route('/alvaras', methods=['GET'])
def listar_alvaras_admin():
    alvaras = SolicitacaoAlvara.query.options(joinedload(SolicitacaoAlvara.protocolo)).order_by(SolicitacaoAlvara.id.desc()).all()
    resultado = [a.to_dict() for a in alvaras]
    return jsonify(resultado), 200


@admin_bp.route('/alvaras/<int:id>/julgar', methods=['PUT'])
def julgar_alvara(id):
    alvara = SolicitacaoAlvara.query.get_or_404(id)
    
    # Se vier multipart/form-data
    decisao = request.form.get('decisao')
    parecer = request.form.get('justificativa_jari')
    
    # Se vier JSON
    if not decisao and request.is_json:
        dados = request.get_json()
        decisao = dados.get('decisao')
        parecer = dados.get('justificativa_jari')
        
    if not decisao:
        return jsonify({"erro": "A decisão é obrigatória."}), 400
        
    alvara.resposta_analise = parecer or f"Solicitação avaliada pela equipe e classificada como: {decisao}."
    
    # Salvar arquivo do alvará emitido se aprovado e enviado
    if decisao == 'Aprovado' and 'arquivo_alvara' in request.files:
        file = request.files['arquivo_alvara']
        if file and file.filename != '':
            numero_proto = alvara.protocolo.numero_protocolo if alvara.protocolo else f"ALV{id}"
            nome_seguro = secure_filename(f"emitido_{numero_proto}_{file.filename}")
            if not validate_upload(file):
                return jsonify({"erro": "Envie um arquivo PDF, PNG ou JPEG válido de até 10 MB."}), 400
            alvara.caminho_alvara_emitido = save_upload(file, f"emitidos/{nome_seguro}")
            
    if alvara.protocolo:
        alvara.protocolo.status = decisao
        
    db.session.commit()
    return jsonify({"mensagem": "Solicitação de alvará/permissionário julgada com sucesso!"}), 200


@admin_bp.route('/noticias', methods=['GET'])
def listar_noticias_admin():
    noticias = Noticia.query.order_by(Noticia.criado_em.desc()).all()
    return jsonify([n.to_dict() for n in noticias]), 200


def _validar_campos_noticia(titulo, subtitulo, conteudo, categoria):
    limites = {
        "Título": (titulo, 140),
        "Subtítulo": (subtitulo, 240),
        "Conteúdo": (conteudo, 20000),
        "Categoria": (categoria, 100),
    }
    for campo, (valor, limite) in limites.items():
        if valor is not None and len(valor) > limite:
            return f"{campo} deve ter no máximo {limite} caracteres."
    return None

def _preparar_fotos_noticia(noticia=None):
    atuais = list(noticia.imagens_urls or []) if noticia else []
    mantidas = atuais
    if 'imagens_mantidas' in request.form:
        try:
            mantidas = json.loads(request.form['imagens_mantidas'])
        except (ValueError, TypeError):
            return None, 'Lista de fotos inválida.'
        if (not isinstance(mantidas, list)
                or any(not isinstance(url, str) or url not in atuais for url in mantidas)
                or len(set(mantidas)) != len(mantidas)):
            return None, 'Selecione apenas fotos já vinculadas à notícia.'
    capas = [f for f in request.files.getlist('imagem') if f.filename]
    extras = [f for f in request.files.getlist('imagens') if f.filename]
    if len(capas) > 1 or len(mantidas) + len(extras) > 9:
        return None, 'Envie uma capa e no máximo 9 fotos na galeria.'
    if any(not validate_upload(f, {'.png', '.jpg', '.jpeg'}) for f in capas + extras):
        return None, 'Envie imagens PNG ou JPEG válidas de até 10 MB por foto.'
    return (mantidas, capas, extras), None


def _salvar_fotos_noticia(noticia, fotos):
    mantidas, capas, extras = fotos
    antigas = list(noticia.imagens_urls or [])
    removidas = [url for url in antigas if url not in mantidas]
    novas = []
    try:
        def salvar(file):
            ext = os.path.splitext(secure_filename(file.filename))[1].lower()
            url = save_upload(file, f"noticias/news_{uuid.uuid4().hex}{ext}")
            novas.append(url)
            return url

        if capas:
            capa_antiga = noticia.imagem_url
            noticia.imagem_url = salvar(capas[0])
            if capa_antiga:
                removidas.append(capa_antiga)
        noticia.imagens_urls = mantidas + [salvar(file) for file in extras]
        db.session.add(noticia)
        db.session.commit()
    except Exception:
        db.session.rollback()
        for url in novas:
            try:
                delete_upload(url)
            except Exception:
                pass
        raise
    # Só remove os arquivos antigos depois da confirmação no banco.
    for url in set(removidas):
        try:
            delete_upload(url)
        except Exception:
            from flask import current_app
            current_app.logger.exception('Falha ao remover foto antiga de notícia')


@admin_bp.route('/noticias', methods=['POST'])
def criar_noticia_admin():
    titulo = request.form.get('titulo')
    subtitulo = request.form.get('subtitulo', '')
    conteudo = request.form.get('conteudo')
    categoria = request.form.get('categoria', 'Geral')
    if not titulo or not conteudo:
        return jsonify({"erro": "Título e Conteúdo são obrigatórios."}), 400
    erro = _validar_campos_noticia(titulo, subtitulo, conteudo, categoria)
    if erro:
        return jsonify({"erro": erro}), 400
    fotos, erro = _preparar_fotos_noticia()
    if erro:
        return jsonify({"erro": erro}), 400
    noticia = Noticia(titulo=titulo, subtitulo=subtitulo, conteudo=conteudo, categoria=categoria)
    _salvar_fotos_noticia(noticia, fotos)
    return jsonify({"mensagem": "Notícia criada com sucesso!", "noticia": noticia.to_dict()}), 201


@admin_bp.route('/noticias/<int:id>', methods=['PUT'])
def editar_noticia_admin(id):
    noticia = Noticia.query.get_or_404(id)
    titulo = request.form.get('titulo')
    subtitulo = request.form.get('subtitulo', '')
    conteudo = request.form.get('conteudo')
    categoria = request.form.get('categoria', 'Geral')
    erro = _validar_campos_noticia(titulo, subtitulo, conteudo, categoria)
    if erro:
        return jsonify({"erro": erro}), 400
    fotos, erro = _preparar_fotos_noticia(noticia)
    if erro:
        return jsonify({"erro": erro}), 400
    if titulo:
        noticia.titulo = titulo
    if subtitulo is not None:
        noticia.subtitulo = subtitulo
    if conteudo:
        noticia.conteudo = conteudo
    if categoria:
        noticia.categoria = categoria
    _salvar_fotos_noticia(noticia, fotos)
    return jsonify({"mensagem": "Notícia editada com sucesso!", "noticia": noticia.to_dict()}), 200


@admin_bp.route('/noticias/<int:id>', methods=['DELETE'])
def excluir_noticia_admin(id):
    noticia = Noticia.query.get_or_404(id)
    urls = list(noticia.imagens_urls or []) + ([noticia.imagem_url] if noticia.imagem_url else [])
    db.session.delete(noticia)
    db.session.commit()
    for url in set(urls):
        try:
            delete_upload(url)
        except Exception:
            from flask import current_app
            current_app.logger.exception('Falha ao remover foto de notícia excluída')
    return jsonify({"mensagem": "Notícia excluída com sucesso!"}), 200
