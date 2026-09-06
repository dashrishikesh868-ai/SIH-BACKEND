"""
trends/pipeline.py
-------------------
Main trends detection orchestrator.
Combines keyword extraction, window management,
topic modeling, scoring, and anomaly detection
into one clean end-to-end pipeline.

Incoming Posts (from database or live collection)
        │
        ▼
[1] KeywordExtractor
    → Pulls keywords from each post using YAKE algorithm
    → Tracks hashtag frequencies over time
    → Measures keyword "velocity" (how fast it's rising)
        │
        ▼
[2] WindowManager
    → Keeps rolling counts of keywords in 1h / 6h / 24h windows
    → Stored in MEMORY (Python dict) — fast, no DB needed
    → Old entries automatically expire outside the window
        │
        ▼
[3] TopicModeler
    → Groups posts into topic clusters using BERTopic
    → Each cluster = a topic like "AI Policy" or "Football"
    → Assigns human-readable labels to each cluster
        │
        ▼
[4] TrendScorer
    → Scores each keyword/topic using:
        score = frequency × velocity × engagement / time_decay
    → Uses EWMA (Exponentially Weighted Moving Average)
      to smooth out noise
    → Ranks all topics from #1 (hottest) downward
        │
        ▼
[5] AnomalyDetector
    → Looks for sudden spikes beyond normal patterns
    → Uses Prophet (time series) or simple Z-score method
    → Flags keywords that are "exploding" unexpectedly
        │
        ▼
[6] TrendSnapshot
    → Saves top N trends to SQLite with timestamp
    → Powers the trends dashboard charts
"""

from datetime import datetime, timedelta, timezone
from typing import List, Optional, Dict
from loguru import logger

from shared.schemas import RawPost, RankedTrend
from trends.window_manager           import window_manager
from trends.models.keyword_extractor import keyword_extractor
from trends.models.topic_modeler     import topic_modeler, TopicResult
from trends.models.trend_scorer      import (
    trend_scorer, TrendCandidate
)
from trends.models.anomaly_detector  import (
    anomaly_detector, AnomalyPoint
)


