from datetime import datetime, timedelta
from flask import Blueprint, request, jsonify, current_app, g
from flask_jwt_extended import (
    create_access_token, create_refresh_token, jwt_required,
    get_jwt_identity, get_jwt
)
import secrets
import structlog
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os

from models import db
from models.usuario import Usuario, Rol, Alumno
from models.token import Token
from utils.validaciones import (
    ValidadorEmail, ValidadorPassword, ValidationError
)


def send_email(to_email, subject, body_html):
    """Send email using SMTP Gmail"""
    try:
        smtp_server = os.getenv('SMTP_SERVER', 'smtp.gmail.com')
        smtp_port = int(os.getenv('SMTP_PORT', 587))
        smtp_user = os.getenv('SMTP_USER', '')
        smtp_password = os.getenv('SMTP_PASSWORD', '')

        if not smtp_user or not smtp_password:
            logger.warning("SMTP credentials not configured")
            return False

        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = smtp_user
        msg['To'] = to_email

        html_part = MIMEText(body_html, 'html')
        msg.attach(html_part)

        with smtplib.SMTP(smtp_server, smtp_port) as server:
            server.starttls()
            server.login(smtp_user, smtp_password)
            server.send_message(msg)

        return True
    except Exception as e:
        logger.error("Error sending email", error=str(e))
        return False

# Create blueprint
auth_bp = Blueprint('auth', __name__)

# Get logger
logger = structlog.get_logger()

@auth_bp.route('/register', methods=['POST', 'OPTIONS'])
def register():
    """User registration endpoint for ElijoHoy"""
    if request.method == 'OPTIONS':
        return '', 200
    data = request.get_json()

    try:
        # Validate input
        email = ValidadorEmail.validar_email(data['email'])
        ValidadorPassword.validar_password(data['password'], data.get('confirm_password'))

        # Check if user exists
        if Usuario.query.filter_by(email=email).first():
            return jsonify({
                'success': False,
                'error': 'EMAIL_ALREADY_EXISTS',
                'message': 'Este email ya está registrado'
            }), 400

        # Create new user
        usuario = Usuario(
            email=email,
            email_verificado=True,
            activo=True
        )
        usuario.set_password(data['password'])
        db.session.add(usuario)
        db.session.flush()  # Get usuario.id before creating alumno

        # Guardar el mismo email y password hash en alumnos
        from argon2 import PasswordHasher
        ph = PasswordHasher()
        alumno = Alumno(
            usuario_id=usuario.id,
            nombre=data['nombre'],
            apellidos=data['apellidos'],
            edad=data['edad'],
            genero=data['genero'],
            email=email,
            ciudad=data.get('ciudad'),
            pais=data.get('pais'),
            institucion_educativa=data.get('institucion_educativa'),
            grado=data.get('grado'),
            seccion=data.get('seccion'),
            turno=data.get('turno')
        )
        db.session.add(alumno)

        db.session.commit()

        # Create tokens - convert user ID to string for JWT subject
        user_id_str = str(usuario.id)
        access_token = create_access_token(identity=user_id_str)
        refresh_token = create_refresh_token(identity=user_id_str)

        # Create session token
        session_token, _ = Token.crear_session_token(
            usuario_id=usuario.id,
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent', '')
        )
        db.session.commit()

        logger.info("Usuario registrado exitosamente",
                   user_id=usuario.id, email=email)

        return jsonify({
            'success': True,
            'message': 'Usuario registrado exitosamente',
            'data': {
                'user': usuario.to_dict(),
                'access_token': access_token,
                'refresh_token': refresh_token
            }
        }), 201

    except ValidationError as e:
        return jsonify({
            'success': False,
            'error': 'VALIDATION_ERROR',
            'message': str(e)
        }), 400
    except Exception as e:
        logger.error("Error en registro", error=str(e))
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': 'INTERNAL_ERROR',
            'message': 'Error interno del servidor'
        }), 500

