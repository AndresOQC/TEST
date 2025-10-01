import re
from email_validator import validate_email, EmailNotValidError
from flask import current_app

class ValidationError(Exception):
    """Custom validation error"""
    def __init__(self, message, details=None):
        super().__init__(message)
        self.details = details

class ValidadorPassword:
    """Password validation utilities"""

    @staticmethod
    def validar_fortaleza(password):
        """Validate password strength"""
        errors = []

        # Length check
        if len(password) < current_app.config.get('PASSWORD_MIN_LENGTH', 8):
            errors.append(f"Password must be at least {current_app.config.get('PASSWORD_MIN_LENGTH', 8)} characters long")

        # Uppercase check
        if current_app.config.get('PASSWORD_REQUIRE_UPPERCASE', True):
            if not re.search(r'[A-Z]', password):
                errors.append("Password must contain at least one uppercase letter")

        # Lowercase check
        if current_app.config.get('PASSWORD_REQUIRE_LOWERCASE', True):
            if not re.search(r'[a-z]', password):
                errors.append("Password must contain at least one lowercase letter")

        # Number check
        if current_app.config.get('PASSWORD_REQUIRE_NUMBERS', True):
            if not re.search(r'\d', password):
                errors.append("Password must contain at least one number")

        # Symbol check
        if current_app.config.get('PASSWORD_REQUIRE_SYMBOLS', True):
            if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
                errors.append("Password must contain at least one special character")

        # Common passwords check
        common_passwords = [
            'password', '123456', '12345678', 'qwerty', 'abc123',
            'password123', 'admin', 'letmein', 'welcome', 'monkey'
        ]

        if password.lower() in common_passwords:
            errors.append("Password is too common")

        return errors

    @staticmethod
    def validar_password(password, confirm_password=None):
        """Complete password validation"""
        if not password:
            raise ValidationError("Password is required")

        if confirm_password is not None and password != confirm_password:
            raise ValidationError("Passwords do not match")

        strength_errors = ValidadorPassword.validar_fortaleza(password)
        if strength_errors:
            raise ValidationError("Password is too weak", details=strength_errors)

        return True

class ValidadorEmail:
    """Email validation utilities"""

    @staticmethod
    def validar_email(email):
        """Validate email format"""
        if not email:
            raise ValidationError("Email is required")

        try:
            # Validate email format
            validated_email = validate_email(email)
            return validated_email.email
        except EmailNotValidError as e:
            raise ValidationError(f"Invalid email format: {str(e)}")

    @staticmethod
    def es_dominio_permitido(email, dominios_permitidos=None):
        """Check if email domain is allowed"""
        if not dominios_permitidos:
            return True

        domain = email.split('@')[1].lower()
        return domain in [d.lower() for d in dominios_permitidos]
