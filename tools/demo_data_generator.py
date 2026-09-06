"""
tools/demo_data_generator.py
------------------------------
Generates realistic fake social media data for testing
and demonstration purposes.

WHY IS THIS NEEDED?
  When you first set up the project, there is no data.
  The dashboard will be empty and charts won't render.
  This script fills the database with realistic fake data
  so you can immediately see all features working.

WHAT IT GENERATES:
  - 200 fake Twitter posts (about AI, tech, politics)
  - 100 fake Reddit posts (from various subreddits)
  - 50 fake YouTube comments
  - 50 fake user profiles with bios and locations
  - Sentiment analysis results for all posts
  - Demographic profiles for all users
  - Network edges (interaction graph)
  - Trend snapshots

Usage:
    python tools/demo_data_generator.py

    # Or with options:
    python tools/demo_data_generator.py --posts 500
    python tools/demo_data_generator.py --clear  # Clear existing data first
"""

import sys
import os
import random
import uuid
import argparse
from datetime import datetime, timedelta

# Fix Windows console charmap encoding issues with emojis
if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from dotenv import load_dotenv
load_dotenv()


# ── Fake data pools ───────────────────────────────────────────

FAKE_TOPICS = [
    "artificial intelligence", "machine learning", "ChatGPT",
    "climate change", "renewable energy", "solar power",
    "cryptocurrency", "Bitcoin", "blockchain", "DeFi",
    "mental health", "anxiety", "therapy", "mindfulness",
    "SpaceX", "NASA", "Mars mission", "space exploration",
    "Python programming", "software engineering", "web development",
    "electric vehicles", "Tesla", "autonomous driving",
    "COVID vaccine", "healthcare reform", "medical research",
    "social media", "TikTok", "Instagram algorithm",
    "remote work", "work from home", "productivity",
    "startup culture", "venture capital", "entrepreneurship",
]

FAKE_HASHTAGS = [
    "#AI", "#MachineLearning", "#Tech", "#Python", "#DataScience",
    "#ClimateChange", "#Sustainability", "#GreenEnergy", "#EV",
    "#Crypto", "#Bitcoin", "#Web3", "#NFT", "#DeFi",
    "#MentalHealth", "#Wellness", "#Mindfulness", "#SelfCare",
    "#SpaceX", "#NASA", "#Science", "#Innovation",
    "#StartupLife", "#Entrepreneurship", "#Business",
    "#RemoteWork", "#WFH", "#Productivity", "#Career",
]

FAKE_POST_TEMPLATES = [
    # Positive
    "Just read about {topic} and it's absolutely fascinating! {hashtag} {hashtag2}",
    "Incredible breakthrough in {topic}! This changes everything. {hashtag}",
    "So excited about the future of {topic}! The possibilities are endless. {hashtag}",
    "Amazing progress in {topic} this week! {hashtag} {hashtag2}",
    "I love how {topic} is transforming our world. {hashtag}",
    # Negative
    "Seriously concerned about the impact of {topic} on society. {hashtag}",
    "Why is nobody talking about the risks of {topic}?? {hashtag}",
    "The {topic} situation is getting out of hand. {hashtag} {hashtag2}",
    "I'm so frustrated with {topic} right now. {hashtag}",
    "This {topic} trend is deeply worrying. We need to talk. {hashtag}",
    # Neutral
    "New report released on {topic}. Interesting findings. {hashtag}",
    "Thread on {topic}: Here's what the research says: {hashtag}",
    "Update on {topic} developments this week. {hashtag} {hashtag2}",
    "Quick summary of {topic} news you might have missed. {hashtag}",
    "What do you think about {topic}? Drop your thoughts below. {hashtag}",
    # Sarcastic
    "Oh great, another {topic} 'innovation' that solves nothing 🙄 {hashtag}",
    "Wow, {topic} is definitely going to save us all. Sure it will. {hashtag}",
    "Because what we definitely needed was MORE {topic} disruption. {hashtag}",
]

