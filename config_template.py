import os

class Config:
    SUPABASE_URL = os.environ.get('SUPABASE_URL', 'https://YOUR_PROJECT_ID.supabase.co')
    SUPABASE_KEY = os.environ.get('SUPABASE_KEY', 'YOUR_ANON_KEY')
    ADMIN_EMAILS = os.environ.get('ADMIN_EMAILS', 'admin@example.com').split(',')
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret')


