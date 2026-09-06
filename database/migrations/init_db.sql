-- ===============================================================
-- SocialPulse Analytics: Initial PostgreSQL / TimescaleDB Schema
-- ===============================================================

-- 1. Enable Required Extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Enable TimescaleDB if installed in PostgreSQL environment
DO $$
BEGIN
    CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE;
EXCEPTION
    WHEN OTHERS THEN
        RAISE NOTICE 'TimescaleDB extension not installed or not available, proceeding with standard PostgreSQL tables.';
END $$;

-- 2. Table: raw_posts
CREATE TABLE IF NOT EXISTS raw_posts (
    record_id UUID NOT NULL,
    platform VARCHAR(20) NOT NULL,
    collected_at TIMESTAMPTZ NOT NULL,
    post_id VARCHAR(255) NOT NULL,
    user_id_hashed VARCHAR(64) NOT NULL,
    content TEXT NOT NULL,
    language VARCHAR(10),
    location_raw TEXT,
    hashtags TEXT[],
    mentions TEXT[],
    likes INTEGER DEFAULT 0,
    shares INTEGER DEFAULT 0,
    replies INTEGER DEFAULT 0,
    views INTEGER,
    media_type VARCHAR(20) DEFAULT 'text',
    parent_post_id VARCHAR(255),
    topic_tags TEXT[],
    PRIMARY KEY (record_id, collected_at),
    CONSTRAINT uq_raw_posts_platform_post UNIQUE (platform, post_id, collected_at)
);

-- Convert raw_posts to hypertable if TimescaleDB is loaded
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'timescaledb') THEN
        PERFORM create_hypertable(
            'raw_posts',
            'collected_at',
            chunk_time_interval => INTERVAL '1 day',
            if_not_exists => TRUE
        );
    END IF;
EXCEPTION
    WHEN OTHERS THEN
        RAISE NOTICE 'Skipping create_hypertable for raw_posts.';
END $$;

-- 3. Table: sentiment_results
CREATE TABLE IF NOT EXISTS sentiment_results (
    record_id UUID NOT NULL,
    post_id VARCHAR(255) NOT NULL,
    platform VARCHAR(20) NOT NULL,
    polarity VARCHAR(10) NOT NULL,
    polarity_score FLOAT NOT NULL,
    emotions JSONB DEFAULT '{}',
    primary_emotion VARCHAR(50),
    stance VARCHAR(20) NOT NULL,
    stance_score FLOAT,
    is_sarcastic BOOLEAN DEFAULT FALSE,
    sarcasm_confidence FLOAT DEFAULT 0,
    analyzed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    model_version VARCHAR(10) DEFAULT '1.0',
    PRIMARY KEY (record_id, analyzed_at)
);

-- Convert sentiment_results to hypertable if TimescaleDB is loaded
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'timescaledb') THEN
        PERFORM create_hypertable(
            'sentiment_results',
            'analyzed_at',
            chunk_time_interval => INTERVAL '1 day',
            if_not_exists => TRUE
        );
    END IF;
EXCEPTION
    WHEN OTHERS THEN
        RAISE NOTICE 'Skipping create_hypertable for sentiment_results.';
END $$;

-- 4. Table: demographic_profiles
CREATE TABLE IF NOT EXISTS demographic_profiles (
    record_id UUID PRIMARY KEY,
    user_id_hashed VARCHAR(64) UNIQUE NOT NULL,
    platform VARCHAR(20) NOT NULL,
    age_group VARCHAR(10),
    age_confidence FLOAT DEFAULT 0,
    gender VARCHAR(20) DEFAULT 'unknown',
    gender_confidence FLOAT DEFAULT 0,
    country VARCHAR(100),
    city VARCHAR(100),
    country_code VARCHAR(5),
    latitude FLOAT,
    longitude FLOAT,
    primary_language VARCHAR(50),
    interest_cluster_id INTEGER,
    interest_cluster_label VARCHAR(100),
    profiled_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 5. Table: trend_snapshots
CREATE TABLE IF NOT EXISTS trend_snapshots (
    record_id UUID DEFAULT gen_random_uuid(),
    rank INTEGER NOT NULL,
    topic TEXT NOT NULL,
    keywords TEXT[],
    trend_score FLOAT NOT NULL,
    velocity_percent FLOAT,
    sentiment_lean VARCHAR(50),
    platform_breakdown JSONB DEFAULT '{}',
    first_seen TIMESTAMPTZ,
    peak_at TIMESTAMPTZ,
    is_anomaly BOOLEAN DEFAULT FALSE,
    post_count INTEGER DEFAULT 0,
    snapshot_time TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (record_id, snapshot_time)
);

-- Convert trend_snapshots to hypertable if TimescaleDB is loaded
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'timescaledb') THEN
        PERFORM create_hypertable(
            'trend_snapshots',
            'snapshot_time',
            chunk_time_interval => INTERVAL '1 day',
            if_not_exists => TRUE
        );
    END IF;
EXCEPTION
    WHEN OTHERS THEN
        RAISE NOTICE 'Skipping create_hypertable for trend_snapshots.';
END $$;

-- 6. Indexes
CREATE INDEX IF NOT EXISTS idx_raw_posts_platform_collected
    ON raw_posts (platform, collected_at DESC);

CREATE INDEX IF NOT EXISTS idx_raw_posts_user_id_hashed
    ON raw_posts (user_id_hashed);

CREATE INDEX IF NOT EXISTS idx_raw_posts_hashtags_gin
    ON raw_posts USING GIN (hashtags);

CREATE INDEX IF NOT EXISTS idx_raw_posts_language
    ON raw_posts (language);

CREATE INDEX IF NOT EXISTS idx_sentiment_results_post_id
    ON sentiment_results (post_id);

CREATE INDEX IF NOT EXISTS idx_sentiment_results_polarity
    ON sentiment_results (polarity);

CREATE INDEX IF NOT EXISTS idx_sentiment_results_primary_emotion
    ON sentiment_results (primary_emotion);

CREATE INDEX IF NOT EXISTS idx_demographic_profiles_country
    ON demographic_profiles (country);

CREATE INDEX IF NOT EXISTS idx_demographic_profiles_age_group
    ON demographic_profiles (age_group);

CREATE INDEX IF NOT EXISTS idx_demographic_profiles_cluster
    ON demographic_profiles (interest_cluster_id);

CREATE INDEX IF NOT EXISTS idx_trend_snapshots_score
    ON trend_snapshots (trend_score DESC);

CREATE INDEX IF NOT EXISTS idx_trend_snapshots_time
    ON trend_snapshots (snapshot_time DESC);

-- 7. TimescaleDB Continuous Aggregate View
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'timescaledb') THEN
        EXECUTE '
        CREATE MATERIALIZED VIEW IF NOT EXISTS hourly_sentiment_avg
        WITH (timescaledb.continuous) AS
        SELECT
            time_bucket(''1 hour'', analyzed_at) AS bucket,
            platform,
            AVG(polarity_score) AS avg_polarity,
            COUNT(*) AS post_count,
            SUM(CASE WHEN polarity = ''positive'' THEN 1 ELSE 0 END) AS positive_count,
            SUM(CASE WHEN polarity = ''negative'' THEN 1 ELSE 0 END) AS negative_count,
            SUM(CASE WHEN polarity = ''neutral''  THEN 1 ELSE 0 END) AS neutral_count
        FROM sentiment_results
        GROUP BY 1, 2
        WITH NO DATA;';
    END IF;
EXCEPTION
    WHEN OTHERS THEN
        RAISE NOTICE 'Continuous aggregate hourly_sentiment_avg could not be created or already exists.';
END $$;
