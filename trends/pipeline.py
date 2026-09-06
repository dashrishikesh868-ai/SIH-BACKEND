"""
trends/pipeline.py
--------------------
Main trends detection orchestrator.
Combines keyword extraction, scoring, topic modeling,
and anomaly detection into one clean pipeline.

HOW TREND DETECTION WORKS (for beginners)
=========================================

WHAT IS TREND DETECTION?
  A "trend" is a topic that is growing in popularity
  faster than normal — more people are talking about it.

  Examples:
    → A hashtag appearing 10x more than yesterday
    → A news topic suddenly dominating conversations
    → A keyword spiking after a real-world event

HOW WE DETECT TRENDS (step by step):

STEP 1: Extract Keywords
  → Find all hashtags in posts (#AI, #News)
  → Use YAKE algorithm to find important phrases
    ("artificial intelligence", "climate policy")
  → Count frequency per time window (1h, 6h, 24h)

STEP 2: Compute Velocity
  → velocity = (current_count - previous_count) / previous_count
  → velocity = 200% means 3x more mentions than before
  → Negative velocity = topic is dying

STEP 3: Score Trends
  → trend_score = frequency × velocity × engagement_weight
  → Apply EWMA (time decay) so older data matters less
  → Rank all keywords by trend_score

STEP 4: Detect Anomalies
  → Flag any keyword with abnormally sudden spike
  → Uses IsolationForest from scikit-learn

STEP 5: Save to DB + Return
  → Store top-N trends in TrendSnapshotDB
  → Return ranked trend list for dashboard

FLOW:
  Collected Posts
      │
      ▼
  [1] KeywordExtractor   → find hashtags + key phrases
      │
      ▼
  [2] TrendScorer        → velocity + EWMA score + ranking
      │
      ▼
  [3] TopicModeler       → group keywords into topics
      │
      ▼
  [4] AnomalyDetector    → flag sudden spikes
      │
      ▼
  [5] Save + Return      → TrendSnapshotDB + API response
"""

from datetime import datetime, timedelta
from typing import List, Optional, Dict
from loguru import logger

from shared.schemas import RawPost
from trends.keyword_extractor import keyword_extractor, ExtractedKeyword
from trends.trend_scorer      import trend_scorer, ScoredTrend
from trends.topic_modeler     import topic_modeler
from trends.anomaly_detector  import anomaly_detector