@auth_bp.route('/login', methods=['POST', 'OPTIONS'])
def login():
    """User login endpoint"""
    if request.method == 'OPTIONS':
        return '', 200
    data = request.get_json()
    
    try:
        email = ValidadorEmail.validar_email(data['email'])
        password = data['password']
        
        # Find user
        usuario = Usuario.query.filter_by(email=email).first()
        
        if not usuario or not usuario.check_password(password):
            if usuario:
                usuario.incrementar_intentos_fallidos()
                db.session.commit()
            
            return jsonify({
                'success': False,
                'error': 'INVALID_CREDENTIALS',
                'message': 'Email o contraseña incorrectos'
            }), 401
        
        # Check if account is locked
        if usuario.esta_bloqueado():
            return jsonify({
                'success': False,
                'error': 'ACCOUNT_LOCKED',
                'message': 'Cuenta temporalmente bloqueada por intentos fallidos'
            }), 423
        
        # Check if account is active
        if not usuario.activo:
            return jsonify({
                'success': False,
                'error': 'ACCOUNT_INACTIVE',
                'message': 'Cuenta desactivada'
            }), 403
        
        # Reset failed attempts and update last login
        usuario.reset_intentos_fallidos()
        db.session.commit()
        
        # Create tokens - convert user ID to string for JWT subject
        user_id_str = str(usuario.id)
        access_token = create_access_token(identity=user_id_str)
        refresh_token = create_refresh_token(identity=user_id_str)

        # Create session token
        session_token, _ = Token.crear_session_token(
            usuario_id=usuario.id,
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent', '')
        )
        db.session.commit()
        
        logger.info("Usuario logueado exitosamente", user_id=usuario.id)
        
        return jsonify({
            'success': True,
            'message': 'Login exitoso',
            'data': {
                'user': usuario.to_dict(),
                'access_token': access_token,
                'refresh_token': refresh_token
            }
        }), 200
        
    except ValidationError as e:
        return jsonify({
            'success': False,
            'error': 'VALIDATION_ERROR',
            'message': str(e)
        }), 400
    except Exception as e:
        logger.error("Error en login", error=str(e))
        return jsonify({
            'success': False,
            'error': 'INTERNAL_ERROR',
            'message': 'Error interno del servidor'
        }), 500

@auth_bp.route('/update-profile', methods=['PUT', 'OPTIONS'])
@jwt_required()
def update_profile():
    """Update student profile"""
    if request.method == 'OPTIONS':
        return '', 200
    user_id_str = get_jwt_identity()
    data = request.get_json()

    try:
        # Convert string user ID back to integer
        user_id = int(user_id_str) if user_id_str else None
        usuario = Usuario.query.get(user_id)
        if not usuario:
            return jsonify({
                'success': False,
                'error': 'USER_NOT_FOUND',
                'message': 'Usuario no encontrado'
            }), 404

        alumno = usuario.alumno
        if not alumno:
            return jsonify({
                'success': False,
                'error': 'ALUMNO_NOT_FOUND',
                'message': 'Perfil de alumno no encontrado'
            }), 404

        if 'nombre' in data:
            alumno.nombre = data['nombre']
        if 'apellidos' in data:
            alumno.apellidos = data['apellidos']
        if 'edad' in data:
            alumno.edad = data['edad']
        if 'genero' in data:
            alumno.genero = data['genero']
        if 'ciudad' in data:
            alumno.ciudad = data['ciudad']
        if 'pais' in data:
            alumno.pais = data['pais']
        if 'institucion_educativa' in data:
            alumno.institucion_educativa = data['institucion_educativa']
        if 'grado' in data:
            alumno.grado = data['grado']
        if 'seccion' in data:
            alumno.seccion = data['seccion']
        if 'turno' in data:
            alumno.turno = data['turno']

        usuario.actualizado_en = datetime.utcnow()
        alumno.actualizado_en = datetime.utcnow()

        db.session.commit()

        logger.info("Perfil actualizado", user_id=user_id)

        return jsonify({
            'success': True,
            'message': 'Perfil actualizado exitosamente',
            'data': {
                'user': usuario.to_dict()
            }
        }), 200

    except Exception as e:
        logger.error("Error actualizando perfil", error=str(e), user_id=user_id)
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': 'INTERNAL_ERROR',
            'message': 'Error interno del servidor'
        }), 500

