"""
trends/models/trend_scorer.py
--------------------------------
Scores and ranks trending topics using EWMA scoring.

WHAT IS A TREND SCORE?
  Not all frequently-mentioned topics are "trending".
  A topic that has been popular for 3 months is not
  "trending" — it's just popular.

  A TREND is something that is:
    1. Gaining momentum RECENTLY (velocity is high)
    2. Getting significant engagement (people react to it)
    3. NOT a false spike from one viral post

OUR SCORING FORMULA:
  trend_score = frequency × velocity_weight × engagement_weight
                / time_decay

  Where:
    frequency:        How many times mentioned in window
    velocity_weight:  How fast it's growing (1 + velocity)
    engagement_weight:Average engagement of posts using it
    time_decay:       Reduces score of older patterns

EWMA (Exponentially Weighted Moving Average):
  Instead of a raw count, we smooth the score over time.
  This prevents sudden spikes from dominating forever.
  Formula: score_t = α × current + (1 - α) × previous_score
  Where α = 0.3 (30% weight on new data, 70% on history)
"""

import math
from typing import List, Dict, Optional, Any
from datetime import datetime, timezone
from loguru import logger
from dataclasses import dataclass, field


@dataclass
class TrendCandidate:
    """Represents a keyword/topic candidate for trending."""
    keyword:            str
    count:              int
    velocity:           float       # Rate of growth
    engagement_sum:     float       # Total engagement
    platform_breakdown: Dict[str, int] = field(default_factory=dict)
    first_seen:         Optional[str]  = None
    is_hashtag:         bool           = False


@dataclass
class RankedTrendOutput:
    """Final ranked trend result ready for storage/API."""
    rank:               int
    topic:              str
    keywords:           List[str]
    trend_score:        float
    velocity_percent:   float
    sentiment_lean:     str
    platform_breakdown: Dict[str, int]
    first_seen:         datetime
    peak_at:            Optional[datetime]
    is_anomaly:         bool
    post_count:         int


