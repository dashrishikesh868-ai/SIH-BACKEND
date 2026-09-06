-- =============================================================================
-- SOCIALPULSE ANALYTICS - SUPABASE POSTGRESQL SCHEMA MIGRATION
-- =============================================================================
-- Run this complete script in the Supabase SQL Editor:
-- Dashboard -> SQL Editor -> New Query -> Paste & Click 'Run'
-- =============================================================================

-- Enable required cryptographic and UUID extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- =============================================================================
-- 1. TABLE: raw_posts (Ingested Social Media Posts)
-- =============================================================================
CREATE TABLE IF NOT EXISTS public.raw_posts (
    record_id TEXT PRIMARY KEY DEFAULT gen_random_uuid()::text,
    platform VARCHAR(20) NOT NULL,
    collected_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    post_id VARCHAR(255) NOT NULL,
    user_id_hashed VARCHAR(64) NOT NULL,
    content TEXT NOT NULL,
    language VARCHAR(10),
    location_raw TEXT,
    hashtags JSONB DEFAULT '[]'::jsonb,
    mentions JSONB DEFAULT '[]'::jsonb,
    topic_tags JSONB DEFAULT '[]'::jsonb,
    likes INTEGER DEFAULT 0,
    shares INTEGER DEFAULT 0,
    replies INTEGER DEFAULT 0,
    views INTEGER,
    media_type VARCHAR(20) DEFAULT 'text',
    parent_post_id VARCHAR(255),
    raw_metadata JSONB
);

-- Performance Indexes for raw_posts
CREATE INDEX IF NOT EXISTS idx_raw_posts_platform ON public.raw_posts(platform);
CREATE INDEX IF NOT EXISTS idx_raw_posts_collected_at ON public.raw_posts(collected_at DESC);
CREATE INDEX IF NOT EXISTS idx_raw_posts_user_id_hashed ON public.raw_posts(user_id_hashed);
CREATE INDEX IF NOT EXISTS idx_raw_posts_hashtags ON public.raw_posts USING gin(hashtags);

-- =============================================================================
-- 2. TABLE: user_profiles (Anonymized User Metadata)
-- =============================================================================
CREATE TABLE IF NOT EXISTS public.user_profiles (
    user_id_hashed VARCHAR(64) PRIMARY KEY,
    platform VARCHAR(20) NOT NULL,
    username VARCHAR(255),
    bio TEXT,
    location_raw TEXT,
    follower_count INTEGER DEFAULT 0,
    following_count INTEGER DEFAULT 0,
    post_count INTEGER DEFAULT 0,
    verified BOOLEAN DEFAULT FALSE,
    collected_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

-- Performance Indexes for user_profiles
CREATE INDEX IF NOT EXISTS idx_user_profiles_platform ON public.user_profiles(platform);
CREATE INDEX IF NOT EXISTS idx_user_profiles_followers ON public.user_profiles(follower_count DESC);

-- =============================================================================
-- 3. TABLE: sentiment_results (AI Emotion, Polarity & Stance Records)
-- =============================================================================
CREATE TABLE IF NOT EXISTS public.sentiment_results (
    record_id TEXT PRIMARY KEY DEFAULT gen_random_uuid()::text,
    post_id VARCHAR(255) NOT NULL,
    platform VARCHAR(20) NOT NULL,
    polarity VARCHAR(10) NOT NULL,
    polarity_score DOUBLE PRECISION NOT NULL,
    emotions JSONB DEFAULT '{}'::jsonb,
    primary_emotion VARCHAR(50),
    stance VARCHAR(20) NOT NULL DEFAULT 'neutral',
    stance_score DOUBLE PRECISION DEFAULT 0.0,
    is_sarcastic BOOLEAN DEFAULT FALSE,
    sarcasm_confidence DOUBLE PRECISION DEFAULT 0.0,
    analyzed_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now()),
    model_version VARCHAR(10) DEFAULT '1.0'
);

-- Performance Indexes for sentiment_results
CREATE INDEX IF NOT EXISTS idx_sentiment_post_id ON public.sentiment_results(post_id);
CREATE INDEX IF NOT EXISTS idx_sentiment_platform ON public.sentiment_results(platform);
CREATE INDEX IF NOT EXISTS idx_sentiment_polarity ON public.sentiment_results(polarity);
CREATE INDEX IF NOT EXISTS idx_sentiment_primary_emotion ON public.sentiment_results(primary_emotion);
CREATE INDEX IF NOT EXISTS idx_sentiment_analyzed_at ON public.sentiment_results(analyzed_at DESC);