FAKE_BIOS = [
    "Software Engineer | he/him | San Francisco | Tech & AI enthusiast",
    "Data Scientist at Google | Python lover | Born 1992 | NYC",
    "Climate activist | Environmental researcher | she/her | London",
    "Crypto trader | Blockchain dev | Miami | Making money moves 💰",
    "PhD Student in CS | Machine Learning researcher | she/her | MIT",
    "CEO & Co-founder | Serial entrepreneur | Austin TX | he/him",
    "Journalist @ Reuters | Politics & Tech | London | she/her",
    "Retired software engineer | Now traveling the world 🌍 | age 58",
    "Medical doctor | Mental health advocate | Dubai | he/him",
    "High school student | Gen Z | TikTok creator | LA | she/her",
    "Professor of Economics | University of Chicago | he/him",
    "Fitness coach | Gym rat | Dubai 🇦🇪 | Health & wellness",
    "Fashion blogger | Content creator | she/her | Paris 🇫🇷",
    "Political analyst | News junkie | Washington DC | he/him",
    "Mother of 3 | Teacher | she/her | Ohio | Books & coffee ☕",
]

FAKE_LOCATIONS = [
    "New York", "London", "San Francisco", "Dubai", "Riyadh",
    "Los Angeles", "Chicago", "Miami", "Toronto", "Sydney",
    "Berlin", "Paris", "Singapore", "Tokyo", "Cairo",
    "Austin", "Seattle", "Boston", "Mumbai", "Lagos",
]

FAKE_PLATFORMS = ["twitter", "reddit", "youtube", "telegram"]

PLATFORM_WEIGHTS = [0.45, 0.30, 0.15, 0.10]

SENTIMENT_LABELS = ["positive", "negative", "neutral"]
SENTIMENT_WEIGHTS = [0.45, 0.25, 0.30]

EMOTION_OPTIONS = [
    "excitement", "anxiety", "anger",
    "sadness", "supportive", "surprise", "neutral"
]

STANCE_OPTIONS = ["supportive", "against", "neutral"]
STANCE_WEIGHTS = [0.40, 0.30, 0.30]

AGE_GROUPS  = ["<18", "18-24", "25-34", "35-44", "45+"]
AGE_WEIGHTS = [0.05, 0.25, 0.40, 0.20, 0.10]

GENDERS  = ["male", "female", "unknown"]
GENDER_WEIGHTS = [0.45, 0.40, 0.15]

INTEREST_CLUSTERS = [
    "🖥️ Technology & AI",
    "💰 Finance & Crypto",
    "⚽ Sports & Fitness",
    "🏛️ Politics & News",
    "🎨 Arts & Creative",
    "🏥 Health & Wellness",
    "📚 Education & Research",
    "✈️ Lifestyle & Entertainment",
]


def generate_post_content(topic: str) -> str:
    """Generate a realistic fake post about a topic."""
    template = random.choice(FAKE_POST_TEMPLATES)
    hashtag  = random.choice(FAKE_HASHTAGS)
    hashtag2 = random.choice(FAKE_HASHTAGS)

    return template.format(
        topic    = topic,
        hashtag  = hashtag,
        hashtag2 = hashtag2,
    )