@auth_bp.route('/me', methods=['GET', 'OPTIONS'])
@jwt_required()
def get_current_user():
    """Get current user information"""
    if request.method == 'OPTIONS':
        return '', 200
    try:
        user_id_str = get_jwt_identity()
        
        if not user_id_str:
            return jsonify({
                'success': False,
                'error': 'INVALID_TOKEN',
                'message': 'Token inválido'
            }), 401
        
        # Convert string user ID back to integer
        try:
            user_id = int(user_id_str)
        except (ValueError, TypeError):
            return jsonify({
                'success': False,
                'error': 'INVALID_TOKEN',
                'message': 'Token inválido'
            }), 401
        
        usuario = Usuario.query.get(user_id)
        if not usuario:
            return jsonify({
                'success': False,
                'error': 'USER_NOT_FOUND',
                'message': 'Usuario no encontrado'
            }), 404
        return jsonify({
            'success': True,
            'data': {
                'user': usuario.to_dict()
            }
        }), 200

    except Exception as e:
        logger.error("Error obteniendo usuario actual", error=str(e))
        return jsonify({
            'success': False,
            'error': 'INTERNAL_ERROR',
            'message': 'Error interno del servidor'
        }), 500

@auth_bp.route('/logout', methods=['POST', 'OPTIONS'])
@jwt_required()
def logout():
    """Logout user"""
    user_id_str = get_jwt_identity()
    jti = get_jwt()['jti']
    
    try:
        # Convert string user ID back to integer
        user_id = int(user_id_str) if user_id_str else None
        # Revoke all user tokens
        Token.revocar_todos_usuario(usuario_id=user_id, tipos=['session', 'refresh'])

        db.session.commit()
        
        logger.info("Usuario deslogueado", user_id=user_id)
        
        return jsonify({
            'success': True,
            'message': 'Logout exitoso'
        }), 200
        
    except Exception as e:
        logger.error("Error en logout", error=str(e), user_id=user_id)
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': 'INTERNAL_ERROR',
            'message': 'Error interno del servidor'
        }), 500

@auth_bp.route('/refresh', methods=['POST', 'OPTIONS'])
@jwt_required(refresh=True)
def refresh_access_token():
    """Issue a new access token using a valid refresh token"""
    if request.method == 'OPTIONS':
        return '', 200
    try:
        user_id_str = get_jwt_identity()
        new_access = create_access_token(identity=user_id_str)
        # Convert string user ID back to integer for database query
        user_id = int(user_id_str) if user_id_str else None
        usuario = Usuario.query.get(user_id) if user_id else None
        return jsonify({
            'success': True,
            'message': 'Token refreshed',
            'data': {
                'access_token': new_access,
                'user': usuario.to_dict() if usuario else None
            }
        }), 200
    except Exception as e:
        logger.error("Error refreshing token", error=str(e))
        return jsonify({
            'success': False,
            'error': 'INTERNAL_ERROR',
            'message': 'Error interno del servidor'
        }), 500

