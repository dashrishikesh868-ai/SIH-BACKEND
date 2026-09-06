"""
network/aggregator.py
-----------------------
Queries the database to produce network statistics
for the dashboard charts.

Provides:
  - Top influencers from stored edge data
  - Network statistics summary
  - Shortest path between two users
  - Edge/interaction breakdown
"""

from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from loguru import logger


class NetworkAggregator:
    """
    Queries and aggregates network data for the dashboard.

    Usage:
        agg = NetworkAggregator()
        influencers = agg.get_cached_influencers(platform="twitter")
        stats       = agg.get_network_stats()
    """

    def get_network_stats(
        self,
        platform:  Optional[str] = None,
        days_back: int = 7,
    ) -> dict:
        """
        Returns overall network statistics from stored edges.

        Args:
            platform:  Filter by platform
            days_back: How many days of data to include

        Returns:
            dict with:
              total_edges:       total stored interactions
              unique_users:      unique user nodes
              avg_weight:        average interaction weight
              by_interaction_type: breakdown by mention/reply
              most_active_day:   day with most interactions
        """
        try:
            from database.db import SessionLocal
            from database.models import NetworkEdgeDB
            from sqlalchemy import func

            db = SessionLocal()
            since = datetime.utcnow() - timedelta(days=days_back)

            query = db.query(NetworkEdgeDB).filter(
                NetworkEdgeDB.timestamp >= since
            )

            if platform:
                query = query.filter(
                    NetworkEdgeDB.platform == platform
                )

            total_edges = query.count()

            if total_edges == 0:
                return {
                    "platform":      platform or "all",
                    "total_edges":   0,
                    "unique_users":  0,
                    "avg_weight":    0.0,
                    "note": "No network data yet.",
                }

            # Count unique users (both source and target)
            sources = db.query(
                NetworkEdgeDB.source_user
            ).filter(NetworkEdgeDB.timestamp >= since)
            targets = db.query(
                NetworkEdgeDB.target_user
            ).filter(NetworkEdgeDB.timestamp >= since)

            if platform:
                sources = sources.filter(
                    NetworkEdgeDB.platform == platform
                )
                targets = targets.filter(
                    NetworkEdgeDB.platform == platform
                )

            all_users = set(
                [r[0] for r in sources.all()] +
                [r[0] for r in targets.all()]
            )

            # Average edge weight
            avg_weight_query = db.query(
                func.avg(NetworkEdgeDB.weight)
            ).filter(NetworkEdgeDB.timestamp >= since)
            if platform:
                avg_weight_query = avg_weight_query.filter(
                    NetworkEdgeDB.platform == platform
                )
            avg_weight = float(avg_weight_query.scalar() or 0.0)

            # Interaction type breakdown
            type_counts = db.query(
                NetworkEdgeDB.interaction_type,
                func.count(NetworkEdgeDB.record_id),
            ).filter(
                NetworkEdgeDB.timestamp >= since
            )

            if platform:
                type_counts = type_counts.filter(
                    NetworkEdgeDB.platform == platform
                )

            type_breakdown = {
                row[0]: row[1]
                for row in type_counts.group_by(
                    NetworkEdgeDB.interaction_type
                ).all()
            }

            return {
                "platform":              platform or "all",
                "total_edges":           total_edges,
                "unique_users":          len(all_users),
                "avg_weight":            round(avg_weight, 2),
                "by_interaction_type":   type_breakdown,
                "days_back":             days_back,
                "generated_at":          datetime.utcnow().isoformat(),
            }

        except Exception as e:
            logger.error(f"get_network_stats failed: {e}")
            return {
                "platform":    platform or "all",
                "total_edges": 0,
                "error":       str(e),
            }

        finally:
            db.close()

    def get_top_connectors(
        self,
        platform:  Optional[str] = None,
        top_n:     int = 10,
        days_back: int = 7,
    ) -> List[dict]:
        """
        Returns users who are most frequently interacted with
        (highest in-degree from stored edges).

        This is a fast approximation of influence
        without running the full PageRank algorithm.

        Args:
            platform:  Filter by platform
            top_n:     How many to return
            days_back: Days of data to include

        Returns:
            List of dicts with user_id_hashed, in_weight, out_count
        """
        try:
            from database.db import SessionLocal
            from database.models import NetworkEdgeDB
            from sqlalchemy import func

            db    = SessionLocal()
            since = datetime.utcnow() - timedelta(days=days_back)

            query = db.query(
                NetworkEdgeDB.target_user,
                func.sum(NetworkEdgeDB.weight).label("in_weight"),
                func.count(NetworkEdgeDB.record_id).label("in_count"),
            ).filter(
                NetworkEdgeDB.timestamp >= since
            )

            if platform:
                query = query.filter(
                    NetworkEdgeDB.platform == platform
                )

            rows = query.group_by(
                NetworkEdgeDB.target_user
            ).order_by(
                func.sum(NetworkEdgeDB.weight).desc()
            ).limit(top_n).all()

            return [
                {
                    "user_id_hashed": str(row[0]),
                    "in_weight":      int(row[1] or 0),
                    "in_count":       int(row[2] or 0),
                    "platform":       platform or "all",
                }
                for row in rows
            ]

        except Exception as e:
            logger.error(f"get_top_connectors failed: {e}")
            return []

        finally:
            db.close()

    def get_interaction_timeline(
        self,
        platform:    Optional[str] = None,
        days_back:   int = 7,
        granularity: str = "day",
    ) -> List[dict]:
        """
        Returns interaction counts over time.
        Used for the network activity timeline chart.

        Args:
            platform:    Filter by platform
            days_back:   Days of data to include
            granularity: "hour" or "day"

        Returns:
            List of {bucket, count, avg_weight} dicts
        """
        try:
            from database.db import SessionLocal
            from database.models import NetworkEdgeDB

            db    = SessionLocal()
            since = datetime.utcnow() - timedelta(days=days_back)

            query = db.query(
                NetworkEdgeDB.timestamp,
                NetworkEdgeDB.weight,
            ).filter(
                NetworkEdgeDB.timestamp >= since
            )

            if platform:
                query = query.filter(
                    NetworkEdgeDB.platform == platform
                )

            rows = query.order_by(
                NetworkEdgeDB.timestamp
            ).all()

            if not rows:
                return []

            # Group by time bucket
            buckets: Dict[str, Dict[str, float]] = {}

            for ts, weight in rows:
                if not ts:
                    continue
                if granularity == "hour":
                    key = ts.strftime("%Y-%m-%d %H:00")
                else:
                    key = ts.strftime("%Y-%m-%d")

                if key not in buckets:
                    buckets[key] = {"count": 0, "weight_sum": 0}
                buckets[key]["count"]      += 1
                buckets[key]["weight_sum"] += (weight or 1)

            return [
                {
                    "bucket":     key,
                    "count":      int(data["count"]),
                    "avg_weight": round(
                        data["weight_sum"] / data["count"], 2
                    ) if data["count"] > 0 else 0.0,
                }
                for key in sorted(buckets.keys())
            ]

        except Exception as e:
            logger.error(f"get_interaction_timeline failed: {e}")
            return []

        finally:
            db.close()


# Singleton instance
network_aggregator = NetworkAggregator()