def generate_fake_post(
    user_ids:   list,
    hours_back: int = 168,
) -> dict:
    """Generate one fake RawPost dict."""
    topic     = random.choice(FAKE_TOPICS)
    content   = generate_post_content(topic)
    platform  = random.choices(FAKE_PLATFORMS, PLATFORM_WEIGHTS)[0]
    user_id   = random.choice(user_ids)

    # Random timestamp in past N hours
    hours_ago = random.uniform(0, hours_back)
    collected_at = datetime.utcnow() - timedelta(hours=hours_ago)

    # Random engagement
    likes    = random.randint(0, 5000)
    shares   = random.randint(0, likes // 2)
    replies  = random.randint(0, likes // 3)

    # Extract hashtags from content
    import re
    hashtags = re.findall(r"#\w+", content)
    mentions = []

    # Sometimes add a mention
    if random.random() < 0.3 and user_ids:
        mentions = [f"@user_{random.choice(user_ids)[:8]}"]

    return {
        "record_id":      str(uuid.uuid4()),
        "platform":       platform,
        "collected_at":   collected_at,
        "post_id":        str(random.randint(100000, 999999999)),
        "user_id_hashed": user_id,
        "content":        content,
        "language":       "en",
        "location_raw":   random.choice(FAKE_LOCATIONS)
                          if random.random() < 0.4 else None,
        "hashtags":       hashtags,
        "mentions":       mentions,
        "likes":          likes,
        "shares":         shares,
        "replies":        replies,
        "views":          likes * random.randint(5, 20),
        "media_type":     "text",
        "parent_post_id": None,
        "raw_metadata":   {"generated": True},
    }


def generate_fake_sentiment(post: dict) -> dict:
    """Generate fake sentiment result for a post."""
    polarity       = random.choices(SENTIMENT_LABELS,
                                    SENTIMENT_WEIGHTS)[0]
    polarity_score = (
        random.uniform(0.3, 1.0)  if polarity == "positive" else
        random.uniform(-1.0, -0.3) if polarity == "negative" else
        random.uniform(-0.2, 0.2)
    )

    primary_emotion = random.choice(EMOTION_OPTIONS)
    emotions = {e: random.random() * 0.3 for e in EMOTION_OPTIONS}
    emotions[primary_emotion] = random.uniform(0.5, 0.9)

    # Normalize emotions
    total = sum(emotions.values())
    emotions = {k: round(v/total, 4) for k, v in emotions.items()}

    is_sarcastic = random.random() < 0.10

    return {
        "record_id":          str(uuid.uuid4()),
        "post_id":            post["post_id"],
        "platform":           post["platform"],
        "polarity":           polarity,
        "polarity_score":     round(polarity_score, 4),
        "emotions":           emotions,
        "primary_emotion":    primary_emotion,
        "stance":             random.choices(STANCE_OPTIONS,
                                            STANCE_WEIGHTS)[0],
        "stance_score":       round(random.uniform(0.5, 0.95), 4),
        "is_sarcastic":       is_sarcastic,
        "sarcasm_confidence": round(random.uniform(0.7, 0.95), 4)
                              if is_sarcastic else
                              round(random.uniform(0.1, 0.4), 4),
        "analyzed_at":        post["collected_at"],
        "model_version":      "demo",
    }


def generate_fake_user(platform: str) -> dict:
    """Generate one fake user profile."""
    bio      = random.choice(FAKE_BIOS)
    location = random.choice(FAKE_LOCATIONS)

    return {
        "user_id_hashed":  str(uuid.uuid4()).replace("-", ""),
        "platform":        platform,
        "username":        f"user_{random.randint(1000, 99999)}",
        "bio":             bio,
        "location_raw":    location,
        "follower_count":  random.randint(10, 100000),
        "following_count": random.randint(10, 5000),
        "post_count":      random.randint(1, 10000),
        "verified":        random.random() < 0.05,
    }


def generate_fake_demographic(user: dict) -> dict:
    """Generate fake demographic profile for a user."""
    return {
        "record_id":              str(uuid.uuid4()),
        "user_id_hashed":         user["user_id_hashed"],
        "platform":               user["platform"],
        "age_group":              random.choices(AGE_GROUPS,
                                                AGE_WEIGHTS)[0],
        "age_confidence":         round(random.uniform(0.4, 0.9), 2),
        "gender":                 random.choices(GENDERS,
                                                GENDER_WEIGHTS)[0],
        "gender_confidence":      round(random.uniform(0.5, 0.95), 2),
        "country":                random.choice(FAKE_LOCATIONS),
        "city":                   None,
        "country_code":           random.choice([
            "US", "GB", "SA", "AE", "EG", "IN", "DE", "FR"
        ]),
        "primary_language":       random.choice([
            "english", "arabic", "spanish", "french", "hindi"
        ]),
        "interest_cluster_id":    random.randint(0, 7),
        "interest_cluster_label": random.choice(INTEREST_CLUSTERS),
        "profiled_at":            datetime.utcnow(),
    }


def generate_fake_trend(rank: int) -> dict:
    """Generate one fake trend snapshot."""
    topic = random.choice(FAKE_TOPICS)
    score = round(random.uniform(20, 100) - (rank * 3), 2)

    return {
        "record_id":          str(uuid.uuid4()),
        "rank":               rank,
        "topic":              topic,
        "keywords":           [topic] + random.sample(
            FAKE_HASHTAGS, 3
        ),
        "trend_score":        max(score, 5.0),
        "velocity_percent":   round(random.uniform(-20, 200), 2),
        "sentiment_lean":     random.choices(
            SENTIMENT_LABELS, SENTIMENT_WEIGHTS
        )[0],
        "platform_breakdown": {
            "twitter": random.randint(10, 200),
            "reddit":  random.randint(5, 100),
        },
        "is_anomaly":         random.random() < 0.15,
        "post_count":         random.randint(50, 5000),
        "snapshot_time":      datetime.utcnow() - timedelta(
            minutes=random.randint(0, 120)
        ),
    }


def generate_fake_edge(user_ids: list) -> dict:
    """Generate one fake network edge."""
    source = random.choice(user_ids)
    target = random.choice(user_ids)
    while target == source:
        target = random.choice(user_ids)

    return {
        "record_id":        str(uuid.uuid4()),
        "source_user":      source,
        "target_user":      target,
        "interaction_type": random.choice(
            ["mention", "reply", "mention"]
        ),
        "weight":           random.randint(1, 10),
        "platform":         random.choices(
            FAKE_PLATFORMS, PLATFORM_WEIGHTS
        )[0],
        "sentiment_score":  round(random.uniform(-1, 1), 4),
        "timestamp":        datetime.utcnow() - timedelta(
            hours=random.uniform(0, 168)
        ),
    }


def main(num_posts: int = 200, clear_first: bool = False):
    """
    Main generator function.

    Args:
        num_posts:   Total posts to generate
        clear_first: Delete existing data before generating
    """
    print("\n" + "="*55)
    print("  🎭 SocialPulse Demo Data Generator")
    print("="*55)

    from database.db import SessionLocal, create_all_tables
    from database.models import (
        RawPostDB, SentimentResultDB,
        DemographicProfileDB, TrendSnapshotDB,
        UserProfileDB, NetworkEdgeDB,
    )

    # Ensure tables exist
    create_all_tables()
    db = SessionLocal()

    # ── Optionally clear existing data ────────────────────────
    if clear_first:
        print("\n🗑️  Clearing existing demo data...")
        db.query(NetworkEdgeDB).delete()
        db.query(TrendSnapshotDB).delete()
        db.query(DemographicProfileDB).delete()
        db.query(SentimentResultDB).delete()
        db.query(UserProfileDB).delete()
        db.query(RawPostDB).delete()
        db.commit()
        print("✅ Cleared all data")

    # ── Generate users ─────────────────────────────────────────
    num_users = max(50, num_posts // 4)
    print(f"\n👤 Generating {num_users} fake user profiles...")

    users     = []
    user_ids  = []

    for platform in FAKE_PLATFORMS:
        for _ in range(num_users // len(FAKE_PLATFORMS)):
            user = generate_fake_user(platform)
            users.append(user)
            user_ids.append(user["user_id_hashed"])

            db_user = UserProfileDB(
                user_id_hashed  = user["user_id_hashed"],
                platform        = user["platform"],
                username        = user["username"],
                bio             = user["bio"],
                location_raw    = user["location_raw"],
                follower_count  = user["follower_count"],
                following_count = user["following_count"],
                post_count      = user["post_count"],
                verified        = user["verified"],
            )
            db.add(db_user)

    db.commit()
    print(f"✅ {len(users)} users created")

    # ── Generate posts ─────────────────────────────────────────
    print(f"\n📝 Generating {num_posts} fake posts...")

    posts = []
    for _ in range(num_posts):
        post = generate_fake_post(user_ids)
        posts.append(post)

        db_post = RawPostDB(
            record_id      = post["record_id"],
            platform       = post["platform"],
            collected_at   = post["collected_at"],
            post_id        = post["post_id"],
            user_id_hashed = post["user_id_hashed"],
            content        = post["content"],
            language       = post["language"],
            location_raw   = post["location_raw"],
            hashtags       = post["hashtags"],
            mentions       = post["mentions"],
            likes          = post["likes"],
            shares         = post["shares"],
            replies        = post["replies"],
            views          = post["views"],
            media_type     = post["media_type"],
        )
        db.add(db_post)

    db.commit()
    print(f"✅ {len(posts)} posts created")

    # ── Generate sentiment results ─────────────────────────────
    print(f"\n💬 Generating sentiment analysis results...")

    for post in posts:
        sentiment = generate_fake_sentiment(post)
        db_sent = SentimentResultDB(
            record_id          = sentiment["record_id"],
            post_id            = sentiment["post_id"],
            platform           = sentiment["platform"],
            polarity           = sentiment["polarity"],
            polarity_score     = sentiment["polarity_score"],
            emotions           = sentiment["emotions"],
            primary_emotion    = sentiment["primary_emotion"],
            stance             = sentiment["stance"],
            stance_score       = sentiment["stance_score"],
            is_sarcastic       = sentiment["is_sarcastic"],
            sarcasm_confidence = sentiment["sarcasm_confidence"],
            analyzed_at        = sentiment["analyzed_at"],
            model_version      = sentiment["model_version"],
        )
        db.add(db_sent)

    db.commit()
    print(f"✅ {len(posts)} sentiment results created")

    # ── Generate demographic profiles ─────────────────────────
    print(f"\n👥 Generating demographic profiles...")

    for user in users:
        demo = generate_fake_demographic(user)
        db_demo = DemographicProfileDB(
            record_id              = demo["record_id"],
            user_id_hashed         = demo["user_id_hashed"],
            platform               = demo["platform"],
            age_group              = demo["age_group"],
            age_confidence         = demo["age_confidence"],
            gender                 = demo["gender"],
            gender_confidence      = demo["gender_confidence"],
            country                = demo["country"],
            city                   = demo["city"],
            country_code           = demo["country_code"],
            primary_language       = demo["primary_language"],
            interest_cluster_id    = demo["interest_cluster_id"],
            interest_cluster_label = demo["interest_cluster_label"],
            profiled_at            = demo["profiled_at"],
        )
        db.add(db_demo)

    db.commit()
    print(f"✅ {len(users)} demographic profiles created")

    # ── Generate trend snapshots ───────────────────────────────
    print(f"\n📈 Generating trend snapshots...")

    for rank in range(1, 21):
        trend    = generate_fake_trend(rank)
        db_trend = TrendSnapshotDB(
            record_id          = trend["record_id"],
            rank               = trend["rank"],
            topic              = trend["topic"],
            keywords           = trend["keywords"],
            trend_score        = trend["trend_score"],
            velocity_percent   = trend["velocity_percent"],
            sentiment_lean     = trend["sentiment_lean"],
            platform_breakdown = trend["platform_breakdown"],
            is_anomaly         = trend["is_anomaly"],
            post_count         = trend["post_count"],
            snapshot_time      = trend["snapshot_time"],
        )
        db.add(db_trend)

    db.commit()
    print(f"✅ 20 trend snapshots created")

    # ── Generate network edges ─────────────────────────────────
    num_edges = min(num_posts * 2, 500)
    print(f"\n🕸️  Generating {num_edges} network edges...")

    for _ in range(num_edges):
        edge = generate_fake_edge(user_ids)
        db_edge = NetworkEdgeDB(
            record_id        = edge["record_id"],
            source_user      = edge["source_user"],
            target_user      = edge["target_user"],
            interaction_type = edge["interaction_type"],
            weight           = edge["weight"],
            platform         = edge["platform"],
            sentiment_score  = edge["sentiment_score"],
            timestamp        = edge["timestamp"],
        )
        db.add(db_edge)

    db.commit()
    db.close()

    print(f"✅ {num_edges} network edges created")

    # ── Summary ────────────────────────────────────────────────
    print("\n" + "="*55)
    print("  ✅ Demo Data Generation Complete!")
    print("="*55)
    print(f"""
  📊 Generated:
    👤 Users:        {len(users)}
    📝 Posts:        {len(posts)}
    💬 Sentiment:    {len(posts)} results
    👥 Demographics: {len(users)} profiles
    📈 Trends:       20 snapshots
    🕸️  Edges:        {num_edges} connections

  🚀 Now start the backend:
     python run.py

  🌐 Then open the dashboard:
     http://127.0.0.1:8000/docs
""")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate demo data for SocialPulse"
    )
    parser.add_argument(
        "--posts",
        type=int,
        default=200,
        help="Number of posts to generate (default: 200)"
    )
    parser.add_argument(
        "--clear",
        action="store_true",
        help="Clear existing data before generating"
    )
    args = parser.parse_args()
    main(num_posts=args.posts, clear_first=args.clear)
