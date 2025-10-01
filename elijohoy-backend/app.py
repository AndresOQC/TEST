import os
import logging
from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_caching import Cache
import structlog
import redis
from datetime import datetime

# Local imports
from config import config_by_name
from models import db
from models.token import Token
from utils.validaciones import ValidationError

# Import routes
from routes.auth_elijohoy import auth_bp

def create_app(config_name=None):
    """Application factory pattern"""
    
    # Initialize Flask app
    app = Flask(__name__)
    
    # Load configuration
    config_name = config_name or os.getenv('FLASK_ENV', 'development')
    app.config.from_object(config_by_name[config_name])
    
    # Initialize SQLAlchemy
    db.init_app(app)
    
    # Setup logging
    setup_logging(app)
    
    # Initialize extensions
    init_extensions(app)
    
    # Register blueprints
    register_blueprints(app)
    
    # Setup error handlers
    setup_error_handlers(app)
    
    # Setup hooks
    setup_hooks(app)
    
    return app

def setup_logging(app):
    """Configure structured logging"""
    
    # Configure structlog
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer()
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    
    # Setup Flask logging
    if not app.debug and not app.testing:
        if not os.path.exists('logs'):
            os.mkdir('logs')
        
        file_handler = logging.FileHandler('logs/elijohoy.log')
        file_handler.setFormatter(logging.Formatter(
            '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
        ))
        file_handler.setLevel(logging.INFO)
        app.logger.addHandler(file_handler)
        
        app.logger.setLevel(logging.INFO)
        app.logger.info('ElijHoy Backend startup')

def init_extensions(app):
    """Initialize Flask extensions"""
    # CORS
    CORS(app,
        origins=app.config['CORS_ORIGINS'],
        supports_credentials=True,
        methods=['GET', 'POST', 'PUT', 'DELETE', 'PATCH', 'OPTIONS'],
        allow_headers=['Content-Type', 'Authorization'],
        expose_headers=['Content-Type', 'Authorization'])
    # JWT Manager
    jwt = JWTManager(app)
    setup_jwt_callbacks(jwt)
    # Rate Limiting
    limiter = Limiter(
        key_func=get_remote_address,
        app=app,
        default_limits=[app.config['RATELIMIT_DEFAULT']],
        storage_uri=app.config['RATELIMIT_STORAGE_URL']
    )
    # Cache
    cache = Cache(app)
    # Store extensions in app for access
    app.limiter = limiter
    app.cache = cache

def setup_jwt_callbacks(jwt):
    """Setup JWT callbacks"""
    
    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(jwt_header, jwt_payload):
        """Check if JWT token is blacklisted"""
        # For now, tokens are managed through the Token model
        # You can implement blacklist check here if needed
        return False
    
    @jwt.expired_token_loader
    def expired_token_callback(jwt_header, jwt_payload):
        """Handle expired token"""
        return jsonify({
            'error': 'token_expired',
            'message': 'Token has expired'
        }), 401
    
    @jwt.invalid_token_loader
    def invalid_token_callback(error):
        """Handle invalid token"""
        logger = structlog.get_logger()
        logger.error("Invalid token received", error=str(error))
        return jsonify({
            'error': 'invalid_token',
            'message': 'Invalid token',
            'details': str(error)
        }), 401
    
    @jwt.unauthorized_loader
    def missing_token_callback(error):
        """Handle missing token"""
        logger = structlog.get_logger()
        logger.error("Missing token", error=str(error))
        return jsonify({
            'error': 'missing_token',
            'message': 'Authorization token is required',
            'details': str(error)
        }), 401
    
    @jwt.revoked_token_loader
    def revoked_token_callback(jwt_header, jwt_payload):
        """Handle revoked token"""
        return jsonify({
            'error': 'token_revoked',
            'message': 'Token has been revoked'
        }), 401

def register_blueprints(app):
    """Register application blueprints"""

    # API routes only
    app.register_blueprint(auth_bp, url_prefix='/api/auth')

    # Root API info endpoint
    @app.route('/')
    def api_info():
        return jsonify({
            'name': 'ElijHoy Backend API',
            'version': '1.0.0',
            'description': 'Sistema de orientación vocacional para estudiantes',
            'endpoints': {
                'auth': '/api/auth',
                'health': '/health'
            }
        }), 200

    # Health check endpoint
    @app.route('/health')
    def health_check():
        return jsonify({
            'status': 'healthy',
            'service': 'elijohoy-backend'
        }), 200

