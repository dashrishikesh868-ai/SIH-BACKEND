"""
trends/aggregator.py
---------------------
Queries the database for trend history and statistics.
Used by the API router to serve chart-ready data.
"""

from datetime import datetime, timedelta
from typing import List, Optional, Dict
from loguru import logger


class TrendsAggregator:
    """
    Queries trend data from SQLite for the dashboard.

    Usage:
        agg = TrendsAggregator()
        trends = agg.get_current_trends(platform="twitter")
    """

    def get_current_trends(
        self,
        platform:   Optional[str] = None,
        top_n:      int = 20,
        hours_back: int = 24,
    ) -> List[dict]:
        """
        Returns the most recently detected trends from DB.

        Args:
            platform:   Filter by platform
            top_n:      How many trends to return
            hours_back: Look back this many hours

        Returns:
            List of trend dicts sorted by trend_score
        """
        try:
            from database.db import SessionLocal
            from database.models import TrendSnapshotDB

            db    = SessionLocal()
            since = datetime.utcnow() - timedelta(hours=hours_back)

            query = db.query(TrendSnapshotDB).filter(
                TrendSnapshotDB.snapshot_time >= since
            )

            if platform:
                query = query.filter(
                    TrendSnapshotDB.sentiment_lean != None
                )

            rows = query.order_by(
                TrendSnapshotDB.trend_score.desc()
            ).limit(top_n).all()

            return [
                {
                    "rank":             r.rank,
                    "topic":            r.topic,
                    "keywords":         r.keywords or [],
                    "trend_score":      r.trend_score,
                    "velocity_percent": r.velocity_percent or 0.0,
                    "sentiment_lean":   r.sentiment_lean or "neutral",
                    "is_anomaly":       r.is_anomaly or False,
                    "post_count":       r.post_count or 0,
                    "snapshot_time":    r.snapshot_time.isoformat()
                                        if r.snapshot_time else None,
                }
                for r in rows
            ]

        except Exception as e:
            logger.error(f"get_current_trends failed: {e}")
            return []

        finally:
            db.close()

    def get_trend_history(
        self,
        topic:      str,
        days_back:  int = 7,
    ) -> List[dict]:
        """
        Returns the historical trend scores for a topic.
        Used for the trend timeline chart.
        """
        try:
            from database.db import SessionLocal
            from database.models import TrendSnapshotDB

            db    = SessionLocal()
            since = datetime.utcnow() - timedelta(days=days_back)

            rows = db.query(TrendSnapshotDB).filter(
                TrendSnapshotDB.topic == topic,
                TrendSnapshotDB.snapshot_time >= since,
            ).order_by(
                TrendSnapshotDB.snapshot_time
            ).all()

            return [
                {
                    "topic":       r.topic,
                    "trend_score": r.trend_score,
                    "rank":        r.rank,
                    "timestamp":   r.snapshot_time.isoformat()
                                   if r.snapshot_time else None,
                }
                for r in rows
            ]

        except Exception as e:
            logger.error(f"get_trend_history failed: {e}")
            return []

        finally:
            db.close()

    def get_anomalies_summary(
        self,
        hours_back: int = 24,
    ) -> List[dict]:
        """Returns trends flagged as anomalies."""
        try:
            from database.db import SessionLocal
            from database.models import TrendSnapshotDB

            db    = SessionLocal()
            since = datetime.utcnow() - timedelta(hours=hours_back)

            rows = db.query(TrendSnapshotDB).filter(
                TrendSnapshotDB.snapshot_time >= since,
                TrendSnapshotDB.is_anomaly == True,
            ).order_by(
                TrendSnapshotDB.trend_score.desc()
            ).limit(20).all()

            return [
                {
                    "topic":       r.topic,
                    "trend_score": r.trend_score,
                    "is_anomaly":  True,
                    "snapshot_time": r.snapshot_time.isoformat()
                                     if r.snapshot_time else None,
                }
                for r in rows
            ]

        except Exception as e:
            logger.error(f"get_anomalies_summary failed: {e}")
            return []

        finally:
            db.close()


# Singleton instance
trends_aggregator = TrendsAggregator()
