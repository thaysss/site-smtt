import unittest
from io import BytesIO
from unittest.mock import patch
from flask_jwt_extended import create_access_token
from app import create_app
from app.extensions import db
from app.models.servicos import Protocolo, SolicitacaoEvento


class TestAdminEventos(unittest.TestCase):
    def setUp(self):
        self.app = create_app({'TESTING': True, 'SQLALCHEMY_DATABASE_URI': 'sqlite:///:memory:', 'JWT_SECRET_KEY': 'test-secret-key-at-least-thirty-two-characters'})
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def headers(self, cargo):
        token = create_access_token(identity='gestor', additional_claims={'cargo': cargo})
        return {'Authorization': f'Bearer {token}'}

    def dados(self):
        return dict(nome_solicitante='Responsável', cpf_cnpj='123.456.789-01', email='gestor@example.com', telefone='79999999999', data_evento='2026-11-10T14:30', local_evento='Praça central', descricao='Evento cultural', arquivo=(BytesIO(b'%PDF-1.4\nexample'), 'requerimento.pdf'))

    def test_guarda_recebe_detalhes_completos_com_cpf_mascarado(self):
        protocolo = Protocolo(numero_protocolo='EVT-GUARDA', tipo_servico='Solicitação de Evento')
        db.session.add(protocolo)
        db.session.flush()
        evento = SolicitacaoEvento(
            protocolo_id=protocolo.id, nome_solicitante='Maria', cpf_cnpj='123.456.789-01',
            email='maria@example.com', telefone='79999999999', data_evento='2026-11-10',
            local_evento='Praça central', descricao='Evento cultural',
            caminho_arquivo='/static/uploads/eventos/teste.pdf',
            resposta_analise='Parecer técnico completo', anexo_resposta='/static/uploads/resposta.pdf',
        )
        db.session.add(evento)
        db.session.commit()
        esperado = evento.to_dict()
        for documento in ('123.456.789-01', '12345678901', '123', ''):
            evento.cpf_cnpj = documento
            db.session.commit()
            resposta = self.client.get('/api/admin/eventos', headers=self.headers('agente_transito'))
            self.assertEqual(resposta.status_code, 200)
            recebido = resposta.get_json()[0]
            for campo in ('caminho_arquivo', 'anexo_resposta'):
                self.assertIn('?token=', recebido[campo])
                recebido[campo] = recebido[campo].split('?token=', 1)[0]
            self.assertEqual(recebido, {**esperado, 'cpf_cnpj': '***.***.***-**' if documento else ''})
        evento.cpf_cnpj = '12.345.678/0001-99'
        db.session.commit()
        self.assertEqual(self.client.get('/api/admin/eventos', headers=self.headers('agente_transito')).get_json()[0]['cpf_cnpj'], evento.cpf_cnpj)
        evento.cpf_cnpj = '12345678901'
        db.session.commit()
        self.assertEqual(self.client.get('/api/admin/eventos', headers=self.headers('administrador')).get_json()[0]['cpf_cnpj'], '12345678901')

    @patch('app.routes.admin.enviar_resposta_evento')
    def test_julgamento_envia_email_e_preserva_decisao_se_envio_falhar(self, enviar):
        protocolo = Protocolo(numero_protocolo='EVT-TESTE', tipo_servico='Solicitação de Evento')
        db.session.add(protocolo)
        db.session.flush()
        evento = SolicitacaoEvento(
            protocolo_id=protocolo.id, nome_solicitante='Maria', cpf_cnpj='123',
            email='maria@example.com', telefone='123', data_evento='2026-11-10',
            caminho_arquivo='/static/uploads/eventos/teste.pdf',
        )
        db.session.add(evento)
        db.session.commit()
        for decisao, sucesso in [('Aprovado', True), ('Negado', False), ('Negado', True)]:
            enviar.return_value = sucesso
            resposta = self.client.put(
                f'/api/admin/eventos/{evento.id}/julgar',
                json={'decisao': decisao, 'justificativa_jari': 'Parecer técnico'},
                headers=self.headers('supervisor'),
            )
            self.assertEqual(resposta.status_code, 200)
            self.assertEqual(resposta.get_json()['email_enviado'], sucesso)
            self.assertEqual(db.session.get(Protocolo, protocolo.id).status, decisao)
            enviar.assert_called_with('maria@example.com', 'Maria', 'EVT-TESTE', decisao, 'Parecer técnico')

        enviar.reset_mock()
        for status in ('Em Análise', 'Aguardando Análise'):
            resposta = self.client.put(
                f'/api/admin/eventos/{evento.id}/julgar',
                data={'decisao': status, 'justificativa_jari': ''},
                headers=self.headers('supervisor'),
            )
            self.assertEqual(resposta.status_code, 200)
            self.assertEqual(db.session.get(Protocolo, protocolo.id).status, status)
        enviar.assert_not_called()

        for status, parecer in [('Inválido', 'Parecer'), ('Aprovado', ' '), ('Negado', '')]:
            resposta = self.client.put(
                f'/api/admin/eventos/{evento.id}/julgar',
                json={'decisao': status, 'justificativa_jari': parecer},
                headers=self.headers('supervisor'),
            )
            self.assertEqual(resposta.status_code, 400)
            self.assertEqual(db.session.get(Protocolo, protocolo.id).status, 'Aguardando Análise')
        enviar.assert_not_called()

    @patch('app.services.email.enviar_email', return_value=True)
    def test_email_contem_protocolo_decisao_e_parecer(self, enviar):
        from app.services.email import enviar_resposta_evento
        self.assertTrue(enviar_resposta_evento('maria@example.com', 'Maria', 'EVT-TESTE', 'Aprovado', 'Via liberada.'))
        destinatario, assunto, corpo = enviar.call_args.args
        self.assertEqual(destinatario, 'maria@example.com')
        self.assertIn('EVT-TESTE', assunto)
        for texto in ('Maria', 'EVT-TESTE', 'Aprovado', 'Via liberada.', 'anexos'):
            self.assertIn(texto, corpo)

    @patch('app.routes.admin.save_upload', return_value='/static/uploads/eventos/teste.pdf')
    def test_criar_e_listar_com_cargos_autorizados(self, upload):
        for cargo in ('administrador', 'supervisor', 'analista'):
            resposta = self.client.post('/api/admin/eventos', data=self.dados(), headers=self.headers(cargo))
            self.assertEqual(resposta.status_code, 201, resposta.get_json())
            registro = resposta.get_json()['registro']
            self.assertLessEqual(len(registro['numero_protocolo']), 20)
            self.assertEqual(registro['status'], 'Em Análise')
            self.assertEqual(registro['cpf_cnpj'], '12345678901')
            self.assertEqual(registro['data_evento'], '2026-11-10T14:30')
        self.assertEqual(SolicitacaoEvento.query.count(), 3)
        self.assertEqual(Protocolo.query.count(), 3)
        self.assertEqual(len(self.client.get('/api/admin/eventos', headers=self.headers('analista')).get_json()), 3)

    def test_bloqueia_sem_permissao(self):
        self.assertEqual(self.client.post('/api/admin/eventos', data=self.dados()).status_code, 401)
        self.assertEqual(self.client.post('/api/admin/eventos', data=self.dados(), headers=self.headers('agente_transito')).status_code, 403)
        self.assertEqual(Protocolo.query.count(), 0)

    @patch('app.routes.admin.save_upload', return_value='/static/uploads/eventos/teste.pdf')
    def test_agente_consulta_detalhes_sem_alterar(self, upload):
        criado = self.client.post('/api/admin/eventos', data=self.dados(), headers=self.headers('supervisor'))
        evento_id = criado.get_json()['registro']['id']
        headers = self.headers('agente_transito')
        resposta = self.client.get('/api/admin/eventos', headers=headers)
        self.assertEqual(resposta.status_code, 200)
        evento = resposta.get_json()[0]
        self.assertEqual(evento, {**criado.get_json()['registro'], 'cpf_cnpj': '***.***.***-**'})
        self.assertEqual(evento['local_evento'], 'Praça central')
        self.assertEqual(evento['data_evento'], '2026-11-10T14:30')
        self.assertEqual(self.client.get('/api/admin/eventos').status_code, 401)
        for metodo, url in [
            ('post', '/api/admin/eventos'),
            ('put', f'/api/admin/eventos/{evento_id}/julgar'),
            ('get', '/api/admin/registros/eventos'),
            ('put', f'/api/admin/registros/eventos/{evento_id}'),
            ('delete', f'/api/admin/registros/eventos/{evento_id}'),
        ]:
            self.assertEqual(getattr(self.client, metodo)(url, headers=headers).status_code, 403, url)
        db.session.expire_all()
        self.assertEqual(SolicitacaoEvento.query.count(), 1)
        self.assertEqual(db.session.get(SolicitacaoEvento, evento_id).protocolo.status, 'Em Análise')

    @patch('app.routes.admin.save_upload')
    def test_rejeita_dados_e_anexos_invalidos(self, upload):
        for campo, valor in [('data_evento', 'inválida'), ('data_evento', '2026-11-10T14:30+00:00'), ('nome_solicitante', ' '), ('email', 'invalido'), ('cpf_cnpj', '123'), ('local_evento', 'x' * 256), ('arquivo', (BytesIO(b'invalido'), 'teste.pdf')), ('arquivo', None)]:
            dados = self.dados()
            dados[campo] = valor
            resposta = self.client.post('/api/admin/eventos', data=dados, headers=self.headers('supervisor'))
            self.assertEqual(resposta.status_code, 400, resposta.get_json())
        upload.assert_not_called()
        self.assertEqual(Protocolo.query.count(), 0)

    @patch('app.routes.admin.save_upload', side_effect=RuntimeError('storage unavailable'))
    def test_falha_de_upload_desfaz_protocolo(self, upload):
        resposta = self.client.post('/api/admin/eventos', data=self.dados(), headers=self.headers('supervisor'))
        self.assertEqual(resposta.status_code, 500)
        self.assertEqual(Protocolo.query.count(), 0)

    def test_periodo_referencia_e_multiplos_documentos_nos_dois_cadastros(self):
        for publico in (False, True):
            with self.subTest(publico=publico), patch('app.routes.public.enviar_protocolo'), patch(
                'app.routes.public.save_upload' if publico else 'app.routes.admin.save_upload',
                side_effect=['/static/uploads/eventos/primeiro.pdf', '/static/uploads/eventos/segundo.pdf'],
            ):
                dados = self.dados()
                if publico:
                    dados['nome'] = dados.pop('nome_solicitante')
                    dados['cpf_cnpj'] = '12345678901'
                dados.update(data_fim_evento='2026-11-12T19:00', ponto_referencia='Em frente à escola')
                dados['arquivo'] = [(BytesIO(b'%PDF-1.4\nexample'), 'requerimento.pdf'),
                                    (BytesIO(b'%PDF-1.4\nexample'), 'mapa.pdf')]
                resposta = self.client.post('/api/public/solicitacao-evento' if publico else '/api/admin/eventos',
                    data=dados, headers={} if publico else self.headers('supervisor'))
                self.assertEqual(resposta.status_code, 201, resposta.get_json())
                registro = SolicitacaoEvento.query.order_by(SolicitacaoEvento.id.desc()).first()
                self.assertEqual(registro.data_fim_evento, '2026-11-12T19:00')
                self.assertEqual(registro.ponto_referencia, 'Em frente à escola')
                self.assertEqual(registro.anexos_evento[0]['nome_original'], 'mapa.pdf')
                self.assertEqual(registro.caminho_arquivo, '/static/uploads/eventos/primeiro.pdf')

    def test_rejeita_periodo_invertido_e_segundo_documento_invalido(self):
        for publico in (False, True):
            for caso in ('periodo', 'documento', 'quantidade'):
                with self.subTest(publico=publico, caso=caso), patch(
                    'app.routes.public.save_upload' if publico else 'app.routes.admin.save_upload'
                ) as upload:
                    dados = self.dados()
                    if publico:
                        dados['nome'] = dados.pop('nome_solicitante')
                        dados['cpf_cnpj'] = '12345678901'
                    dados['data_fim_evento'] = '2026-11-09T14:30' if caso == 'periodo' else '2026-11-12T19:00'
                    if caso == 'documento':
                        dados['arquivo'] = [dados['arquivo'], (BytesIO(b'invalido'), 'mapa.pdf')]
                    if caso == 'quantidade':
                        dados['arquivo'] = [(BytesIO(b'%PDF-1.4\nexample'), f'{i}.pdf') for i in range(7)]
                    resposta = self.client.post('/api/public/solicitacao-evento' if publico else '/api/admin/eventos',
                        data=dados, headers={} if publico else self.headers('supervisor'))
                    self.assertEqual(resposta.status_code, 400, resposta.get_json())
                    upload.assert_not_called()
        self.assertEqual(Protocolo.query.count(), 0)

    @patch('app.routes.admin.save_upload', side_effect=['/static/uploads/eventos/um.pdf', '/static/uploads/eventos/dois.pdf'])
    def test_edicao_preserva_periodo_e_permite_remover_documento_complementar(self, upload):
        dados = self.dados()
        dados['data_fim_evento'] = '2026-11-12T19:00'
        dados['arquivo'] = [dados['arquivo'], (BytesIO(b'%PDF-1.4\nexample'), 'mapa.pdf')]
        criado = self.client.post('/api/admin/eventos', data=dados, headers=self.headers('administrador'))
        registro = criado.get_json()['registro']
        url = f"/api/admin/registros/eventos/{registro['id']}"
        invalido = self.client.put(url, json={'data_fim_evento': '2026-11-09T10:00'}, headers=self.headers('administrador'))
        self.assertEqual(invalido.status_code, 400)
        removido = self.client.put(url, json={'ponto_referencia': 'Escola', '_remover_anexos': ['documento_evento_0']}, headers=self.headers('administrador'))
        self.assertEqual(removido.status_code, 200, removido.get_json())
        evento = db.session.get(SolicitacaoEvento, registro['id'])
        self.assertEqual(evento.data_fim_evento, '2026-11-12T19:00')
        self.assertEqual(evento.anexos_evento, [])
        self.assertEqual(evento.caminho_arquivo, '/static/uploads/eventos/um.pdf')

    def test_falha_no_segundo_upload_remove_primeiro_e_desfaz_cadastro(self):
        for publico in (False, True):
            modulo = 'app.routes.public' if publico else 'app.routes.admin'
            with self.subTest(publico=publico), patch(f'{modulo}.save_upload', side_effect=['/static/uploads/eventos/um.pdf', RuntimeError('storage unavailable')]), patch(f'{modulo}.delete_upload') as excluir:
                dados = self.dados()
                if publico:
                    dados['nome'] = dados.pop('nome_solicitante')
                    dados['cpf_cnpj'] = '12345678901'
                dados['arquivo'] = [dados['arquivo'], (BytesIO(b'%PDF-1.4\nexample'), 'mapa.pdf')]
                resposta = self.client.post('/api/public/solicitacao-evento' if publico else '/api/admin/eventos', data=dados, headers={} if publico else self.headers('administrador'))
                self.assertEqual(resposta.status_code, 500)
                excluir.assert_called_once_with('/static/uploads/eventos/um.pdf')
                self.assertEqual(Protocolo.query.count(), 0)
                self.assertEqual(SolicitacaoEvento.query.count(), 0)