-- =============================================================================
-- 4. TABLE: demographic_profiles (Inferred Behavioral Demographics)
-- =============================================================================
CREATE TABLE IF NOT EXISTS public.demographic_profiles (
    record_id TEXT PRIMARY KEY DEFAULT gen_random_uuid()::text,
    user_id_hashed VARCHAR(64) UNIQUE NOT NULL,
    platform VARCHAR(20) NOT NULL,
    age_group VARCHAR(10) DEFAULT 'unknown',
    age_confidence DOUBLE PRECISION DEFAULT 0.0,
    gender VARCHAR(20) DEFAULT 'unknown',
    gender_confidence DOUBLE PRECISION DEFAULT 0.0,
    country VARCHAR(100),
    city VARCHAR(100),
    country_code VARCHAR(5),
    primary_language VARCHAR(50),
    interest_cluster_id INTEGER,
    interest_cluster_label VARCHAR(100),
    profiled_at TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

-- Performance Indexes for demographic_profiles
CREATE INDEX IF NOT EXISTS idx_demo_user_id_hashed ON public.demographic_profiles(user_id_hashed);
CREATE INDEX IF NOT EXISTS idx_demo_country ON public.demographic_profiles(country);
CREATE INDEX IF NOT EXISTS idx_demo_age_group ON public.demographic_profiles(age_group);
CREATE INDEX IF NOT EXISTS idx_demo_gender ON public.demographic_profiles(gender);
CREATE INDEX IF NOT EXISTS idx_demo_cluster ON public.demographic_profiles(interest_cluster_label);

-- =============================================================================
-- 5. TABLE: trend_snapshots (Keyword & Topic Temporal Trajectories)
-- =============================================================================
CREATE TABLE IF NOT EXISTS public.trend_snapshots (
    record_id TEXT PRIMARY KEY DEFAULT gen_random_uuid()::text,
    rank INTEGER NOT NULL,
    topic TEXT NOT NULL,
    keywords JSONB DEFAULT '[]'::jsonb,
    trend_score DOUBLE PRECISION NOT NULL,
    velocity_percent DOUBLE PRECISION DEFAULT 0.0,
    sentiment_lean VARCHAR(50) DEFAULT 'neutral',
    platform_breakdown JSONB DEFAULT '{}'::jsonb,
    first_seen TIMESTAMPTZ,
    peak_at TIMESTAMPTZ,
    is_anomaly BOOLEAN DEFAULT FALSE,
    post_count INTEGER DEFAULT 0,
    snapshot_time TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

-- Performance Indexes for trend_snapshots
CREATE INDEX IF NOT EXISTS idx_trends_topic ON public.trend_snapshots(topic);
CREATE INDEX IF NOT EXISTS idx_trends_score ON public.trend_snapshots(trend_score DESC);
CREATE INDEX IF NOT EXISTS idx_trends_snapshot_time ON public.trend_snapshots(snapshot_time DESC);
CREATE INDEX IF NOT EXISTS idx_trends_anomaly ON public.trend_snapshots(is_anomaly);

-- =============================================================================
-- 6. TABLE: network_edges (Interaction Graph Topologies)
-- =============================================================================
CREATE TABLE IF NOT EXISTS public.network_edges (
    record_id TEXT PRIMARY KEY DEFAULT gen_random_uuid()::text,
    source_user VARCHAR(64) NOT NULL,
    target_user VARCHAR(64) NOT NULL,
    interaction_type VARCHAR(30) NOT NULL,
    weight INTEGER DEFAULT 1,
    platform VARCHAR(20) NOT NULL,
    sentiment_score DOUBLE PRECISION,
    timestamp TIMESTAMPTZ NOT NULL DEFAULT timezone('utc', now())
);

-- Performance Indexes for network_edges
CREATE INDEX IF NOT EXISTS idx_network_source ON public.network_edges(source_user);
CREATE INDEX IF NOT EXISTS idx_network_target ON public.network_edges(target_user);
CREATE INDEX IF NOT EXISTS idx_network_timestamp ON public.network_edges(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_network_interaction ON public.network_edges(interaction_type);

-- =============================================================================
-- 7. ROW LEVEL SECURITY (RLS) POLICIES
-- =============================================================================
-- Enable RLS on all analytical tables
ALTER TABLE public.raw_posts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.sentiment_results ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.demographic_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.trend_snapshots ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.network_edges ENABLE ROW LEVEL SECURITY;

-- Allow Public/Anon Read Access (Safe for Dashboard and Frontend Analytics)
CREATE POLICY "Allow public read on raw_posts" ON public.raw_posts FOR SELECT USING (true);
CREATE POLICY "Allow public read on user_profiles" ON public.user_profiles FOR SELECT USING (true);
CREATE POLICY "Allow public read on sentiment_results" ON public.sentiment_results FOR SELECT USING (true);
CREATE POLICY "Allow public read on demographic_profiles" ON public.demographic_profiles FOR SELECT USING (true);
CREATE POLICY "Allow public read on trend_snapshots" ON public.trend_snapshots FOR SELECT USING (true);
CREATE POLICY "Allow public read on network_edges" ON public.network_edges FOR SELECT USING (true);

-- Allow Full Backend Operations (Service Role & Authenticated API Inserts/Updates)
CREATE POLICY "Allow service role all on raw_posts" ON public.raw_posts FOR ALL USING (true) WITH CHECK (true);
CREATE POLICY "Allow service role all on user_profiles" ON public.user_profiles FOR ALL USING (true) WITH CHECK (true);
CREATE POLICY "Allow service role all on sentiment_results" ON public.sentiment_results FOR ALL USING (true) WITH CHECK (true);
CREATE POLICY "Allow service role all on demographic_profiles" ON public.demographic_profiles FOR ALL USING (true) WITH CHECK (true);
CREATE POLICY "Allow service role all on trend_snapshots" ON public.trend_snapshots FOR ALL USING (true) WITH CHECK (true);
CREATE POLICY "Allow service role all on network_edges" ON public.network_edges FOR ALL USING (true) WITH CHECK (true);

-- =============================================================================
-- 8. SUPABASE REALTIME REPLICATION (Optional: Live Frontend Subscriptions)
-- =============================================================================
-- Add tables to the realtime publication so frontends can listen to live updates:
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_publication WHERE pubname = 'supabase_realtime') THEN
        ALTER PUBLICATION supabase_realtime ADD TABLE public.raw_posts;
        ALTER PUBLICATION supabase_realtime ADD TABLE public.sentiment_results;
        ALTER PUBLICATION supabase_realtime ADD TABLE public.trend_snapshots;
    END IF;
END $$;

-- =============================================================================
-- SUCCESS CONFIRMATION
-- =============================================================================
SELECT '✅ SocialPulse database schema successfully deployed to Supabase!' AS status;
