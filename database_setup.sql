-- Database schema for the app (run in Supabase SQL Editor)
-- Safe to run multiple times (IF NOT EXISTS used where possible)

-- Extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Users profile table (links to auth.users)
CREATE TABLE IF NOT EXISTS public.users (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    username VARCHAR(50) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    is_admin BOOLEAN DEFAULT FALSE,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Resources
CREATE TABLE IF NOT EXISTS public.resources (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    description TEXT,
    category VARCHAR(100) DEFAULT 'general',
    location VARCHAR(255),
    created_by UUID REFERENCES public.users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Status updates
CREATE TABLE IF NOT EXISTS public.status_updates (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    resource_id UUID NOT NULL REFERENCES public.resources(id) ON DELETE CASCADE,
    user_id UUID REFERENCES public.users(id) ON DELETE SET NULL,
    status_message TEXT,
    crowd_level VARCHAR(20) CHECK (crowd_level IN ('Low','Medium','High','Very High')),
    chips_available VARCHAR(20) CHECK (chips_available IN ('Yes','No','Limited','Unknown')),
    queue_length VARCHAR(20) CHECK (queue_length IN ('None','Short','Medium','Long','Very Long')),
    is_verified BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Upvotes
CREATE TABLE IF NOT EXISTS public.upvotes (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    resource_id UUID NOT NULL REFERENCES public.resources(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(resource_id, user_id)
);

-- Media files (images/videos)
CREATE TABLE IF NOT EXISTS public.media_files (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    resource_id UUID NOT NULL REFERENCES public.resources(id) ON DELETE CASCADE,
    file_name VARCHAR(255) NOT NULL,
    file_path TEXT NOT NULL,
    file_type VARCHAR(50) NOT NULL,
    file_size BIGINT NOT NULL,
    mime_type VARCHAR(100) NOT NULL,
    uploaded_by UUID REFERENCES public.users(id) ON DELETE SET NULL,
    is_primary BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Messages / comments / reactions
CREATE TABLE IF NOT EXISTS public.messages (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    resource_id UUID NOT NULL REFERENCES public.resources(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    message_text TEXT,
    message_type VARCHAR(20) DEFAULT 'comment',
    reaction_type VARCHAR(20),
    parent_id UUID REFERENCES public.messages(id) ON DELETE CASCADE,
    is_edited BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_status_updates_resource ON public.status_updates(resource_id);
CREATE INDEX IF NOT EXISTS idx_upvotes_resource_user ON public.upvotes(resource_id, user_id);
CREATE INDEX IF NOT EXISTS idx_media_files_resource ON public.media_files(resource_id);
CREATE INDEX IF NOT EXISTS idx_messages_resource ON public.messages(resource_id);

-- RLS
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.resources ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.status_updates ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.upvotes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.media_files ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.messages ENABLE ROW LEVEL SECURITY;

-- Policies
CREATE POLICY IF NOT EXISTS "Users can view all users" ON public.users FOR SELECT USING (true);
CREATE POLICY IF NOT EXISTS "Users can update their own profile" ON public.users FOR UPDATE USING (auth.uid() = id);

CREATE POLICY IF NOT EXISTS "Anyone can view resources" ON public.resources FOR SELECT USING (true);
CREATE POLICY IF NOT EXISTS "Authenticated can insert resources" ON public.resources FOR INSERT WITH CHECK (auth.role() = 'authenticated');
CREATE POLICY IF NOT EXISTS "Owners can update resources" ON public.resources FOR UPDATE USING (created_by = auth.uid());

CREATE POLICY IF NOT EXISTS "Anyone can view status" ON public.status_updates FOR SELECT USING (true);
CREATE POLICY IF NOT EXISTS "Authenticated can insert status" ON public.status_updates FOR INSERT WITH CHECK (auth.role() = 'authenticated');

CREATE POLICY IF NOT EXISTS "Anyone can view upvotes" ON public.upvotes FOR SELECT USING (true);
CREATE POLICY IF NOT EXISTS "Authenticated can insert upvotes" ON public.upvotes FOR INSERT WITH CHECK (auth.role() = 'authenticated');
CREATE POLICY IF NOT EXISTS "Owners can delete upvotes" ON public.upvotes FOR DELETE USING (user_id = auth.uid());

CREATE POLICY IF NOT EXISTS "Anyone can view media" ON public.media_files FOR SELECT USING (true);
CREATE POLICY IF NOT EXISTS "Authenticated can insert media" ON public.media_files FOR INSERT WITH CHECK (auth.role() = 'authenticated');

CREATE POLICY IF NOT EXISTS "Anyone can view messages" ON public.messages FOR SELECT USING (true);
CREATE POLICY IF NOT EXISTS "Authenticated can insert messages" ON public.messages FOR INSERT WITH CHECK (auth.role() = 'authenticated');

-- Trigger to auto-create user profile from auth.users
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO public.users (id, username, email, is_admin)
    VALUES (
        NEW.id,
        COALESCE(NEW.raw_user_meta_data->>'username', split_part(NEW.email, '@', 1)),
        NEW.email,
        false
    )
    ON CONFLICT (id) DO NOTHING;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
AFTER INSERT ON auth.users
FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();


