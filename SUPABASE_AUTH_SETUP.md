## Supabase Auth Setup

1. In Authentication → Settings:
   - Site URL: `http://localhost:5000`
   - Redirect URLs: `http://localhost:5000/**`
   - (Optional) Enable email confirmations.

2. Add a test user in Authentication → Users.

3. To reset a password or set a new one, open a user → Set new password.

4. User profiles are auto-created in `public.users` via the `handle_new_user` trigger.


