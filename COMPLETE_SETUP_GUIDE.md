# Complete Setup Guide

## Supabase
1. Create a project.
2. Run `database_setup.sql` in SQL Editor.
3. Run `supabase_setup.sql` to create the `media` storage bucket and policies.
4. Configure Authentication → URL: `http://localhost:5000`.

## App Config
Set environment variables (or edit `config.py`):
```
SUPABASE_URL, SUPABASE_KEY, SECRET_KEY, ADMIN_EMAILS
```

## Run
```
pip install -r requirements.txt
python app.py
```

## Troubleshooting
- If `relation does not exist`: run the SQL files.
- If RLS errors: ensure policies in `database_setup.sql` executed.
- If media upload fails: ensure `media` bucket exists and is public-read.


