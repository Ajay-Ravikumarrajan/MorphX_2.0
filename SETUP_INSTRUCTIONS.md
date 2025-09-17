## Project Setup (Local + Supabase)

### 1) Create Supabase Project
- Go to the Supabase dashboard, create a new project, and copy your Project URL and anon key.

### 2) Configure Environment
- Create a `.env` (or set env vars) with:
```
SUPABASE_URL=https://YOUR_PROJECT_ID.supabase.co
SUPABASE_KEY=YOUR_ANON_KEY
SUPABASE_SERVICE_KEY=YOUR_SERVICE_ROLE_KEY
SECRET_KEY=dev-secret
ADMIN_EMAILS=admin@example.com
```

### 3) Install Dependencies
```
pip install -r requirements.txt
```

### 4) Create Database Schema
- Open `database_setup.sql` in the Supabase SQL Editor and run it.
- This creates tables, RLS policies, and triggers.

### 5) Create Storage Bucket
- Option A: Run `supabase_setup.sql` in SQL Editor.
- Option B: Run `python setup_campus_live.py` (requires `SUPABASE_SERVICE_KEY`).

### 6) Run Locally
```
python app.py
```
Open http://localhost:5000

### 7) Admin User (Optional)
- In Supabase Dashboard → Authentication → Users → Add user (your admin email)
- Then in SQL Editor:
```
UPDATE users SET is_admin = true WHERE email = 'your-admin@example.com';
```

### 8) Test Connection
```
python test_connection.py
```

### Notes
- Passwords cannot be viewed; reset them via Authentication → Users.
- Do not expose the service role key in client-side code.


