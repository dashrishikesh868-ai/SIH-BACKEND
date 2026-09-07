"""
trends/trend_scorer.py
-----------------------
Scores and ranks trending keywords using EWMA algorithm.

EWMA = Exponentially Weighted Moving Average

WHY EWMA?
  Simple count: "AI mentioned 500 times today"
  Problem: Is that a lot? Was it 100 or 1000 yesterday?

  EWMA tracks how counts CHANGE over time:
  score_t = α × current_freq + (1 - α) × previous_score
  where α (alpha) = how much to weight recent data

  α = 0.3 means:
    - 30% weight on current observation
    - 70% weight on accumulated history

  This makes scores SMOOTH and COMPARABLE over time.

TREND SCORE FORMULA:
  raw_score = frequency × velocity × engagement_weight
  final_score = EWMA(raw_score) / log(1 + time_decay_hours)

  Higher score = more trending NOW
  Time decay reduces score for older trends
"""

import math
from datetime import datetime, timezone
from typing import List, Dict, Optional
from loguru import logger
from dataclasses import dataclass, field
from trends.keyword_extractor import ExtractedKeyword
from shared.constants import EWMA_ALPHA


@dataclass
class ScoredTrend:
    """A keyword with its full trend scoring metadata."""
    rank:             int
    topic:            str
    keywords:         List[str]   = field(default_factory=list)
    trend_score:      float       = 0.0
    velocity_percent: float       = 0.0
    frequency:        int         = 0
    sentiment_lean:   str         = "neutral"
    platform_breakdown: Dict[str, int] = field(default_factory=dict)
    first_seen:       Optional[datetime] = None
    peak_at:          Optional[datetime] = None
    is_anomaly:       bool        = False
    post_count:       int         = 0


