import os
from datetime import timedelta

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'your-secret-key-here'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or 'sqlite:///whatsapp_automation.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=60)
    
    # WhatsApp automation settings
    WHATSAPP_CHROME_PROFILE_PATH = os.path.join(os.getcwd(), 'chrome_profile')
    MESSAGE_DELAY_MIN = 2
    MESSAGE_DELAY_MAX = 5
