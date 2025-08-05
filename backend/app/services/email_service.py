from flask import current_app, render_template_string
from flask_mail import Message
from app.extensions import mail
import threading


class EmailService:
    """Email service for sending various types of emails."""
    
    @staticmethod
    def send_async_email(app, msg):
        """Send email asynchronously."""
        with app.app_context():
            try:
                mail.send(msg)
            except Exception as e:
                app.logger.error(f"Failed to send email: {str(e)}")
    
    @staticmethod
    def send_email(subject, recipient, html_body, text_body=None):
        """Send email with HTML and optional text body."""
        if not current_app.config.get('MAIL_USERNAME'):
            current_app.logger.warning("Email not configured, skipping email send")
            return
        
        msg = Message(
            subject=subject,
            recipients=[recipient],
            html=html_body,
            body=text_body or html_body
        )
        
        # Send asynchronously
        thread = threading.Thread(
            target=EmailService.send_async_email,
            args=(current_app._get_current_object(), msg)
        )
        thread.start()
    
    @staticmethod
    def send_verification_email(email, token):
        """Send email verification email."""
        verification_url = f"{current_app.config.get('FRONTEND_URL')}/verify-email?token={token}"
        
        html_body = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <title>Verify Your Email - AI-Therapist</title>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                .header {{ background: #007bff; color: white; padding: 20px; text-align: center; }}
                .content {{ background: #f8f9fa; padding: 30px; }}
                .button {{ display: inline-block; background: #007bff; color: white; padding: 12px 24px; 
                          text-decoration: none; border-radius: 5px; margin: 20px 0; }}
                .footer {{ text-align: center; padding: 20px; color: #666; font-size: 14px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>Welcome to AI-Therapist!</h1>
                </div>
                <div class="content">
                    <h2>Verify Your Email Address</h2>
                    <p>Thank you for joining AI-Therapist. To complete your registration and start your journey to better mental health, please verify your email address by clicking the button below:</p>
                    
                    <a href="{verification_url}" class="button">Verify Email Address</a>
                    
                    <p>Or copy and paste this link into your browser:</p>
                    <p><a href="{verification_url}">{verification_url}</a></p>
                    
                    <p><strong>This link will expire in 24 hours.</strong></p>
                    
                    <p>If you didn't create an account with AI-Therapist, please ignore this email.</p>
                </div>
                <div class="footer">
                    <p>&copy; 2024 AI-Therapist. All rights reserved.</p>
                    <p>This is an automated message. Please do not reply to this email.</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        text_body = f"""
        Welcome to AI-Therapist!
        
        Thank you for joining AI-Therapist. Please verify your email address by visiting:
        {verification_url}
        
        This link will expire in 24 hours.
        
        If you didn't create an account with AI-Therapist, please ignore this email.
        """
        
        EmailService.send_email(
            subject="Verify your AI-Therapist account",
            recipient=email,
            html_body=html_body,
            text_body=text_body
        )
    
    @staticmethod
    def send_password_reset_email(email, token):
        """Send password reset email."""
        reset_url = f"{current_app.config.get('FRONTEND_URL')}/reset-password?token={token}"
        
        html_body = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <title>Password Reset - AI-Therapist</title>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                .header {{ background: #dc3545; color: white; padding: 20px; text-align: center; }}
                .content {{ background: #f8f9fa; padding: 30px; }}
                .button {{ display: inline-block; background: #dc3545; color: white; padding: 12px 24px; 
                          text-decoration: none; border-radius: 5px; margin: 20px 0; }}
                .footer {{ text-align: center; padding: 20px; color: #666; font-size: 14px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>Password Reset Request</h1>
                </div>
                <div class="content">
                    <h2>Reset Your Password</h2>
                    <p>We received a request to reset your AI-Therapist account password. Click the button below to create a new password:</p>
                    
                    <a href="{reset_url}" class="button">Reset Password</a>
                    
                    <p>Or copy and paste this link into your browser:</p>
                    <p><a href="{reset_url}">{reset_url}</a></p>
                    
                    <p><strong>This link will expire in 1 hour.</strong></p>
                    
                    <p>If you didn't request a password reset, please ignore this email. Your password will remain unchanged.</p>
                    
                    <p>For security reasons, this request was initiated from IP address: {current_app.config.get('CLIENT_IP', 'Unknown')}</p>
                </div>
                <div class="footer">
                    <p>&copy; 2024 AI-Therapist. All rights reserved.</p>
                    <p>This is an automated message. Please do not reply to this email.</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        EmailService.send_email(
            subject="Reset your AI-Therapist password",
            recipient=email,
            html_body=html_body
        )
    
    @staticmethod
    def send_account_deletion_confirmation(email):
        """Send account deletion confirmation email."""
        html_body = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <title>Account Deletion Scheduled - AI-Therapist</title>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                .header {{ background: #6c757d; color: white; padding: 20px; text-align: center; }}
                .content {{ background: #f8f9fa; padding: 30px; }}
                .button {{ display: inline-block; background: #28a745; color: white; padding: 12px 24px; 
                          text-decoration: none; border-radius: 5px; margin: 20px 0; }}
                .footer {{ text-align: center; padding: 20px; color: #666; font-size: 14px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>Account Deletion Scheduled</h1>
                </div>
                <div class="content">
                    <h2>Your Account Will Be Deleted</h2>
                    <p>We've received your request to delete your AI-Therapist account. Your account and all associated data will be permanently deleted in 30 days.</p>
                    
                    <p><strong>What happens next:</strong></p>
                    <ul>
                        <li>Your account will remain active for 30 days</li>
                        <li>After 30 days, all your data will be permanently deleted</li>
                        <li>This action cannot be undone after the 30-day period</li>
                    </ul>
                    
                    <p><strong>Changed your mind?</strong></p>
                    <p>You can cancel this deletion request at any time within the next 30 days by logging into your account.</p>
                    
                    <a href="{current_app.config.get('FRONTEND_URL')}/login" class="button">Cancel Deletion</a>
                    
                    <p>If you have any questions, please contact our support team.</p>
                </div>
                <div class="footer">
                    <p>&copy; 2024 AI-Therapist. All rights reserved.</p>
                    <p>This is an automated message. Please do not reply to this email.</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        EmailService.send_email(
            subject="Account deletion scheduled - AI-Therapist",
            recipient=email,
            html_body=html_body
        )
    
    @staticmethod
    def send_2fa_enabled_notification(email):
        """Send 2FA enabled notification."""
        html_body = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <title>Two-Factor Authentication Enabled - AI-Therapist</title>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                .header {{ background: #28a745; color: white; padding: 20px; text-align: center; }}
                .content {{ background: #f8f9fa; padding: 30px; }}
                .footer {{ text-align: center; padding: 20px; color: #666; font-size: 14px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1>Security Update</h1>
                </div>
                <div class="content">
                    <h2>Two-Factor Authentication Enabled</h2>
                    <p>Great news! Two-factor authentication has been successfully enabled on your AI-Therapist account.</p>
                    
                    <p><strong>What this means:</strong></p>
                    <ul>
                        <li>Your account is now more secure</li>
                        <li>You'll need your authenticator app when logging in</li>
                        <li>Your backup codes are ready for emergencies</li>
                    </ul>
                    
                    <p><strong>Important:</strong> Keep your backup codes in a safe place. You'll need them if you lose access to your authenticator app.</p>
                    
                    <p>If you didn't enable 2FA, please contact our support team immediately.</p>
                </div>
                <div class="footer">
                    <p>&copy; 2024 AI-Therapist. All rights reserved.</p>
                    <p>This is an automated message. Please do not reply to this email.</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        EmailService.send_email(
            subject="Two-factor authentication enabled - AI-Therapist",
            recipient=email,
            html_body=html_body
        )