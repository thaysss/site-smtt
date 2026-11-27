import io
import unittest
from unittest.mock import patch
from flask_jwt_extended import create_access_token
from app import create_app
from app.extensions import db
from app.models.portal import PopupInicio


class TestPopupInicio(unittest.TestCase):
    def setUp(self):
        self.app = create_app({'TESTING': True, 'SQLALCHEMY_DATABASE_URI': 'sqlite:///:memory:'})
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        self.client = self.app.test_client()
        token = create_access_token(identity='admin-123', additional_claims={'role': 'admin'})
        self.headers = {'Authorization': f'Bearer {token}'}

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def dados(self, **kwargs):
        return {'titulo': 'Inscrições abertas', 'link_url': 'https://example.org/edital',
                'ativo': 'true', **kwargs}

    def foto(self):
        return io.BytesIO(b'\xff\xd8\xffimagem'), 'banner.jpg'

    @patch('app.routes.admin.delete_upload')
    @patch('app.routes.admin.save_upload', side_effect=['/static/uploads/popup/1.jpg', '/static/uploads/popup/2.jpg'])
    def test_publicacao_troca_e_desativacao(self, salvar, remover):
        self.assertIsNone(self.client.get('/api/public/popup-inicio').json)
        response = self.client.put('/api/admin/popup-inicio', headers=self.headers,
                                   data=self.dados(imagem=self.foto()))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(self.client.get('/api/public/popup-inicio').json['ativo'])
        response = self.client.put('/api/admin/popup-inicio', headers=self.headers,
                                   data=self.dados(imagem=self.foto()))
        self.assertEqual(response.status_code, 200)
        remover.assert_called_once_with('/static/uploads/popup/1.jpg')
        response = self.client.put('/api/admin/popup-inicio', headers=self.headers,
                                   data=self.dados(ativo='false'))
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(self.client.get('/api/public/popup-inicio').json)
        self.assertEqual(PopupInicio.query.count(), 1)
        self.assertEqual(db.session.get(PopupInicio, 1).imagem_url, '/static/uploads/popup/2.jpg')

    @patch('app.routes.admin.save_upload')
    def test_validacao_nao_salva_arquivo(self, salvar):
        casos = [self.dados(), self.dados(titulo=''), self.dados(titulo='a' * 256),
                 self.dados(ativo='sim'), self.dados(link_url='javascript:alert(1)'),
                 self.dados(link_url='//example.org'), self.dados(link_url='https://[invalido'),
                 self.dados(imagem=(io.BytesIO(b'invalido'), 'banner.jpg'))]
        for dados in casos:
            with self.subTest(dados=dados):
                response = self.client.put('/api/admin/popup-inicio', headers=self.headers, data=dados)
                self.assertEqual(response.status_code, 400)
        salvar.assert_not_called()
        self.assertEqual(PopupInicio.query.count(), 0)

    def test_permissoes(self):
        self.assertEqual(self.client.get('/api/admin/popup-inicio').status_code, 401)
        for cargo, esperado in [('supervisor', 200), ('analista', 200), ('agente_transito', 403)]:
            token = create_access_token(identity='123', additional_claims={'cargo': cargo})
            headers = {'Authorization': f'Bearer {token}'}
            self.assertEqual(self.client.get('/api/admin/popup-inicio', headers=headers).status_code, esperado)
            self.assertEqual(self.client.put('/api/admin/popup-inicio', headers=headers,
                                            data=self.dados(ativo='false')).status_code, esperado)

    @patch('app.routes.admin.save_upload', side_effect=RuntimeError('Falha de armazenamento'))
    def test_falha_preserva_configuracao(self, salvar):
        db.session.add(PopupInicio(id=1, titulo='Anterior', imagem_url='/antiga.jpg', ativo=True))
        db.session.commit()
        response = self.client.put('/api/admin/popup-inicio', headers=self.headers,
                                   data=self.dados(imagem=self.foto()))
        self.assertEqual(response.status_code, 500)
        popup = db.session.get(PopupInicio, 1)
        self.assertEqual(popup.titulo, 'Anterior')
        self.assertEqual(popup.imagem_url, '/antiga.jpg')

    @patch('app.routes.admin.delete_upload')
    @patch('app.routes.admin.save_upload', return_value='/nova.jpg')
    def test_falha_no_banco_remove_apenas_novo_upload(self, salvar, remover):
        db.session.add(PopupInicio(id=1, titulo='Anterior', imagem_url='/antiga.jpg', ativo=True))
        db.session.commit()
        with patch.object(db.session, 'commit', side_effect=RuntimeError('Falha no banco')):
            response = self.client.put('/api/admin/popup-inicio', headers=self.headers,
                                       data=self.dados(imagem=self.foto()))
        self.assertEqual(response.status_code, 500)
        remover.assert_called_once_with('/nova.jpg')
        self.assertEqual(db.session.get(PopupInicio, 1).imagem_url, '/antiga.jpg')