class TrendScorer:
    """
    Scores and ranks keyword/topic trends.

    Usage:
        scorer = TrendScorer()

        # Score a list of keyword candidates
        ranked = scorer.rank_candidates(candidates)

        # Get top N trends
        top_trends = ranked[:10]
    """

    # EWMA smoothing factor (0.3 = 30% weight to new data)
    EWMA_ALPHA = 0.3

    # Minimum trend score to include in results
    MIN_SCORE_THRESHOLD = 0.5

    def __init__(self):
        """
        Stores historical EWMA scores for smooth trending.
        key: keyword → previous EWMA score
        """
        self._ewma_scores: Dict[str, float] = {}
        logger.info("TrendScorer initialized")

    def compute_trend_score(
        self,
        keyword:          str,
        frequency:        int,
        velocity:         float,
        engagement_sum:   float,
        time_decay_hours: float = 1.0,
    ) -> float:
        """
        Computes a single trend score for a keyword.

        FORMULA:
          base_score = frequency × (1 + max(velocity, 0))
                       × log(1 + engagement_sum)
                       / log(1 + time_decay_hours)

          ewma_score = α × base_score + (1-α) × previous_score

        Args:
            keyword:          The keyword to score
            frequency:        How many times seen in window
            velocity:         Growth rate (0.5 = +50% growth)
            engagement_sum:   Total likes+shares+replies
            time_decay_hours: How old the trend is (hours)

        Returns:
            Trend score (higher = more trending)

        Examples:
            # Brand new hashtag, growing fast, high engagement
            score = scorer.compute_trend_score(
                "#GPT5", frequency=500, velocity=2.0,
                engagement_sum=25000, time_decay_hours=0.5
            )
            # Returns: high score (maybe 85-95)

            # Old keyword, stable, low engagement
            score = scorer.compute_trend_score(
                "technology", frequency=200, velocity=0.1,
                engagement_sum=100, time_decay_hours=24
            )
            # Returns: lower score (maybe 15-25)
        """
        if frequency <= 0:
            return 0.0

        # Only reward positive velocity (growing trends)
        velocity_boost = 1.0 + max(velocity, 0.0)

        # Log scale for engagement (prevents huge spikes dominating)
        engagement_weight = math.log1p(max(engagement_sum, 0))

        # Time decay: older patterns score lower
        time_penalty = math.log1p(max(time_decay_hours, 0.1))

        # Base score calculation
        base_score = (
            frequency * velocity_boost * engagement_weight
        ) / time_penalty

        # Apply EWMA smoothing to prevent sudden jumps
        kw_lower = keyword.lower()
        prev_score = self._ewma_scores.get(kw_lower, base_score)

        ewma_score = (
            self.EWMA_ALPHA * base_score +
            (1 - self.EWMA_ALPHA) * prev_score
        )

        # Store for next calculation
        self._ewma_scores[kw_lower] = ewma_score

        return round(ewma_score, 4)

    def normalize_scores(
        self,
        scored_items: List[Dict],
        score_key: str = "trend_score",
    ) -> List[Dict]:
        """
        Normalizes scores to 0-100 range for display.
        The highest scoring item gets 100, others are relative.

        Args:
            scored_items: List of dicts containing trend_score
            score_key:    Name of the score field in each dict

        Returns:
            Same list with scores normalized to 0-100
        """
        if not scored_items:
            return []

        max_score = max(
            item.get(score_key, 0) for item in scored_items
        )

        if max_score <= 0:
            return scored_items

        for item in scored_items:
            raw  = item.get(score_key, 0)
            item[score_key] = round((raw / max_score) * 100, 2)

        return scored_items

    def rank_candidates(
        self,
        candidates:   List[TrendCandidate],
        top_n:        int = 20,
        sentiment_map: Optional[Dict[str, str]] = None,
        anomaly_set:   Optional[set] = None,
    ) -> List[RankedTrendOutput]:
        """
        Scores and ranks a list of trend candidates.

        Args:
            candidates:    List of TrendCandidate objects
            top_n:         How many ranked trends to return
            sentiment_map: Optional dict of keyword → sentiment lean
            anomaly_set:   Optional set of keywords flagged as anomalies

        Returns:
            List of RankedTrendOutput objects, ranked 1 to N

        Example:
            candidates = [
                TrendCandidate("#AI", count=500, velocity=1.5,
                               engagement_sum=12000),
                TrendCandidate("#weather", count=100, velocity=0.1,
                               engagement_sum=200),
            ]
            ranked = scorer.rank_candidates(candidates)
            # #AI will rank #1
        """
        if not candidates:
            return []

        # Score each candidate
        scored = []
        for candidate in candidates:
            score = self.compute_trend_score(
                keyword          = candidate.keyword,
                frequency        = candidate.count,
                velocity         = candidate.velocity,
                engagement_sum   = candidate.engagement_sum,
                time_decay_hours = 1.0,  # Default to 1 hour decay
            )

            if score < self.MIN_SCORE_THRESHOLD:
                continue

            scored.append({
                "keyword":          candidate.keyword,
                "trend_score":      score,
                "count":            candidate.count,
                "velocity":         candidate.velocity,
                "engagement_sum":   candidate.engagement_sum,
                "platform_breakdown": candidate.platform_breakdown,
                "first_seen":       candidate.first_seen,
            })

        # Sort by score descending
        scored.sort(key=lambda x: x["trend_score"], reverse=True)

        # Take top N
        scored = scored[:top_n]

        # Normalize to 0-100 scale
        scored = self.normalize_scores(scored, "trend_score")

        # Build RankedTrendOutput objects
        results = []
        for rank, item in enumerate(scored, 1):
            kw = item["keyword"]

            # Get sentiment lean for this keyword
            sentiment_lean = "neutral"
            if sentiment_map:
                sentiment_lean = sentiment_map.get(kw, "neutral")

            # Check if flagged as anomaly
            is_anomaly = False
            if anomaly_set:
                is_anomaly = kw.lower() in {
                    a.lower() for a in anomaly_set
                }

            # Parse first_seen
            first_seen = datetime.now(timezone.utc)
            if item.get("first_seen"):
                try:
                    first_seen = datetime.fromisoformat(
                        item["first_seen"]
                    )
                except Exception:
                    pass

            results.append(RankedTrendOutput(
                rank               = rank,
                topic              = kw,
                keywords           = [kw],
                trend_score        = item["trend_score"],
                velocity_percent   = round(item["velocity"] * 100, 2),
                sentiment_lean     = sentiment_lean,
                platform_breakdown = item.get("platform_breakdown", {}),
                first_seen         = first_seen,
                peak_at            = None,
                is_anomaly         = is_anomaly,
                post_count         = item["count"],
            ))

        logger.info(
            f"Ranked {len(results)} trends "
            f"(from {len(candidates)} candidates)"
        )

        return results

    def get_ewma_history(self) -> Dict[str, float]:
        """Returns current EWMA scores for debugging."""
        # Return top 50 by score
        sorted_scores = sorted(
            self._ewma_scores.items(),
            key=lambda x: x[1],
            reverse=True,
        )
        return dict(sorted_scores[:50])

    def reset_ewma(self, keyword: str) -> None:
        """Resets EWMA history for a specific keyword."""
        self._ewma_scores.pop(keyword.lower(), None)


# Singleton instance
trend_scorer = TrendScorer()