class TrendsPipeline:
    """
    End-to-end trend detection pipeline.

    Usage:
        pipeline = TrendsPipeline()

        # Detect trends from posts
        report = pipeline.detect_trends(posts, platform="twitter")

        # Detect from database
        report = pipeline.detect_from_db(days_back=7)
    """

    def __init__(self):
        logger.info("✅ TrendsPipeline initialized")

    def detect_trends(
        self,
        posts:    List[RawPost],
        platform: Optional[str] = None,
        top_n:    int = 20,
        save_to_db: bool = True,
    ) -> dict:
        """
        Runs full trend detection on a list of posts.

        Args:
            posts:      List of RawPost objects
            platform:   Platform label for metadata
            top_n:      Max trends to return
            save_to_db: Save results to TrendSnapshotDB

        Returns:
            dict with:
              trends:    List of ranked trends
              topics:    Topic cluster breakdown
              anomalies: Detected anomalies
              summary:   Statistics summary
        """
        if not posts:
            return self._empty_report(platform)

        logger.info(
            f"Detecting trends from {len(posts)} posts "
            f"[platform={platform or 'all'}]"
        )

        # ── STEP 1: Extract keywords ───────────────────────────
        keywords = keyword_extractor.extract_from_posts(
            posts, top_n=top_n * 2
        )

        if not keywords:
            logger.warning("No keywords extracted from posts")
            return self._empty_report(platform)

        # ── STEP 2: Compute velocity for each keyword ──────────
        # Split posts into two halves to compare frequency
        half = len(posts) // 2
        recent_posts = posts[:half] if half else posts
        older_posts  = posts[half:] if half else []

        recent_keywords = keyword_extractor.extract_from_posts(
            recent_posts, top_n=top_n * 2, use_yake=False
        )
        older_keywords = keyword_extractor.extract_from_posts(
            older_posts,  top_n=top_n * 2, use_yake=False
        )

        recent_freq = {kw.text: kw.frequency for kw in recent_keywords}
        older_freq  = {kw.text: kw.frequency for kw in older_keywords}

        velocity_map: Dict[str, float] = {}
        for kw in keywords:
            current  = recent_freq.get(kw.text, 0)
            previous = older_freq.get(kw.text, 0)
            velocity = keyword_extractor.compute_velocity(
                kw.text, current, previous
            )
            velocity_map[kw.text] = velocity

        # ── STEP 3: Score and rank trends ──────────────────────
        scored_trends = trend_scorer.score_and_rank(
            keywords     = keywords,
            velocity_map = velocity_map,
            top_n        = top_n,
        )

        # ── STEP 4: Group into topics ──────────────────────────
        topic_clusters = topic_modeler.cluster_trends(scored_trends)

        # ── STEP 5: Detect anomalies ──────────────────────────
        keyword_data_for_anomaly = [
            {
                "keyword":       kw.text,
                "frequency":     kw.frequency,
                "prev_frequency":older_freq.get(kw.text, 0),
                "velocity":      velocity_map.get(kw.text, 0.0),
            }
            for kw in keywords
        ]

        anomalies = anomaly_detector.detect(keyword_data_for_anomaly)

        # Mark anomalous trends
        anomaly_keywords = {a.keyword for a in anomalies}
        for trend in scored_trends:
            if trend.topic in anomaly_keywords:
                trend.is_anomaly = True

        # ── STEP 6: Save to DB ────────────────────────────────
        if save_to_db and scored_trends:
            self._save_trends_to_db(scored_trends, platform)

        # ── Build result ──────────────────────────────────────
        return {
            "platform": platform or "all",
            "trends":   [self._trend_to_dict(t) for t in scored_trends],
            "topics":   [
                {
                    "topic_id":   tc.topic_id,
                    "label":      tc.label,
                    "keywords":   tc.keywords[:10],
                    "post_count": tc.post_count,
                    "trend_score":tc.trend_score,
                }
                for tc in topic_clusters
            ],
            "anomalies": [
                {
                    "keyword":        a.keyword,
                    "severity":       a.severity,
                    "severity_label": a.severity_label,
                    "velocity":       a.velocity,
                    "observed_value": a.observed_value,
                    "expected_value": a.expected_value,
                    "detected_at":    a.detected_at,
                }
                for a in anomalies
            ],
            "summary": {
                "total_keywords_analyzed": len(keywords),
                "total_trends_found":     len(scored_trends),
                "total_topics":           len(topic_clusters),
                "total_anomalies":        len(anomalies),
                "top_trend":   scored_trends[0].topic
                               if scored_trends else None,
                "top_velocity":max(
                    velocity_map.values(), default=0.0
                ),
            },
            "analyzed_at": datetime.utcnow().isoformat(),
        }

    def detect_from_db(
        self,
        platform:  Optional[str] = None,
        days_back: int = 1,
        limit:     int = 3000,
        top_n:     int = 20,
        save_to_db:bool = True,
    ) -> dict:
        """
        Fetches posts from DB and runs trend detection.

        Args:
            platform:  Filter by platform
            days_back: How many days of posts to analyze
            limit:     Max posts to load
            top_n:     Max trends to return
            save_to_db:Save trends to DB

        Returns:
            Trend detection report dict
        """
        try:
            from database.db import SessionLocal
            from database.models import RawPostDB

            db    = SessionLocal()
            since = datetime.utcnow() - timedelta(days=days_back)

            query = db.query(RawPostDB).filter(
                RawPostDB.collected_at >= since
            )

            if platform:
                query = query.filter(
                    RawPostDB.platform == platform
                )

            db_posts = query.order_by(
                RawPostDB.collected_at.desc()
            ).limit(limit).all()

            db.close()

            logger.info(
                f"Loaded {len(db_posts)} posts for trend detection"
            )

            # Convert to RawPost objects
            raw_posts = []
            for p in db_posts:
                try:
                    raw_posts.append(RawPost(
                        record_id      = p.record_id,
                        platform       = p.platform,
                        collected_at   = p.collected_at,
                        post_id        = p.post_id,
                        user_id_hashed = p.user_id_hashed,
                        content        = p.content or "",
                        hashtags       = p.hashtags or [],
                        mentions       = p.mentions or [],
                        language       = p.language,
                    ))
                except Exception:
                    pass

            return self.detect_trends(
                raw_posts, platform, top_n, save_to_db
            )

        except Exception as e:
            logger.error(f"detect_from_db failed: {e}")
            return self._empty_report(platform)

    def _trend_to_dict(self, trend: ScoredTrend) -> dict:
        """Converts ScoredTrend to JSON-serializable dict."""
        return {
            "rank":             trend.rank,
            "topic":            trend.topic,
            "keywords":         trend.keywords,
            "trend_score":      trend.trend_score,
            "velocity_percent": trend.velocity_percent,
            "sentiment_lean":   trend.sentiment_lean,
            "platform_breakdown": trend.platform_breakdown,
            "first_seen":       trend.first_seen.isoformat()
                                if trend.first_seen else None,
            "peak_at":          trend.peak_at.isoformat()
                                if trend.peak_at else None,
            "is_anomaly":       trend.is_anomaly,
            "post_count":       trend.post_count,
        }

    def _save_trends_to_db(
        self,
        trends:   List[ScoredTrend],
        platform: Optional[str],
    ) -> int:
        """Saves top trends to TrendSnapshotDB."""
        try:
            from database.db import SessionLocal
            from database.models import TrendSnapshotDB
            from shared.security import generate_record_id

            db    = SessionLocal()
            saved = 0

            for trend in trends[:20]:  # Save top 20
                snapshot = TrendSnapshotDB(
                    record_id        = generate_record_id(),
                    rank             = trend.rank,
                    topic            = trend.topic,
                    keywords         = trend.keywords,
                    trend_score      = trend.trend_score,
                    velocity_percent = trend.velocity_percent,
                    sentiment_lean   = trend.sentiment_lean,
                    platform_breakdown = trend.platform_breakdown,
                    first_seen       = trend.first_seen,
                    peak_at          = trend.peak_at,
                    is_anomaly       = trend.is_anomaly,
                    post_count       = trend.post_count,
                    snapshot_time    = datetime.utcnow(),
                )
                db.add(snapshot)
                saved += 1

            db.commit()
            db.close()
            logger.info(f"Saved {saved} trend snapshots to DB")
            return saved

        except Exception as e:
            logger.error(f"_save_trends_to_db failed: {e}")
            return 0

    def _empty_report(self, platform: Optional[str]) -> dict:
        """Returns empty report when no data available."""
        return {
            "platform":  platform or "all",
            "trends":    [],
            "topics":    [],
            "anomalies": [],
            "summary": {
                "total_keywords_analyzed": 0,
                "total_trends_found":      0,
                "note": "No posts found. Collect data first.",
            },
            "analyzed_at": datetime.utcnow().isoformat(),
        }


# Module-level singleton
trends_pipeline = TrendsPipeline()
