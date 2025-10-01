from datetime import datetime, timedelta
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from sqlalchemy import Column, Integer, String, DateTime, Boolean, Text, ForeignKey, Table, Date
from sqlalchemy.orm import relationship
from . import db

# Tabla de asociación para many-to-many entre Usuario y Rol
usuario_rol = Table('usuario_rol', db.metadata,
    Column('usuario_id', Integer, ForeignKey('usuarios.id', ondelete='CASCADE'), primary_key=True),
    Column('rol_id', Integer, ForeignKey('roles.id', ondelete='CASCADE'), primary_key=True),
    Column('asignado_en', DateTime, default=datetime.utcnow)
)

class Usuario(db.Model):
    __tablename__ = 'usuarios'

    id = Column(Integer, primary_key=True)
    email = Column(String(120), unique=True, nullable=False, index=True)
    # nombre_completo eliminado, los datos personales estarán en la tabla alumnos

    # Password con Argon2
    password_hash = Column(String(255), nullable=False)

    # Estado de la cuenta
    activo = Column(Boolean, default=True, nullable=False)
    email_verificado = Column(Boolean, default=True, nullable=False)  # Simplified - auto verified

    # Timestamps
    creado_en = Column(DateTime, default=datetime.utcnow, nullable=False)
    actualizado_en = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    ultimo_login = Column(DateTime, nullable=True)

    # Seguridad
    intentos_login_fallidos = Column(Integer, default=0)
    bloqueado_hasta = Column(DateTime, nullable=True)

    # Relaciones
    roles = relationship('Rol',
                        secondary=usuario_rol,
                        back_populates='usuarios')
    # estudiante eliminado, solo se usa alumno
    tokens = relationship('Token', back_populates='usuario', cascade='all, delete-orphan')

    def __init__(self, **kwargs):
        super(Usuario, self).__init__(**kwargs)
        if not self.roles:
            # Asignar rol de estudiante por defecto
            rol_estudiante = Rol.query.filter_by(nombre='estudiante').first()
            if rol_estudiante:
                self.roles.append(rol_estudiante)

    def set_password(self, password):
        """Hash password using Argon2"""
        ph = PasswordHasher()
        self.password_hash = ph.hash(password)

    def check_password(self, password):
        """Verify password using Argon2"""
        if not self.password_hash:
            return False

        ph = PasswordHasher()
        try:
            ph.verify(self.password_hash, password)
            return True
        except VerifyMismatchError:
            return False

    def tiene_rol(self, nombre_rol):
        """Check if user has specific role"""
        return any(rol.nombre == nombre_rol for rol in self.roles)

    def es_admin(self):
        """Check if user is admin"""
        return self.tiene_rol('admin')

    def esta_bloqueado(self):
        """Check if user account is locked"""
        if self.bloqueado_hasta:
            return datetime.utcnow() < self.bloqueado_hasta
        return False

    def incrementar_intentos_fallidos(self):
        """Increment failed login attempts"""
        self.intentos_login_fallidos += 1

        if self.intentos_login_fallidos >= 5:
            # Block for 30 minutes after 5 failed attempts
            self.bloqueado_hasta = datetime.utcnow() + timedelta(minutes=30)
        elif self.intentos_login_fallidos >= 3:
            # Block for 5 minutes after 3 failed attempts
            self.bloqueado_hasta = datetime.utcnow() + timedelta(minutes=5)

    def reset_intentos_fallidos(self):
        """Reset failed login attempts"""
        self.intentos_login_fallidos = 0
        self.bloqueado_hasta = None
        self.ultimo_login = datetime.utcnow()

    def to_dict(self, include_sensitive=False):
        """Convert to dictionary"""
        # Always ensure self.roles is a list of Rol objects
        roles_list = []
        try:
            roles_list = [rol.nombre for rol in self.roles]
        except Exception:
            # fallback: try to convert to list and iterate
            roles_list = [rol.nombre for rol in list(self.roles)]

        data = {
            'id': self.id,
            'email': self.email,
            'activo': self.activo,
            'email_verificado': self.email_verificado,
            'creado_en': self.creado_en.isoformat() if self.creado_en else None,
            'ultimo_login': self.ultimo_login.isoformat() if self.ultimo_login else None,
            'roles': roles_list,
            'es_admin': self.es_admin()
        }

        # Include alumno data if exists and is not a list
        alumno_obj = getattr(self, 'alumno', None)
        if alumno_obj and not isinstance(alumno_obj, list):
            data['alumno'] = {
                'nombre': alumno_obj.nombre,
                'apellidos': alumno_obj.apellidos,
                'edad': alumno_obj.edad,
                'genero': alumno_obj.genero,
                'ciudad': alumno_obj.ciudad,
                'pais': alumno_obj.pais,
                'institucion_educativa': alumno_obj.institucion_educativa,
                'grado': alumno_obj.grado,
                'seccion': alumno_obj.seccion,
                'turno': alumno_obj.turno
            }

        if include_sensitive:
            data.update({
                'intentos_login_fallidos': self.intentos_login_fallidos,
                'bloqueado_hasta': self.bloqueado_hasta.isoformat() if self.bloqueado_hasta else None
            })

        return data

    def __repr__(self):
        return f'<Usuario {self.email}>'

class Rol(db.Model):
    __tablename__ = 'roles'

    id = Column(Integer, primary_key=True)
    nombre = Column(String(50), unique=True, nullable=False)
    descripcion = Column(Text, nullable=True)

    creado_en = Column(DateTime, default=datetime.utcnow)

    # Relaciones
    usuarios = relationship('Usuario',
                           secondary=usuario_rol,
                           back_populates='roles')

    def to_dict(self):
        """Convert to dictionary"""
        return {
            'id': self.id,
            'nombre': self.nombre,
            'descripcion': self.descripcion,
            'creado_en': self.creado_en.isoformat() if self.creado_en else None
        }

    def __repr__(self):
        return f'<Rol {self.nombre}>'

class Alumno(db.Model):
    __tablename__ = 'alumnos'
    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuarios.id', ondelete='CASCADE'), unique=True, nullable=False)
    nombre = db.Column(db.String(100), nullable=False)
    apellidos = db.Column(db.String(100), nullable=False)
    edad = db.Column(db.Integer, nullable=False)
    genero = db.Column(db.String(20))
    email = db.Column(db.String(120), unique=True, nullable=False)
    # direccion eliminado
    ciudad = db.Column(db.String(100))
    pais = db.Column(db.String(100))
    institucion_educativa = db.Column(db.String(200))
    grado = db.Column(db.String(50))
    seccion = db.Column(db.String(50))
    turno = db.Column(db.String(50))
    creado_en = db.Column(db.DateTime, default=datetime.utcnow)
    actualizado_en = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    usuario = relationship('Usuario', backref='alumno', uselist=False)