class TrendScorer:
    """
    Scores keywords to determine how trending they are.

    Uses EWMA (Exponentially Weighted Moving Average) to
    smooth out noise and highlight genuine trending topics.

    Usage:
        scorer = TrendScorer()
        trends = scorer.score_and_rank(keywords, velocity_map)
    """

    def __init__(self, alpha: float = EWMA_ALPHA):
        """
        Args:
            alpha: EWMA smoothing factor (0.0 to 1.0)
                  Higher = more reactive to recent changes
                  Lower  = smoother, less noisy
        """
        self.alpha = alpha

        # Historical EWMA scores: keyword → ewma_score
        # Persists between calls for true EWMA behavior
        self._ewma_scores: Dict[str, float] = {}

        logger.info(
            f"TrendScorer initialized (alpha={alpha})"
        )

    def update_ewma(
        self,
        keyword:      str,
        current_freq: float,
    ) -> float:
        """
        Updates and returns the EWMA score for a keyword.

        Formula:
          new_score = alpha × current_freq +
                      (1 - alpha) × previous_score

        Args:
            keyword:      The keyword to update
            current_freq: Current frequency count

        Returns:
            Updated EWMA score

        Example:
            # Day 1: "AI" appears 100 times
            score = scorer.update_ewma("ai", 100)  # → 30.0

            # Day 2: "AI" appears 200 times
            score = scorer.update_ewma("ai", 200)  # → 81.0
            # (0.3 × 200) + (0.7 × 30) = 60 + 21 = 81
        """
        prev_score = self._ewma_scores.get(keyword, 0.0)
        new_score  = (
            self.alpha * current_freq +
            (1 - self.alpha) * prev_score
        )
        self._ewma_scores[keyword] = new_score
        return round(new_score, 4)

    def compute_trend_score(
        self,
        keyword:           str,
        frequency:         int,
        velocity_percent:  float,
        engagement_weight: float = 1.0,
        time_decay_hours:  float = 1.0,
    ) -> float:
        """
        Computes the final trend score for a keyword.

        Formula:
          raw = frequency × max(velocity_percent/100, 0.1)
                         × engagement_weight
          ewma_raw = EWMA(raw)
          score = ewma_raw / log(1 + time_decay_hours)

        The log decay ensures older trends lose score over time.

        Args:
            keyword:          The keyword being scored
            frequency:        How many times it appeared
            velocity_percent: Growth rate in % (can be negative)
            engagement_weight:Extra weight for high-engagement posts
                              (1.0 = normal, 2.0 = double weight)
            time_decay_hours: Hours since first seen
                             (longer = lower score)

        Returns:
            Float trend score (higher = more trending)

        Example:
            score = scorer.compute_trend_score(
                keyword="chatgpt",
                frequency=500,
                velocity_percent=250.0,
                engagement_weight=1.5,
                time_decay_hours=2.0,
            )
            # Returns: e.g., 95.3
        """
        # Use at least 10% velocity factor even for declining trends
        # (so they still get some score from frequency alone)
        velocity_factor = max(velocity_percent / 100.0, 0.1)

        # Raw score combines frequency, velocity, and engagement
        raw_score = (
            frequency *
            velocity_factor *
            engagement_weight
        )

        # Smooth with EWMA
        ewma_score = self.update_ewma(keyword, raw_score)

        # Apply time decay: older trends score lower
        # log(1 + t) grows slowly, so decay is gentle
        decay = math.log(1 + max(time_decay_hours, 0.1))
        final_score = ewma_score / decay

        return round(max(final_score, 0.0), 4)

    def score_and_rank(
        self,
        keywords:         List[ExtractedKeyword],
        velocity_map:     Dict[str, float],
        sentiment_map:    Dict[str, str]   = None,
        platform_map:     Dict[str, Dict]  = None,
        top_n:            int = 20,
    ) -> List[ScoredTrend]:
        """
        Scores all keywords and returns ranked trend list.

        Args:
            keywords:     List of ExtractedKeyword from extractor
            velocity_map: Dict of {keyword: velocity_percent}
            sentiment_map:Dict of {keyword: sentiment_lean}
            platform_map: Dict of {keyword: {platform: count}}
            top_n:        How many trends to return

        Returns:
            List of ScoredTrend sorted by trend_score (highest first)

        Example:
            trends = scorer.score_and_rank(
                keywords     = extracted_keywords,
                velocity_map = {"#ai": 150.0, "#crypto": -30.0},
                top_n        = 10,
            )
            for i, trend in enumerate(trends):
                print(f"#{i+1} {trend.topic}: {trend.trend_score}")
        """
        if not keywords:
            return []

        scored = []

        for kw in keywords:
            velocity = velocity_map.get(kw.text, 0.0)

            # Calculate time decay (rough estimate)
            if kw.first_seen:
                now = datetime.now(timezone.utc)
                first_seen = kw.first_seen if kw.first_seen.tzinfo else kw.first_seen.replace(tzinfo=timezone.utc)
                hours_old = max(0.0, (now - first_seen).total_seconds() / 3600.0)
            else:
                hours_old = 1.0

            # Compute trend score
            score = self.compute_trend_score(
                keyword          = kw.text,
                frequency        = kw.frequency,
                velocity_percent = velocity,
                time_decay_hours = max(hours_old, 0.5),
            )

            # Get sentiment lean for this keyword
            sentiment = "neutral"
            if sentiment_map:
                sentiment = sentiment_map.get(
                    kw.text, "neutral"
                )

            # Get platform breakdown
            platforms = {}
            if platform_map:
                platforms = platform_map.get(kw.text, {})

            scored.append(ScoredTrend(
                rank             = 0,  # Set after sorting
                topic            = kw.text,
                keywords         = [kw.text],
                trend_score      = score,
                velocity_percent = velocity,
                frequency        = kw.frequency,
                sentiment_lean   = sentiment,
                platform_breakdown = platforms,
                first_seen       = kw.first_seen,
                peak_at          = kw.last_seen,
                post_count       = kw.frequency,
            ))

        # Sort by trend_score descending
        scored.sort(key=lambda x: x.trend_score, reverse=True)

        # Assign ranks
        for i, trend in enumerate(scored):
            trend.rank = i + 1

        logger.info(
            f"Scored {len(scored)} trends. "
            f"Top: {scored[0].topic if scored else 'none'}"
        )

        return scored[:top_n]

    def reset_history(self):
        """Clears EWMA history. Use when starting fresh."""
        self._ewma_scores.clear()
        logger.info("TrendScorer EWMA history cleared")


# Singleton instance
trend_scorer = TrendScorer()
