import os
from supabase import create_client, Client

def test():
    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_KEY") or os.environ.get("SUPABASE_SERVICE_KEY")
    assert url and key, "Set SUPABASE_URL and SUPABASE_KEY (or SERVICE KEY)"
    client: Client = create_client(url, key)

    # Ping auth
    try:
        users = client.auth.admin.list_users()
        print("Auth OK: users count:", len(users.users))
    except Exception as e:
        print("Auth admin list error (ok if using anon key):", e)

    # List tables via a simple select
    try:
        client.table('resources').select('*').limit(1).execute()
        print("DB OK: resources table reachable")
    except Exception as e:
        print("DB error:", e)

if __name__ == "__main__":
    test()


