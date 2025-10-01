from datetime import datetime, timedelta
from sqlalchemy import Column, Integer, String, DateTime, Boolean, ForeignKey, Text
from sqlalchemy.orm import relationship
import secrets
import hashlib
from . import db

class Token(db.Model):
    """Unified token model for all token types"""
    __tablename__ = 'tokens'

    id = Column(Integer, primary_key=True)
    usuario_id = Column(Integer, ForeignKey('usuarios.id', ondelete='CASCADE'), nullable=False)

    # Token data
    token_hash = Column(String(64), nullable=False, index=True, unique=True)  # SHA-256 hash
    tipo = Column(String(20), nullable=False, index=True)  # 'session', 'refresh', 'password_reset', 'email_verify'

    # Session metadata (only for session tokens)
    dispositivo = Column(String(100), nullable=True)
    navegador = Column(String(100), nullable=True)
    sistema_operativo = Column(String(50), nullable=True)
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(Text, nullable=True)

    # Timestamps
    creado_en = Column(DateTime, default=datetime.utcnow, nullable=False)
    expira_en = Column(DateTime, nullable=False)
    usado_en = Column(DateTime, nullable=True)
    ultimo_acceso = Column(DateTime, nullable=True)

    # Estado
    activo = Column(Boolean, default=True, nullable=False)
    revocado_en = Column(DateTime, nullable=True)
    revocado_por = Column(String(50), nullable=True)  # 'user', 'admin', 'system'

    # Relaciones
    usuario = relationship('Usuario', back_populates='tokens')

    def __init__(self, usuario_id, tipo, duracion_horas=24, ip_address=None, user_agent=None, **kwargs):
        super(Token, self).__init__(**kwargs)
        self.usuario_id = usuario_id
        self.tipo = tipo
        self.ip_address = ip_address
        self.user_agent = user_agent
        self.expira_en = datetime.utcnow() + timedelta(hours=duracion_horas)

        # Parse user agent for session tokens
        if user_agent and tipo in ['session', 'refresh']:
            self._parse_user_agent(user_agent)

    def _parse_user_agent(self, user_agent):
        """Parse user agent string for metadata"""
        ua_lower = user_agent.lower()

        # Detect browser
        if 'chrome' in ua_lower:
            self.navegador = 'Chrome'
        elif 'firefox' in ua_lower:
            self.navegador = 'Firefox'
        elif 'safari' in ua_lower:
            self.navegador = 'Safari'
        elif 'edge' in ua_lower:
            self.navegador = 'Edge'
        else:
            self.navegador = 'Unknown'

        # Detect OS
        if 'windows' in ua_lower:
            self.sistema_operativo = 'Windows'
        elif 'mac' in ua_lower:
            self.sistema_operativo = 'macOS'
        elif 'linux' in ua_lower:
            self.sistema_operativo = 'Linux'
        elif 'android' in ua_lower:
            self.sistema_operativo = 'Android'
        elif 'ios' in ua_lower:
            self.sistema_operativo = 'iOS'
        else:
            self.sistema_operativo = 'Unknown'

        # Detect device type
        if 'mobile' in ua_lower or 'android' in ua_lower or 'ios' in ua_lower:
            self.dispositivo = 'Mobile'
        elif 'tablet' in ua_lower or 'ipad' in ua_lower:
            self.dispositivo = 'Tablet'
        else:
            self.dispositivo = 'Desktop'

    def generar_token(self):
        """Generate and hash token"""
        # Generate raw token
        raw_token = secrets.token_urlsafe(32)

        # Store hash
        self.token_hash = hashlib.sha256(raw_token.encode()).hexdigest()

        return raw_token

    def verificar_token(self, token):
        """Verify token"""
        if not self.es_valido():
            return False

        token_hash = hashlib.sha256(token.encode()).hexdigest()
        is_valid = self.token_hash == token_hash

        # Update last access for session tokens
        if is_valid and self.tipo == 'session':
            self.ultimo_acceso = datetime.utcnow()

        return is_valid

    def es_valido(self):
        """Check if token is valid"""
        return (
            self.activo and
            datetime.utcnow() <= self.expira_en and
            not self.revocado_en
        )

    def marcar_usado(self):
        """Mark token as used (for one-time tokens)"""
        self.usado_en = datetime.utcnow()
        if self.tipo in ['password_reset', 'email_verify']:
            self.activo = False

    def revocar(self, motivo='user'):
        """Revoke token"""
        self.activo = False
        self.revocado_en = datetime.utcnow()
        self.revocado_por = motivo

    def extender_expiracion(self, horas=24):
        """Extend token expiration"""
        self.expira_en = datetime.utcnow() + timedelta(hours=horas)

    @staticmethod
    def crear_session_token(usuario_id, ip_address, user_agent=None, duracion_dias=30):
        """Create session token"""
        token = Token(
            usuario_id=usuario_id,
            tipo='session',
            duracion_horas=duracion_dias * 24,
            ip_address=ip_address,
            user_agent=user_agent
        )
        raw_token = token.generar_token()
        db.session.add(token)
        return token, raw_token

    @staticmethod
    def crear_refresh_token(usuario_id, ip_address, duracion_dias=60):
        """Create refresh token"""
        token = Token(
            usuario_id=usuario_id,
            tipo='refresh',
            duracion_horas=duracion_dias * 24,
            ip_address=ip_address
        )
        raw_token = token.generar_token()
        db.session.add(token)
        return token, raw_token

    @staticmethod
    def crear_password_reset_token(usuario_id, ip_address=None, duracion_horas=1):
        """Create password reset token"""
        token = Token(
            usuario_id=usuario_id,
            tipo='password_reset',
            duracion_horas=duracion_horas,
            ip_address=ip_address
        )
        raw_token = token.generar_token()
        db.session.add(token)
        return token, raw_token

    @staticmethod
    def crear_email_verify_token(usuario_id, duracion_horas=24):
        """Create email verification token"""
        token = Token(
            usuario_id=usuario_id,
            tipo='email_verify',
            duracion_horas=duracion_horas
        )
        raw_token = token.generar_token()
        db.session.add(token)
        return token, raw_token

    @staticmethod
    def verificar_por_hash(token_raw, tipo=None):
        """Verify token by raw token string"""
        token_hash = hashlib.sha256(token_raw.encode()).hexdigest()
        query = Token.query.filter_by(token_hash=token_hash)

        if tipo:
            query = query.filter_by(tipo=tipo)

        token = query.first()

        if token and token.es_valido():
            if token.tipo == 'session':
                token.ultimo_acceso = datetime.utcnow()
            return token

        return None

    @staticmethod
    def limpiar_tokens_expirados():
        """Clean up expired tokens"""
        tokens_expirados = Token.query.filter(
            Token.expira_en < datetime.utcnow()
        ).all()

        for token in tokens_expirados:
            db.session.delete(token)

        return len(tokens_expirados)

    @staticmethod
    def revocar_todos_usuario(usuario_id, tipos=None, excepto_token_id=None):
        """Revoke all tokens for a user"""
        query = Token.query.filter_by(usuario_id=usuario_id, activo=True)

        if tipos:
            query = query.filter(Token.tipo.in_(tipos))

        if excepto_token_id:
            query = query.filter(Token.id != excepto_token_id)

        tokens = query.all()
        for token in tokens:
            token.revocar('user_logout_all')

        return len(tokens)

    def to_dict(self, include_sensitive=False):
        """Convert to dictionary"""
        data = {
            'id': self.id,
            'tipo': self.tipo,
            'creado_en': self.creado_en.isoformat() if self.creado_en else None,
            'expira_en': self.expira_en.isoformat() if self.expira_en else None,
            'activo': self.activo
        }

        # Add session-specific data
        if self.tipo in ['session', 'refresh']:
            data.update({
                'dispositivo': self.dispositivo,
                'navegador': self.navegador,
                'sistema_operativo': self.sistema_operativo,
                'ip_address': self.ip_address,
                'ultimo_acceso': self.ultimo_acceso.isoformat() if self.ultimo_acceso else None
            })

        # Add one-time token data
        if self.tipo in ['password_reset', 'email_verify']:
            data['usado_en'] = self.usado_en.isoformat() if self.usado_en else None

        if include_sensitive:
            data.update({
                'token_hash': self.token_hash[:8] + '...',
                'revocado_en': self.revocado_en.isoformat() if self.revocado_en else None,
                'revocado_por': self.revocado_por
            })

        return data

    def __repr__(self):
        return f'<Token {self.tipo} - Usuario {self.usuario_id}>'