class TrendsPipeline:
    """
    End-to-end trend detection pipeline.

    Usage:
        pipeline = TrendsPipeline()

        # Process a batch of collected posts
        report = pipeline.process_posts(posts)
        print(report["top_trends"])

        # Get current top trends from window
        trends = pipeline.get_current_trends(top_n=10)
    """

    def __init__(self):
        """No models to load at init — all lazy loaded."""
        logger.info("✅ TrendsPipeline initialized")

    def process_posts(
        self,
        posts:       List[RawPost],
        save_to_db:  bool = True,
        run_topics:  bool = True,
    ) -> dict:
        """
        Main processing function.
        Takes a list of raw posts and runs full trend detection.

        Args:
            posts:      List of RawPost objects to process
            save_to_db: Whether to save trend snapshots to SQLite
            run_topics: Whether to run BERTopic (slower)

        Returns:
            dict with:
              top_trends:   List of ranked trend dicts
              topics:       List of discovered topic clusters
              anomalies:    List of detected anomaly dicts
              window_stats: Statistics about the window manager
              processed_at: Timestamp

        Example:
            report = pipeline.process_posts(recent_posts)
            for trend in report["top_trends"]:
                print(f"#{trend['rank']}: {trend['topic']} "
                      f"(score={trend['trend_score']})")
        """
        if not posts:
            logger.warning("process_posts called with empty list")
            return self._empty_report()

        logger.info(
            f"🔍 Processing {len(posts)} posts for trends..."
        )

        # ── STEP 1: Extract keywords + update window ──────────
        logger.debug("Step 1: Extracting keywords...")

        for post in posts:
            # Extract keywords from post content
            extracted_keywords = keyword_extractor.extract(
                post.content, top_n=8
            )

            # Update the window manager with all keywords
            window_manager.add_events_from_post(
                keywords  = extracted_keywords,
                hashtags  = post.hashtags or [],
                platform  = post.platform,
                likes     = post.engagement.likes    if post.engagement else 0,
                shares    = post.engagement.shares   if post.engagement else 0,
                replies   = post.engagement.replies  if post.engagement else 0,
            )

        # ── STEP 2: Get top keywords from window ──────────────
        logger.debug("Step 2: Getting top keywords from window...")

        top_keywords = window_manager.get_top_keywords(
            top_n        = 50,
            window_hours = 1,
            min_count    = 2,
        )

        # ── STEP 3: Topic modeling (optional, slower) ─────────
        topics = []
        if run_topics and len(posts) >= 10:
            logger.debug("Step 3: Running topic modeling...")
            try:
                texts    = [p.content for p in posts]
                post_ids = [p.post_id  for p in posts]
                topics   = topic_modeler.fit_and_discover(
                    texts, post_ids
                )
            except Exception as e:
                logger.warning(f"Topic modeling failed: {e}")

        # ── STEP 4: Build TrendCandidates ─────────────────────
        logger.debug("Step 4: Building trend candidates...")

        candidates = [
            TrendCandidate(
                keyword            = kw["keyword"],
                count              = kw["count"],
                velocity           = kw["velocity"],
                engagement_sum     = kw["engagement_sum"],
                platform_breakdown = kw.get("platform_breakdown", {}),
                first_seen         = kw.get("first_seen"),
                is_hashtag         = kw["keyword"].startswith("#"),
            )
            for kw in top_keywords
        ]

        # ── STEP 5: Score and rank candidates ─────────────────
        logger.debug("Step 5: Scoring and ranking...")

        # Build sentiment map from recent sentiment data
        sentiment_map = self._get_sentiment_map(
            [kw["keyword"] for kw in top_keywords]
        )

        # Check anomalies
        keyword_counts = {
            kw["keyword"]: kw["count"] for kw in top_keywords
        }
        anomalies = anomaly_detector.check_multiple_keywords(
            keyword_counts
        )
        anomaly_set = {a.keyword for a in anomalies}

        # Rank trends
        ranked_trends = trend_scorer.rank_candidates(
            candidates   = candidates,
            top_n        = 20,
            sentiment_map= sentiment_map,
            anomaly_set  = anomaly_set,
        )

        # ── STEP 6: Save to SQLite ────────────────────────────
        if save_to_db and ranked_trends:
            logger.debug("Step 6: Saving trend snapshot...")
            self._save_trend_snapshot(ranked_trends)

        # ── STEP 7: Build report ──────────────────────────────
        report = {
            "top_trends":   [self._trend_to_dict(t) for t in ranked_trends],
            "topics":       topic_modeler.get_topics_summary(),
            "anomalies":    [self._anomaly_to_dict(a) for a in anomalies],
            "window_stats": window_manager.get_window_stats(),
            "posts_processed": len(posts),
            "processed_at":    datetime.now(timezone.utc).isoformat(),
        }

        logger.success(
            f"✅ Trends processing complete: "
            f"{len(ranked_trends)} trends ranked, "
            f"{len(anomalies)} anomalies detected"
        )

        return report

    def get_current_trends(
        self,
        top_n:        int           = 20,
        window_hours: int           = 1,
        platform:     Optional[str] = None,
    ) -> List[dict]:
        """
        Returns current top trends from the window manager.
        FAST — reads from memory, no AI processing needed.

        Args:
            top_n:        How many trends to return
            window_hours: Which time window to look at (1, 6, or 24)
            platform:     Filter by platform (not implemented yet)

        Returns:
            List of trend dicts sorted by trend score

        Example:
            trends = pipeline.get_current_trends(top_n=10)
            for t in trends:
                print(f"{t['keyword']}: {t['count']} mentions, "
                      f"{t['velocity_pct']}% velocity")
        """
        keywords = window_manager.get_top_keywords(
            top_n        = top_n,
            window_hours = window_hours,
            min_count    = 2,
        )

        # Also try to get from database for persistence
        if not keywords:
            return self._get_trends_from_db(top_n)

        # Score and build trend dicts
        candidates = [
            TrendCandidate(
                keyword            = kw["keyword"],
                count              = kw["count"],
                velocity           = kw["velocity"],
                engagement_sum     = kw["engagement_sum"],
                platform_breakdown = kw.get("platform_breakdown", {}),
                first_seen         = kw.get("first_seen"),
                is_hashtag         = kw["keyword"].startswith("#"),
            )
            for kw in keywords
        ]

        ranked = trend_scorer.rank_candidates(
            candidates = candidates,
            top_n      = top_n,
        )

        return [self._trend_to_dict(t) for t in ranked]

    def process_new_posts_from_db(
        self,
        limit: int = 200,
    ) -> dict:
        """
        Fetches recent unprocessed posts from SQLite
        and runs trend detection on them.

        Called by the scheduler every 15 minutes.

        Args:
            limit: Max posts to process in one call

        Returns:
            Trend report dict
        """
        try:
            from database.db import SessionLocal
            from database.models import RawPostDB
            from shared.schemas import (
                RawPost, EngagementMetrics
            )

            db = SessionLocal()

            # Get recent posts (last 2 hours)
            since = datetime.now(timezone.utc) - timedelta(hours=2)

            db_posts = db.query(RawPostDB).filter(
                RawPostDB.collected_at >= since
            ).order_by(
                RawPostDB.collected_at.desc()
            ).limit(limit).all()

            db.close()

            if not db_posts:
                logger.info(
                    "No recent posts found for trend processing"
                )
                return self._empty_report()

            # Convert to RawPost schemas
            raw_posts = []
            for p in db_posts:
                try:
                    post = RawPost(
                        record_id      = p.record_id,
                        platform       = p.platform,
                        collected_at   = p.collected_at,
                        post_id        = p.post_id,
                        user_id_hashed = p.user_id_hashed,
                        content        = p.content,
                        language       = p.language,
                        hashtags       = p.hashtags or [],
                        mentions       = [],
                        engagement     = EngagementMetrics(
                            likes   = p.likes   or 0,
                            shares  = p.shares  or 0,
                            replies = p.replies or 0,
                        ),
                    )
                    raw_posts.append(post)
                except Exception:
                    continue

            logger.info(
                f"Processing {len(raw_posts)} posts "
                f"for trend detection..."
            )

            return self.process_posts(raw_posts, save_to_db=True)

        except Exception as e:
            logger.error(
                f"process_new_posts_from_db failed: {e}"
            )
            return self._empty_report()

    def _get_sentiment_map(
        self, keywords: List[str]
    ) -> Dict[str, str]:
        """
        Looks up the dominant sentiment associated with each keyword
        by checking the sentiment results database.

        Returns dict of keyword → sentiment_lean
        """
        sentiment_map = {}

        try:
            from database.db import SessionLocal
            from database.models import SentimentResultDB, RawPostDB
            from sqlalchemy import func

            db = SessionLocal()

            for keyword in keywords[:20]:  # Limit to top 20
                # Find posts containing this keyword
                posts_with_kw = db.query(
                    SentimentResultDB.polarity
                ).join(
                    RawPostDB,
                    SentimentResultDB.post_id == RawPostDB.post_id
                ).filter(
                    RawPostDB.content.like(f"%{keyword}%")
                ).limit(20).all()

                if not posts_with_kw:
                    continue

                polarities = [row[0] for row in posts_with_kw]

                pos = polarities.count("positive")
                neg = polarities.count("negative")
                neu = polarities.count("neutral")
                total = pos + neg + neu

                if total == 0:
                    continue

                if pos / total > 0.5:
                    sentiment_map[keyword] = "positive"
                elif neg / total > 0.5:
                    sentiment_map[keyword] = "negative"
                else:
                    sentiment_map[keyword] = "neutral"

            db.close()

        except Exception as e:
            logger.debug(f"Could not build sentiment map: {e}")

        return sentiment_map

    def _save_trend_snapshot(
        self, ranked_trends: list
    ) -> None:
        """Saves top trends to SQLite for historical tracking."""
        try:
            from database.db import SessionLocal
            from database.models import TrendSnapshotDB

            db = SessionLocal()

            for trend in ranked_trends:
                snapshot = TrendSnapshotDB(
                    rank               = trend.rank,
                    topic              = trend.topic,
                    keywords           = trend.keywords,
                    trend_score        = trend.trend_score,
                    velocity_percent   = trend.velocity_percent,
                    sentiment_lean     = trend.sentiment_lean,
                    platform_breakdown = trend.platform_breakdown,
                    first_seen         = trend.first_seen,
                    peak_at            = trend.peak_at,
                    is_anomaly         = trend.is_anomaly,
                    post_count         = trend.post_count,
                    snapshot_time      = datetime.now(timezone.utc),
                )
                db.add(snapshot)

            db.commit()
            logger.debug(
                f"Saved {len(ranked_trends)} trends to DB"
            )

        except Exception as e:
            logger.error(f"Failed to save trend snapshot: {e}")
        finally:
            db.close()

    def _get_trends_from_db(
        self, limit: int = 20
    ) -> List[dict]:
        """
        Fallback: fetches most recent trends from SQLite
        when window manager has no data.
        """
        try:
            from database.db import SessionLocal
            from database.models import TrendSnapshotDB

            db = SessionLocal()

            # Get trends from last 24 hours
            since = datetime.now(timezone.utc) - timedelta(hours=24)

            trends = db.query(TrendSnapshotDB).filter(
                TrendSnapshotDB.snapshot_time >= since
            ).order_by(
                TrendSnapshotDB.trend_score.desc()
            ).limit(limit).all()

            db.close()

            return [
                {
                    "rank":               t.rank,
                    "topic":              t.topic,
                    "keywords":           t.keywords or [],
                    "trend_score":        t.trend_score,
                    "velocity_percent":   t.velocity_percent or 0,
                    "sentiment_lean":     t.sentiment_lean or "neutral",
                    "platform_breakdown": t.platform_breakdown or {},
                    "first_seen":         t.first_seen.isoformat()
                                          if t.first_seen else None,
                    "is_anomaly":         t.is_anomaly or False,
                    "post_count":         t.post_count or 0,
                    "snapshot_time":      t.snapshot_time.isoformat()
                                          if t.snapshot_time else None,
                }
                for t in trends
            ]

        except Exception as e:
            logger.error(f"_get_trends_from_db failed: {e}")
            return []

    def _trend_to_dict(self, trend) -> dict:
        """Converts RankedTrendOutput to serializable dict."""
        return {
            "rank":               trend.rank,
            "topic":              trend.topic,
            "keywords":           trend.keywords,
            "trend_score":        trend.trend_score,
            "velocity_percent":   trend.velocity_percent,
            "sentiment_lean":     trend.sentiment_lean,
            "platform_breakdown": trend.platform_breakdown,
            "first_seen":         trend.first_seen.isoformat()
                                  if trend.first_seen else None,
            "peak_at":            trend.peak_at.isoformat()
                                  if trend.peak_at else None,
            "is_anomaly":         trend.is_anomaly,
            "post_count":         trend.post_count,
            "snapshot_time":      datetime.now(timezone.utc).isoformat(),
        }

    def _anomaly_to_dict(self, anomaly: AnomalyPoint) -> dict:
        """Converts AnomalyPoint to serializable dict."""
        return {
            "keyword":        anomaly.keyword,
            "timestamp":      anomaly.timestamp.isoformat(),
            "observed_value": anomaly.observed_value,
            "expected_value": anomaly.expected_value,
            "severity":       anomaly.severity,
            "severity_label": anomaly.severity_label,
            "method":         anomaly.method,
        }

    def _empty_report(self) -> dict:
        """Returns an empty report structure."""
        return {
            "top_trends":      [],
            "topics":          [],
            "anomalies":       [],
            "window_stats":    window_manager.get_window_stats(),
            "posts_processed": 0,
            "processed_at":    datetime.now(timezone.utc).isoformat(),
        }


# Module-level singleton
trends_pipeline = TrendsPipeline()
