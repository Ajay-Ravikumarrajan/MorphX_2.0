import os

# config.py
class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or '75bd18f6b2ad7ad74092c93e4becabdfb92c6b78fe5c4e06e93cf227a38d456b'
    SUPABASE_URL = os.environ.get('SUPABASE_URL') or 'https://zyvlipymtvbedgotjuoa.supabase.co'
    SUPABASE_KEY = os.environ.get('SUPABASE_KEY') or 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6Inp5dmxpcHltdHZiZWRnb3RqdW9hIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NTgwODAwODksImV4cCI6MjA3MzY1NjA4OX0.SEtetnAkKAXJcS9W8oM0b0Pj7JEzFvFDBYf-2LUoqB4'
    ADMIN_EMAILS = os.environ.get('ADMIN_EMAILS', 'admin@example.com').split(',')
    ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'admin123')

