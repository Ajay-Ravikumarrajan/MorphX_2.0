import os
from supabase import create_client, Client

SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY")

def main() -> None:
    if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
        print("Set SUPABASE_URL and SUPABASE_SERVICE_KEY env vars first.")
        return

    supabase: Client = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)

    # Ensure media bucket exists
    try:
        buckets = supabase.storage.list_buckets()
        if not any(b.name == 'media' for b in buckets):
            supabase.storage.create_bucket('media', public=True)
            print("Created 'media' bucket")
        else:
            print("'media' bucket already exists")
    except Exception as e:
        print("Storage setup error:", e)

if __name__ == "__main__":
    main()


