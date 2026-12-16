# app/config.py
import os
import secrets
from datetime import timedelta
from dotenv import load_dotenv

# Carrega as variáveis do arquivo .env
load_dotenv()

class Config:
    """Configurações base comuns a todos os ambientes."""
    SECRET_KEY = os.getenv('SECRET_KEY') or secrets.token_hex(32)
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY') or SECRET_KEY
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        hours=int(os.getenv('JWT_ACCESS_TOKEN_EXPIRES_HOURS', '8'))
    )
    CORS_ALLOWED_ORIGINS = os.getenv('CORS_ALLOWED_ORIGINS', '*')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    MAX_CONTENT_LENGTH = int(os.getenv('MAX_CONTENT_LENGTH', 70 * 1024 * 1024))
    MAX_FORM_MEMORY_SIZE = int(os.getenv('MAX_FORM_MEMORY_SIZE', 2 * 1024 * 1024))
    MAX_FORM_PARTS = int(os.getenv('MAX_FORM_PARTS', 100))
    UPLOAD_MAX_FILE_SIZE = int(os.getenv('UPLOAD_MAX_FILE_SIZE', 10 * 1024 * 1024))
    STORAGE_BACKEND = os.getenv('STORAGE_BACKEND', 'local').lower()
    S3_BUCKET = os.getenv('S3_BUCKET')
    S3_REGION = os.getenv('S3_REGION') or os.getenv('AWS_REGION', 'us-east-1')
    S3_PREFIX = os.getenv('S3_PREFIX', 'uploads').strip('/')
    S3_ENDPOINT_URL = os.getenv('S3_ENDPOINT_URL') or None
    S3_PRESIGNED_URL_EXPIRES = int(os.getenv('S3_PRESIGNED_URL_EXPIRES', 900))
    MAIL_SERVER = os.getenv('MAIL_SERVER')
    MAIL_PORT = int(os.getenv('MAIL_PORT', 587))
    MAIL_USERNAME = os.getenv('MAIL_USERNAME')
    MAIL_PASSWORD = os.getenv('MAIL_PASSWORD')
    MAIL_DEFAULT_SENDER = os.getenv('MAIL_DEFAULT_SENDER')
    MAIL_USE_TLS = os.getenv('MAIL_USE_TLS', 'true').lower() == 'true'
    MAIL_USE_SSL = os.getenv('MAIL_USE_SSL', 'false').lower() == 'true'
    MAIL_TIMEOUT = int(os.getenv('MAIL_TIMEOUT', 10))
    MAIL_SUPPRESS_SEND = os.getenv('MAIL_SUPPRESS_SEND', 'true').lower() == 'true'
    # "database": contadores compartilhados no PostgreSQL (tabela limites_requisicoes).
    # "memory": contadores por processo, apenas para desenvolvimento e testes.
    RATE_LIMIT_STORAGE = os.getenv('RATE_LIMIT_STORAGE', 'memory').lower()
    # Quantos proxies confiáveis ficam na frente do Gunicorn (Caddy = 1).
    TRUSTED_PROXY_HOPS = int(os.getenv('TRUSTED_PROXY_HOPS', '0'))
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 300,
        "pool_size": int(os.getenv("DB_POOL_SIZE", 5)),
        "max_overflow": int(os.getenv("DB_MAX_OVERFLOW", 0)),
        "pool_timeout": int(os.getenv("DB_POOL_TIMEOUT", 30)),
    }

class DevelopmentConfig(Config):
    """Configurações específicas para o ambiente de desenvolvimento local."""
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL_LOCAL', 'sqlite:///smtt_local.db')

class ProductionConfig(Config):
    """Configurações específicas para o ambiente de produção."""
    DEBUG = False
    SECRET_KEY = os.getenv('SECRET_KEY')
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY') or SECRET_KEY
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL')
    RATE_LIMIT_STORAGE = os.getenv('RATE_LIMIT_STORAGE', 'database').lower()

    @classmethod
    def validate(cls):
        """Fail fast before accepting traffic with unsafe production settings."""
        invalid = []
        if not cls.SECRET_KEY or len(cls.SECRET_KEY) < 32 or cls.SECRET_KEY in {'chave-padrao-de-seguranca', 'gere-uma-chave-aleatoria-forte-aqui'}:
            invalid.append('SECRET_KEY')
        if not cls.JWT_SECRET_KEY or len(cls.JWT_SECRET_KEY) < 32 or cls.JWT_SECRET_KEY in {'chave-padrao-de-seguranca', 'gere-uma-chave-aleatoria-forte-aqui'}:
            invalid.append('JWT_SECRET_KEY')
        if not cls.SQLALCHEMY_DATABASE_URI:
            invalid.append('DATABASE_URL')
        if not cls.CORS_ALLOWED_ORIGINS or cls.CORS_ALLOWED_ORIGINS == '*':
            invalid.append('CORS_ALLOWED_ORIGINS')
        if cls.STORAGE_BACKEND == 's3' and not cls.S3_BUCKET:
            invalid.append('S3_BUCKET')
        if cls.MAIL_SUPPRESS_SEND:
            invalid.append('MAIL_SUPPRESS_SEND')
        if not cls.MAIL_SERVER:
            invalid.append('MAIL_SERVER')
        if not cls.MAIL_DEFAULT_SENDER and not cls.MAIL_USERNAME:
            invalid.append('MAIL_DEFAULT_SENDER')
        if invalid:
            raise RuntimeError('Configuração de produção inválida: ' + ', '.join(invalid))
class TestingConfig(Config):
    """Configurações específicas para execução de testes unitários."""
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    MAIL_SUPPRESS_SEND = True