@auth_bp.route('/recover-password', methods=['POST', 'OPTIONS'])
def recover_password():
    """Initiate password recovery"""
    if request.method == 'OPTIONS':
        return '', 200
    data = request.get_json()

    try:
        email = ValidadorEmail.validar_email(data['email'])

        # Find user (always return success for security)
        usuario = Usuario.query.filter_by(email=email).first()

        if usuario and usuario.activo:
            # Create password reset token
            reset_token, token = Token.crear_password_reset_token(
                usuario_id=usuario.id,
                ip_address=request.remote_addr,
                duracion_horas=1
            )
            db.session.commit()

            # Send email with reset link
            frontend_url = os.getenv('FRONTEND_URL', 'http://localhost:9000')
            reset_link = f"{frontend_url}/auth/restablecer-password/{token}"

            email_body = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <style>
                    body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                    .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                    .header {{ background: #4F46E5; color: white; padding: 20px; text-align: center; border-radius: 5px 5px 0 0; }}
                    .content {{ background: #f9f9f9; padding: 30px; border-radius: 0 0 5px 5px; }}
                    .button {{ display: inline-block; padding: 12px 24px; background: #4F46E5; color: white; text-decoration: none; border-radius: 5px; margin: 20px 0; }}
                    .footer {{ text-align: center; margin-top: 20px; font-size: 12px; color: #666; }}
                </style>
            </head>
            <body>
                <div class="container">
                    <div class="header">
                        <h1>Recuperación de Contraseña</h1>
                    </div>
                    <div class="content">
                        <p>Hola,</p>
                        <p>Recibimos una solicitud para restablecer tu contraseña en ElijHoy.</p>
                        <p>Haz clic en el siguiente enlace para crear una nueva contraseña:</p>
                        <p style="text-align: center;">
                            <a href="{reset_link}" class="button">Restablecer Contraseña</a>
                        </p>
                        <p>O copia y pega este enlace en tu navegador:</p>
                        <p style="word-break: break-all; color: #666;">{reset_link}</p>
                        <p><strong>Este enlace expirará en 1 hora.</strong></p>
                        <p>Si no solicitaste restablecer tu contraseña, puedes ignorar este correo.</p>
                    </div>
                    <div class="footer">
                        <p>&copy; 2024 ElijHoy. Todos los derechos reservados.</p>
                    </div>
                </div>
            </body>
            </html>
            """

            send_email(
                to_email=email,
                subject="Recuperación de Contraseña - ElijHoy",
                body_html=email_body
            )

            logger.info("Token de recuperación creado y email enviado", user_id=usuario.id)

        return jsonify({
            'success': True,
            'message': 'Si el email existe, recibirás instrucciones para recuperar tu contraseña'
        }), 200

    except ValidationError as e:
        return jsonify({
            'success': False,
            'error': 'VALIDATION_ERROR',
            'message': str(e)
        }), 400
    except Exception as e:
        logger.error("Error en recuperación de contraseña", error=str(e))
        return jsonify({
            'success': False,
            'error': 'INTERNAL_ERROR',
            'message': 'Error interno del servidor'
        }), 500

@auth_bp.route('/reset-password', methods=['POST', 'OPTIONS'])
def reset_password():
    """Reset password with token"""
    if request.method == 'OPTIONS':
        return '', 200
    data = request.get_json()
    
    try:
        token = data['token']
        new_password = data['new_password']
        
        # Validate new password
        ValidadorPassword.validar_password(new_password)

        # Find valid reset token
        reset_token = Token.verificar_por_hash(token, tipo='password_reset')

        if not reset_token or reset_token.usado_en:
            return jsonify({
                'success': False,
                'error': 'INVALID_TOKEN',
                'message': 'Token inválido o expirado'
            }), 400
        
        # Update password
        usuario = Usuario.query.get(reset_token.usuario_id)
        if not usuario:
            return jsonify({
                'success': False,
                'error': 'USER_NOT_FOUND',
                'message': 'Usuario no encontrado'
            }), 404
        
        usuario.set_password(new_password)
        usuario.reset_intentos_fallidos()

        # Mark token as used
        reset_token.marcar_usado()

        db.session.commit()
        
        logger.info("Contraseña restablecida", user_id=usuario.id)
        
        return jsonify({
            'success': True,
            'message': 'Contraseña restablecida exitosamente'
        }), 200
        
    except ValidationError as e:
        return jsonify({
            'success': False,
            'error': 'VALIDATION_ERROR',
            'message': str(e)
        }), 400
    except Exception as e:
        logger.error("Error restableciendo contraseña", error=str(e))
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': 'INTERNAL_ERROR',
            'message': 'Error interno del servidor'
        }), 500