def setup_error_handlers(app):
    """Setup global error handlers"""
    
    @app.errorhandler(ValidationError)
    def handle_validation_error(error):
        """Handle validation errors"""
        return jsonify({
            'error': 'validation_error',
            'message': str(error),
            'details': error.details if hasattr(error, 'details') else None
        }), 400
    
    @app.errorhandler(404)
    def not_found(error):
        """Handle 404 errors"""
        return jsonify({
            'error': 'not_found',
            'message': 'API endpoint not found',
            'available_endpoints': {
                'auth': '/api/auth',
                'health': '/health'
            }
        }), 404
    
    @app.errorhandler(405)
    def method_not_allowed(error):
        """Handle 405 errors"""
        return jsonify({
            'error': 'method_not_allowed',
            'message': 'Method not allowed'
        }), 405
    
    @app.errorhandler(429)
    def ratelimit_handler(error):
        """Handle rate limit errors"""
        return jsonify({
            'error': 'rate_limit_exceeded',
            'message': 'Rate limit exceeded',
            'retry_after': error.retry_after
        }), 429
    
    @app.errorhandler(500)
    def internal_error(error):
        """Handle internal server errors"""
        db.session.rollback()
        
        app.logger.error(f'Server Error: {error}', exc_info=True)
        
        return jsonify({
            'error': 'internal_server_error',
            'message': 'An internal server error occurred'
        }), 500

def setup_hooks(app):
    """Setup application hooks"""
    
    @app.before_request
    def before_request():
        """Before request hook"""
        # Log request
        if not request.path.startswith('/static/'):
            app.logger.info(f'{request.method} {request.path} - {request.remote_addr}')
    
    @app.after_request
    def after_request(response):
        """After request hook"""
        # Add security headers
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['X-XSS-Protection'] = '1; mode=block'
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        
        if app.config.get('FLASK_ENV') == 'production':
            response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
        
        return response
    
    @app.teardown_appcontext
    def close_db(error):
        """Close database connection"""
        if error:
            db.session.rollback()
        db.session.remove()

def init_database(app):
    """Initialize database with default data"""
    with app.app_context():
        # Create tables
        db.create_all()

        # Create default roles
        from models.usuario import Rol

        roles_default = [
            {
                'nombre': 'admin',
                'descripcion': 'Administrador del sistema'
            },
            {
                'nombre': 'estudiante',
                'descripcion': 'Estudiante del sistema'
            }
        ]

        for rol_data in roles_default:
            rol = Rol.query.filter_by(nombre=rol_data['nombre']).first()
            if not rol:
                rol = Rol(
                    nombre=rol_data['nombre'],
                    descripcion=rol_data['descripcion']
                )
                db.session.add(rol)

        db.session.commit()
        print("Database initialized successfully!")

# CLI Commands
def register_cli_commands(app):
    """Register CLI commands"""
    
    @app.cli.command()
    def init_db():
        """Initialize database"""
        init_database(app)
    
    @app.cli.command() 
    def create_admin():
        """Create admin user"""
        from models.usuario import Usuario, Rol
        import getpass
        
        email = input("Admin email: ")
        username = input("Admin username: ")
        nombre_completo = input("Full name: ")
        password = getpass.getpass("Password: ")
        
        # Check if user exists
        if Usuario.query.filter_by(email=email).first():
            print("User already exists!")
            return
        
        # Create user
        admin_user = Usuario(
            email=email,
            username=username,
            nombre_completo=nombre_completo,
            email_verificado=True,
            activo=True,
            perfil_completo=True
        )
        admin_user.set_password(password)
        
        # Add admin role
        admin_role = Rol.query.filter_by(nombre='admin').first()
        if admin_role:
            admin_user.roles.append(admin_role)
        
        db.session.add(admin_user)
        db.session.commit()
        
        print(f"Admin user '{username}' created successfully!")
    
    @app.cli.command()
    def cleanup_tokens():
        """Clean up expired tokens"""
        from models.token import Token

        token_count = Token.limpiar_tokens_expirados()

        db.session.commit()

        print(f"Cleaned up {token_count} expired tokens")

# Create app instance
app = create_app()
register_cli_commands(app)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=app.config.get('DEBUG', False))