-- One-shot setup script for Supabase project
-- Run this once after creating the project

-- Create schema objects
\i database_setup.sql

-- Create storage bucket for media (run in SQL editor)
-- Note: Requires storage extension; Supabase enables this by default
DO $$
BEGIN
    PERFORM 1 FROM storage.buckets WHERE name = 'media';
    IF NOT FOUND THEN
        INSERT INTO storage.buckets (id, name, public) VALUES ('media', 'media', true);
    END IF;
END $$;

-- Public read access to media bucket
CREATE POLICY IF NOT EXISTS "Public can read media bucket"
ON storage.objects FOR SELECT
USING (bucket_id = 'media');

-- Authenticated users can insert into media bucket
CREATE POLICY IF NOT EXISTS "Auth can upload media"
ON storage.objects FOR INSERT
TO authenticated
WITH CHECK (bucket_id = 'media');


