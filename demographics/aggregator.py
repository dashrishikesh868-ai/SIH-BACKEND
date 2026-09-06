"""
demographics/aggregator.py
-----------------------------
Queries the database to produce chart-ready
demographic statistics for the dashboard.

ALL outputs are AGGREGATE — no individual data is exposed.
This is by design for privacy compliance.

Example outputs:
  age_distribution:   {"18-24": 34.2, "25-34": 41.1, ...}
  gender_distribution:{"male": 52.3, "female": 31.4, ...}
  top_countries:      [{"country": "USA", "count": 1200}, ...]
  interest_clusters:  [{"label": "Tech & AI", "count": 450}, ...]
"""

from datetime import datetime, timedelta, timezone
from typing import List, Optional, Dict, Any
from loguru import logger


class DemographicsAggregator:
    """
    Queries and aggregates demographic data for the dashboard.

    Usage:
        agg = DemographicsAggregator()
        stats = agg.get_audience_stats(platform="twitter")
    """

    def get_audience_stats(
        self,
        platform:  Optional[str] = None,
        topic:     Optional[str] = None,
        days_back: int           = 30,
    ) -> dict:
        """
        Returns complete audience demographics summary.
        This is the main endpoint used by the dashboard.

        Args:
            platform:  Filter by platform ("twitter", "reddit", etc.)
            topic:     Topic filter (not yet implemented)
            days_back: How many days of data to include

        Returns:
            dict with all demographic breakdowns:
              total_analyzed:     int
              age_distribution:   {age_group: percentage}
              gender_distribution:{gender: percentage}
              top_countries:      [{country, count, percentage}]
              top_languages:      [{language, count}]
              interest_clusters:  [{label, count, percentage}]
              active_hours_utc:   [list of active hour integers]
              generated_at:       ISO timestamp

        Example:
            stats = agg.get_audience_stats("twitter")
            print(stats["age_distribution"])
            # {"18-24": 34.2, "25-34": 41.1, "35-44": 18.3, ...}
        """
        try:
            from database.db import SessionLocal
            from database.models import DemographicProfileDB
            from sqlalchemy import func

            db = SessionLocal()

            # Base query
            base_query = db.query(DemographicProfileDB)

            if platform:
                base_query = base_query.filter(
                    DemographicProfileDB.platform == platform
                )

            since = datetime.now(timezone.utc) - timedelta(days=days_back)
            base_query = base_query.filter(
                DemographicProfileDB.profiled_at >= since
            )

            total = base_query.count()

            if total == 0:
                return self._empty_stats(platform)

            # ── Age distribution ──────────────────────────────
            age_dist = self._get_distribution(
                db, DemographicProfileDB,
                DemographicProfileDB.age_group,
                platform, since
            )

            # ── Gender distribution ───────────────────────────
            gender_dist = self._get_distribution(
                db, DemographicProfileDB,
                DemographicProfileDB.gender,
                platform, since
            )

            # ── Top countries ─────────────────────────────────
            top_countries = self._get_top_values(
                db, DemographicProfileDB,
                DemographicProfileDB.country,
                platform, since,
                limit=15,
            )

            # ── Top languages ─────────────────────────────────
            top_languages = self._get_top_values(
                db, DemographicProfileDB,
                DemographicProfileDB.primary_language,
                platform, since,
                limit=10,
            )

            # ── Interest clusters ─────────────────────────────
            interest_clusters = self._get_top_values(
                db, DemographicProfileDB,
                DemographicProfileDB.interest_cluster_label,
                platform, since,
                limit=10,
            )

            # ── Active hours (from RawPostDB) ─────────────────
            active_hours = self._get_active_hours(
                platform, since, db
            )

            return {
                "platform":             platform or "all",
                "total_analyzed":       total,
                "age_distribution":     age_dist,
                "gender_distribution":  gender_dist,
                "top_countries":        top_countries,
                "top_languages":        top_languages,
                "interest_clusters":    interest_clusters,
                "active_hours_utc":     active_hours,
                "days_back":            days_back,
                "generated_at":         datetime.now(timezone.utc).isoformat(),
            }

        except Exception as e:
            logger.error(f"get_audience_stats failed: {e}")
            return self._empty_stats(platform)

        finally:
            db.close()

    def _get_distribution(
        self,
        db,
        model,
        column,
        platform:  Optional[str],
        since:     datetime,
    ) -> Dict[str, float]:
        """
        Helper: Gets percentage distribution of a column's values.

        Example for age_group column:
          Returns: {"18-24": 34.2, "25-34": 41.1, ...}
        """
        from sqlalchemy import func

        query = db.query(
            column,
            func.count(model.record_id).label("count")
        ).filter(
            model.profiled_at >= since,
            column.isnot(None),
            column != "unknown",  # Skip unknown values
        )

        if platform:
            query = query.filter(model.platform == platform)

        rows = query.group_by(column).all()

        if not rows:
            return {}

        total = sum(r[1] for r in rows)
        distribution = {}

        for label, count in rows:
            if label:
                distribution[label] = round(
                    (count / total) * 100, 2
                )

        # Sort by value descending
        return dict(
            sorted(
                distribution.items(),
                key=lambda x: x[1],
                reverse=True,
            )
        )

    def _get_top_values(
        self,
        db,
        model,
        column,
        platform:  Optional[str],
        since:     datetime,
        limit:     int = 10,
    ) -> List[Dict[str, Any]]:
        """
        Helper: Gets top N values for a column with counts.

        Example for country column:
          Returns: [
            {"name": "United States", "count": 1200, "percentage": 48.0},
            {"name": "UK",            "count": 450,  "percentage": 18.0},
          ]
        """
        from sqlalchemy import func

        query = db.query(
            column,
            func.count(model.record_id).label("count")
        ).filter(
            model.profiled_at >= since,
            column.isnot(None),
        )

        if platform:
            query = query.filter(model.platform == platform)

        rows = query.group_by(column).order_by(
            func.count(model.record_id).desc()
        ).limit(limit).all()

        if not rows:
            return []

        total = sum(r[1] for r in rows)

        return [
            {
                "name":       label,
                "count":      count,
                "percentage": round((count / total) * 100, 2),
            }
            for label, count in rows
            if label
        ]

    def _get_active_hours(
        self,
        platform: Optional[str],
        since:    datetime,
        db,
    ) -> List[int]:
        """
        Finds which UTC hours have the most posting activity.
        Returns list of hour integers (0-23) sorted by activity.

        Example: [19, 20, 21, 18, 22, 13, 14] means
        most active at 7 PM - 10 PM UTC.
        """
        try:
            from database.models import RawPostDB
            from sqlalchemy import func

            query = db.query(RawPostDB.collected_at).filter(
                RawPostDB.collected_at >= since
            )

            if platform:
                query = query.filter(
                    RawPostDB.platform == platform
                )

            timestamps = query.limit(10000).all()

            if not timestamps:
                return []

            # Count posts per hour
            hour_counts: Dict[int, int] = {}
            for (ts,) in timestamps:
                if ts:
                    hour = ts.hour
                    hour_counts[hour] = hour_counts.get(hour, 0) + 1

            if not hour_counts:
                return []

            # Find the top 6 most active hours
            max_count = max(hour_counts.values())
            threshold = max_count * 0.5  # Hours with > 50% of peak

            active_hours = [
                hour for hour, count in hour_counts.items()
                if count >= threshold
            ]

            return sorted(active_hours)

        except Exception as e:
            logger.error(f"_get_active_hours failed: {e}")
            return []

    def _empty_stats(self, platform: Optional[str]) -> dict:
        """Returns an empty stats dict when no data available."""
        return {
            "platform":            platform or "all",
            "total_analyzed":      0,
            "age_distribution":    {},
            "gender_distribution": {},
            "top_countries":       [],
            "top_languages":       [],
            "interest_clusters":   [],
            "active_hours_utc":    [],
            "generated_at":        datetime.now(timezone.utc).isoformat(),
            "note": "No demographic data yet. Collect data and run profiling.",
        }

    def get_distribution(
        self,
        metric:    str = "age",
        platform:  Optional[str] = None,
        days_back: int = 30,
    ) -> dict:
        """
        Returns distribution for a specific metric only.
        Used by the /demographics/distribution endpoint.

        Args:
            metric:   "age", "gender", "location", or "interest"
            platform: Filter by platform
            days_back: How far back to look

        Returns:
            Dict with distribution data for the requested metric
        """
        stats = self.get_audience_stats(platform, days_back=days_back)

        metric_map = {
            "age":      stats.get("age_distribution",    {}),
            "gender":   stats.get("gender_distribution", {}),
            "location": stats.get("top_countries",       []),
            "interest": stats.get("interest_clusters",   []),
            "language": stats.get("top_languages",       []),
        }

        return {
            "metric":   metric,
            "platform": platform or "all",
            "data":     metric_map.get(metric, {}),
        }

    def get_stats_by_platform(
        self,
        days_back: int = 30,
    ) -> Dict[str, dict]:
        """
        Returns demographic summary for EACH platform separately.
        Used for cross-platform comparison.

        Returns:
            Dict mapping platform → stats_summary

        Example:
            comparison = agg.get_stats_by_platform()
            print(comparison["twitter"]["total_analyzed"])  # 1250
            print(comparison["reddit"]["age_distribution"]) # {...}
        """
        platforms = ["twitter", "telegram", "reddit", "youtube"]
        result    = {}

        for platform in platforms:
            stats = self.get_audience_stats(
                platform=platform, days_back=days_back
            )
            if stats["total_analyzed"] > 0:
                result[platform] = {
                    "total_analyzed":    stats["total_analyzed"],
                    "top_age_group":     max(
                        stats["age_distribution"],
                        key=stats["age_distribution"].get,
                        default="unknown",
                    ) if stats["age_distribution"] else "unknown",
                    "top_country":       (
                        stats["top_countries"][0]["name"]
                        if stats["top_countries"] else None
                    ),
                    "top_interest":      (
                        stats["interest_clusters"][0]["name"]
                        if stats["interest_clusters"] else None
                    ),
                }

        return result


# Singleton instance
demographics_aggregator = DemographicsAggregator()
