"""
trends/aggregator.py
----------------------
Queries the database to produce chart-ready trend data.

All methods return clean data that the frontend charts
can use directly without further processing.
"""

from datetime import datetime, timedelta, timezone
from typing import List, Optional, Dict, Any
from loguru import logger
from trends.window_manager import window_manager


class TrendsAggregator:
    """
    Queries SQLite for trend data to power dashboard charts.

    Usage:
        agg = TrendsAggregator()
        trends = agg.get_current_trends(top_n=10)
        history = agg.get_trend_history("bitcoin", hours_back=24)
    """

    def get_current_trends(
        self,
        top_n:        int           = 20,
        platform:     Optional[str] = None,
        hours_back:   int           = 24,
        include_anomalies_only: bool = False,
    ) -> List[dict]:
        """
        Returns the top trending topics from the database.

        Args:
            top_n:       How many trends to return
            platform:    Filter by platform
            hours_back:  How recent the snapshot should be
            include_anomalies_only: Only return anomalous trends

        Returns:
            List of trend dicts sorted by trend_score desc
        """
        db = None
        try:
            from database.db import SessionLocal
            from database.models import TrendSnapshotDB

            db = SessionLocal()
            since = datetime.now(timezone.utc) - timedelta(hours=hours_back)

            query = db.query(TrendSnapshotDB).filter(
                TrendSnapshotDB.snapshot_time >= since
            )

            if include_anomalies_only:
                query = query.filter(
                    TrendSnapshotDB.is_anomaly == True
                )

            trends = query.order_by(
                TrendSnapshotDB.trend_score.desc()
            ).limit(top_n).all()

            results = []
            seen_topics = set()

            for t in trends:
                # Deduplicate same topic from multiple snapshots
                if t.topic in seen_topics:
                    continue
                seen_topics.add(t.topic)

                results.append({
                    "rank":             t.rank,
                    "topic":            t.topic,
                    "keywords":         t.keywords or [],
                    "trend_score":      round(t.trend_score, 2),
                    "velocity_percent": round(
                        t.velocity_percent or 0, 2
                    ),
                    "sentiment_lean":   t.sentiment_lean or "neutral",
                    "platform_breakdown": t.platform_breakdown or {},
                    "first_seen":       t.first_seen.isoformat()
                                        if t.first_seen else None,
                    "is_anomaly":       t.is_anomaly or False,
                    "post_count":       t.post_count or 0,
                    "snapshot_time":    t.snapshot_time.isoformat()
                                        if t.snapshot_time else None,
                })

            # Re-assign ranks after deduplication
            for i, result in enumerate(results, 1):
                result["rank"] = i

            return results

        except Exception as e:
            logger.error(f"get_current_trends failed: {e}")
            return []
        finally:
            if db:
                db.close()

    def get_trend_history(
        self,
        topic:      str,
        hours_back: int = 24,
    ) -> List[dict]:
        """
        Returns the historical trend score for a specific topic.
        Used to draw a line chart of how a topic's popularity changed.

        Args:
            topic:      The topic/keyword to look up
            hours_back: How far back to look

        Returns:
            List of {snapshot_time, trend_score, velocity_percent}
            sorted by time ascending

        Example:
            history = agg.get_trend_history("bitcoin", hours_back=48)
            # Returns hourly data points showing bitcoin's trend
        """
        db = None
        try:
            from database.db import SessionLocal
            from database.models import TrendSnapshotDB

            db = SessionLocal()
            since = datetime.now(timezone.utc) - timedelta(hours=hours_back)

            snapshots = db.query(TrendSnapshotDB).filter(
                TrendSnapshotDB.topic.like(f"%{topic}%"),
                TrendSnapshotDB.snapshot_time >= since,
            ).order_by(
                TrendSnapshotDB.snapshot_time.asc()
            ).all()

            return [
                {
                    "snapshot_time":  s.snapshot_time.isoformat(),
                    "trend_score":    round(s.trend_score, 2),
                    "velocity_percent": round(
                        s.velocity_percent or 0, 2
                    ),
                    "post_count":     s.post_count or 0,
                    "is_anomaly":     s.is_anomaly or False,
                }
                for s in snapshots
            ]

        except Exception as e:
            logger.error(f"get_trend_history failed: {e}")
            return []
        finally:
            if db:
                db.close()

    def get_anomalies(
        self,
        hours_back: int = 24,
        platform:   Optional[str] = None,
    ) -> List[dict]:
        """
        Returns all detected anomalies from the database.

        Args:
            hours_back: How far back to look
            platform:   Filter by platform

        Returns:
            List of anomaly dicts sorted by severity
        """
        db = None
        try:
            from database.db import SessionLocal
            from database.models import TrendSnapshotDB

            db = SessionLocal()
            since = datetime.now(timezone.utc) - timedelta(hours=hours_back)

            anomalies = db.query(TrendSnapshotDB).filter(
                TrendSnapshotDB.is_anomaly == True,
                TrendSnapshotDB.snapshot_time >= since,
            ).order_by(
                TrendSnapshotDB.trend_score.desc()
            ).limit(50).all()

            return [
                {
                    "topic":           a.topic,
                    "trend_score":     round(a.trend_score, 2),
                    "velocity_percent":round(
                        a.velocity_percent or 0, 2
                    ),
                    "detected_at":     a.snapshot_time.isoformat()
                                       if a.snapshot_time else None,
                    "post_count":      a.post_count or 0,
                }
                for a in anomalies
            ]

        except Exception as e:
            logger.error(f"get_anomalies failed: {e}")
            return []
        finally:
            if db:
                db.close()

    def get_keyword_velocity(
        self,
        keyword: str,
    ) -> dict:
        """
        Returns velocity (growth rate) for a specific keyword.
        Checks the live WindowManager for real-time data.

        Args:
            keyword: The keyword to check

        Returns:
            dict with velocity data and trend direction
        """
        velocity     = window_manager.get_velocity(keyword)
        count_1h     = window_manager.get_count(keyword, 1)
        count_6h     = window_manager.get_count(keyword, 6)
        count_24h    = window_manager.get_count(keyword, 24)
        engagement   = window_manager.get_engagement_sum(keyword, 1)

        # Determine trend direction
        if velocity > 0.5:
            direction = "rising_fast"
            emoji     = "🚀"
        elif velocity > 0.1:
            direction = "rising"
            emoji     = "📈"
        elif velocity > -0.1:
            direction = "stable"
            emoji     = "➡️"
        elif velocity > -0.5:
            direction = "falling"
            emoji     = "📉"
        else:
            direction = "falling_fast"
            emoji     = "⬇️"

        return {
            "keyword":          keyword,
            "velocity":         round(velocity, 4),
            "velocity_percent": round(velocity * 100, 2),
            "direction":        direction,
            "emoji":            emoji,
            "count_1h":         count_1h,
            "count_6h":         count_6h,
            "count_24h":        count_24h,
            "engagement_sum":   round(engagement, 2),
        }

    def get_platform_trends(
        self,
        top_n:      int = 10,
        hours_back: int = 24,
    ) -> Dict[str, List[dict]]:
        """
        Returns top trends broken down by platform.

        Returns:
            Dict of platform → list of top trends

        Example:
            result = agg.get_platform_trends()
            print(result["twitter"][0]["topic"])   # #AI
            print(result["reddit"][0]["topic"])    # "ChatGPT"
        """
        platforms = ["twitter", "telegram", "reddit", "youtube"]
        result    = {}

        for platform in platforms:
            trends = self.get_current_trends(
                top_n      = top_n,
                platform   = platform,
                hours_back = hours_back,
            )
            if trends:
                result[platform] = trends

        return result

    def get_trend_summary_stats(
        self, hours_back: int = 24
    ) -> dict:
        """
        Returns high-level statistics about current trends.
        Used for the dashboard summary cards.

        Returns:
            dict with total_trends, total_anomalies,
            top_trend, avg_velocity etc.
        """
        try:
            trends    = self.get_current_trends(
                top_n=100, hours_back=hours_back
            )
            anomalies = self.get_anomalies(hours_back=hours_back)

            if not trends:
                return {
                    "total_trends":   0,
                    "total_anomalies": 0,
                    "top_trend":      None,
                    "avg_velocity":   0.0,
                    "hours_back":     hours_back,
                }

            avg_velocity = sum(
                t.get("velocity_percent", 0) for t in trends
            ) / len(trends)

            rising_count = sum(
                1 for t in trends
                if t.get("velocity_percent", 0) > 10
            )

            return {
                "total_trends":   len(trends),
                "total_anomalies": len(anomalies),
                "top_trend":      trends[0]["topic"] if trends else None,
                "top_trend_score":trends[0]["trend_score"]
                                  if trends else 0,
                "avg_velocity":   round(avg_velocity, 2),
                "rising_count":   rising_count,
                "hours_back":     hours_back,
                "window_stats":   window_manager.get_window_stats(),
                "generated_at":   datetime.now(timezone.utc).isoformat(),
            }

        except Exception as e:
            logger.error(f"get_trend_summary_stats failed: {e}")
            return {"total_trends": 0, "total_anomalies": 0}


# Singleton instance
trends_aggregator = TrendsAggregator()
