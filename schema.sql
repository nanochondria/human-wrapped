-- Human Wrapped (2026 Edition) — Supabase PostgreSQL Schema & Storage Setup
-- Run in the Supabase SQL Editor.

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 1. Wrappeds Table
CREATE TABLE IF NOT EXISTS public.wrappeds (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    slug TEXT NOT NULL UNIQUE,
    recipient_label TEXT NOT NULL,
    sender_name TEXT NOT NULL,
    unlock_local_dt TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'locked', 'unlocked')),
    claimed_email_hash TEXT,
    slides_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    video_url TEXT,
    closing_letter TEXT NOT NULL DEFAULT '' CHECK (char_length(closing_letter) <= 2000),
    music_track TEXT,
    pending_email_enc TEXT,
    unlock_utc_at TIMESTAMPTZ,
    pending_otp_hash TEXT,
    pending_otp_expires_at TIMESTAMPTZ,
    unlock_email_sent_at TIMESTAMPTZ,
    unlocked_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Case-insensitive uniqueness on recipient_label to prevent accidental duplicate Wrappeds
CREATE UNIQUE INDEX IF NOT EXISTS wrappeds_recipient_label_lower_idx
    ON public.wrappeds (lower(recipient_label));

CREATE INDEX IF NOT EXISTS wrappeds_slug_idx
    ON public.wrappeds (slug);

-- Drop legacy Jan 15 unlock check constraint if present (testing mode)
ALTER TABLE public.wrappeds DROP CONSTRAINT IF EXISTS wrappeds_unlock_local_dt_check;

-- 2. OTP Challenges Table (Zero plain-text emails stored)
CREATE TABLE IF NOT EXISTS public.otp_challenges (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    scope TEXT NOT NULL, -- 'admin' or 'wrapped:<slug>'
    email_hash TEXT NOT NULL,
    code_hash TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0 AND attempts <= 5),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL DEFAULT (now() + interval '10 minutes')
);

CREATE INDEX IF NOT EXISTS otp_challenges_scope_created_idx
    ON public.otp_challenges (scope, created_at DESC);

-- 3. Reply Letters Table (1 reply max per Wrapped)
CREATE TABLE IF NOT EXISTS public.reply_letters (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    wrapped_id UUID NOT NULL UNIQUE REFERENCES public.wrappeds(id) ON DELETE CASCADE,
    author_name TEXT NOT NULL,
    body TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- 4. Row-Level Security (RLS) & Role Privileges
-- FastAPI connects using SUPABASE_SERVICE_ROLE_KEY (service_role bypasses RLS, but needs explicit table GRANTs).
ALTER TABLE public.wrappeds ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.otp_challenges ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.reply_letters ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.wrappeds, public.otp_challenges, public.reply_letters FROM anon, authenticated;
GRANT USAGE ON SCHEMA public TO service_role;
GRANT ALL PRIVILEGES ON TABLE public.wrappeds, public.otp_challenges, public.reply_letters TO service_role;

-- 5. Storage Bucket Setup (Project: humanWrapped, Bucket: wrapped2026)
-- Public read bucket for 4:5 baked WebP/JPEG photos and 30s-120s vertical MP4/MOV videos.
-- Uploads happen exclusively via short-lived Signed Upload URLs minted by FastAPI.
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES (
    'wrapped2026',
    'wrapped2026',
    true,
    50331648, -- 48 MB max file size
    ARRAY['image/webp', 'image/jpeg', 'video/mp4', 'video/quicktime']
)
ON CONFLICT (id) DO UPDATE SET
    public = EXCLUDED.public,
    file_size_limit = EXCLUDED.file_size_limit,
    allowed_mime_types = EXCLUDED.allowed_mime_types;

-- Public read policy for objects in wrapped2026 (required for crossorigin="anonymous" PNG export & <video> playback)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
        WHERE schemaname = 'storage' AND tablename = 'objects' AND policyname = 'Public read wrapped2026'
    ) THEN
        CREATE POLICY "Public read wrapped2026"
            ON storage.objects FOR SELECT
            USING (bucket_id = 'wrapped2026');
    END IF;
END $$;

-- 6. Migration SQL for Early OTP Pre-Registration & Scheduled Unlock Delivery
ALTER TABLE public.wrappeds ADD COLUMN IF NOT EXISTS pending_email_enc TEXT;
ALTER TABLE public.wrappeds ADD COLUMN IF NOT EXISTS unlock_utc_at TIMESTAMPTZ;
ALTER TABLE public.wrappeds ADD COLUMN IF NOT EXISTS pending_otp_hash TEXT;
ALTER TABLE public.wrappeds ADD COLUMN IF NOT EXISTS pending_otp_expires_at TIMESTAMPTZ;
ALTER TABLE public.wrappeds ADD COLUMN IF NOT EXISTS unlock_email_sent_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS wrappeds_pending_unlock_idx
    ON public.wrappeds (unlock_utc_at)
    WHERE pending_email_enc IS NOT NULL AND unlock_email_sent_at IS NULL;

CREATE INDEX IF NOT EXISTS otp_challenges_scope_email_created_idx
    ON public.otp_challenges (scope, email_hash, created_at DESC);

-- Atomic single-round-trip OTP verification & consumption (cuts verify latency)
CREATE OR REPLACE FUNCTION public.verify_and_consume_otp(
    p_scope TEXT,
    p_email_hash TEXT,
    p_code_hash TEXT,
    p_max_attempts INTEGER DEFAULT 5
) RETURNS TABLE(ok BOOLEAN, status_code INTEGER, message TEXT)
LANGUAGE plpgsql
SECURITY DEFINER
AS $$
DECLARE
    v_row public.otp_challenges%ROWTYPE;
    v_now TIMESTAMPTZ := now();
    v_next_attempts INTEGER;
BEGIN
    SELECT * INTO v_row
    FROM public.otp_challenges
    WHERE scope = p_scope AND email_hash = p_email_hash
    ORDER BY created_at DESC
    LIMIT 1
    FOR UPDATE;

    IF NOT FOUND THEN
        RETURN QUERY SELECT FALSE, 400, 'No active verification code found. Request a new code.';
        RETURN;
    END IF;
    IF v_now > v_row.expires_at THEN
        RETURN QUERY SELECT FALSE, 400, 'Verification code expired. Request a new code.';
        RETURN;
    END IF;
    IF v_row.attempts >= p_max_attempts THEN
        RETURN QUERY SELECT FALSE, 429, 'Maximum failed attempts (5) reached. Request a new code.';
        RETURN;
    END IF;
    IF v_row.code_hash <> p_code_hash THEN
        v_next_attempts := v_row.attempts + 1;
        UPDATE public.otp_challenges SET attempts = v_next_attempts WHERE id = v_row.id;
        IF v_next_attempts >= p_max_attempts THEN
            RETURN QUERY SELECT FALSE, 429, 'Invalid code. Maximum attempts reached; request a new code.';
        ELSE
            RETURN QUERY SELECT FALSE, 400, format('Invalid verification code (%s attempt(s) left).', p_max_attempts - v_next_attempts);
        END IF;
        RETURN;
    END IF;

    UPDATE public.otp_challenges SET expires_at = v_now WHERE id = v_row.id;
    RETURN QUERY SELECT TRUE, 200, 'OK';
END;
$$;

GRANT EXECUTE ON FUNCTION public.verify_and_consume_otp(TEXT, TEXT, TEXT, INTEGER) TO service_role;
