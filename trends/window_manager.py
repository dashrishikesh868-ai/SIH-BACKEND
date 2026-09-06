"""
trends/window_manager.py
--------------------------
Manages rolling time windows for tracking keyword frequencies.

WHAT IS A ROLLING WINDOW?
  Imagine you want to know "how many times was #AI mentioned
  in the LAST HOUR?" — not since the beginning of time,
  but just the last 60 minutes.

  A rolling window moves forward in time:
    At 2:00 PM → counts mentions from 1:00 PM to 2:00 PM
    At 2:05 PM → counts mentions from 1:05 PM to 2:05 PM
    (The window "rolls" forward, dropping old data)

HOW WE IMPLEMENT IT:
  We use a Python dict where each keyword maps to a list
  of timestamps (when it was seen).
  To count in a window: just count timestamps within range.
  To expire: remove timestamps older than the window.

WHY IN MEMORY (not SQLite)?
  Speed. We check windows hundreds of times per minute.
  SQLite would be too slow for this. Memory is instant.

WINDOWS WE TRACK:
  1 hour  → for detecting currently trending topics
  6 hours → for short-term trends
  24 hours → for daily trend patterns
"""

import time
from datetime import datetime, timezone
from typing import Dict, List, Tuple, Optional
from collections import defaultdict
from loguru import logger


class WindowManager:
    """
    In-memory rolling window counter for keywords and hashtags.

    Tracks how often each keyword appears in different time windows.
    Used to detect trending topics in real-time.

    Usage:
        wm = WindowManager()

        # Record a keyword being seen
        wm.add_event("artificial intelligence")
        wm.add_event("#AI")
        wm.add_event("#AI")

        # Count how many times seen in last hour
        count_1h = wm.get_count("#AI", window_hours=1)

        # Get velocity (how fast is it growing?)
        velocity = wm.get_velocity("#AI")

        # Get top trending keywords right now
        top = wm.get_top_keywords(top_n=10, window_hours=1)
    """

    # Maximum unique keywords to track (prevents memory bloat)
    MAX_KEYWORDS = 10000

    # Maximum timestamps to keep per keyword
    MAX_TIMESTAMPS_PER_KEYWORD = 5000

    def __init__(self):
        """
        Initialize with empty window storage.

        Storage structure:
          _events[keyword] = [timestamp1, timestamp2, ...]
          Where timestamps are Unix epoch floats (time.time())
        """
        # Main storage: keyword → list of Unix timestamps
        self._events: Dict[str, List[float]] = defaultdict(list)

        # Engagement scores per keyword event
        # keyword → list of (timestamp, engagement_score)
        self._engagement: Dict[str, List[Tuple[float, float]]] = \
            defaultdict(list)

        # Platform tracking: keyword → {platform: count}
        self._platforms: Dict[str, Dict[str, int]] = \
            defaultdict(lambda: defaultdict(int))

        # When was each keyword first ever seen?
        self._first_seen: Dict[str, datetime] = {}

        logger.info("✅ WindowManager initialized (in-memory)")

    def add_event(
        self,
        keyword:          str,
        engagement_score: float = 1.0,
        platform:         str   = "unknown",
        timestamp:        Optional[float] = None,
    ) -> None:
        """
        Records one occurrence of a keyword being seen.

        Args:
            keyword:          The keyword or hashtag to track
            engagement_score: How engaging was the post?
                              (likes + shares + replies)
                              Default 1.0 = basic occurrence
            platform:         Which platform it came from
            timestamp:        Unix timestamp (default: now)

        Example:
            # A tweet with #AI that got 50 likes
            wm.add_event("#AI", engagement_score=50, platform="twitter")

            # A Reddit post mentioning "climate change"
            wm.add_event("climate change", platform="reddit")
        """
        if not keyword or not keyword.strip():
            return

        # Normalize keyword
        kw = keyword.lower().strip()
        ts = timestamp or time.time()

        # Track first seen time
        if kw not in self._first_seen:
            self._first_seen[kw] = datetime.now(timezone.utc)

        # Add timestamp to events list
        self._events[kw].append(ts)
        self._engagement[kw].append((ts, engagement_score))
        self._platforms[kw][platform] += 1

        # Trim if too many timestamps
        if len(self._events[kw]) > self.MAX_TIMESTAMPS_PER_KEYWORD:
            self._events[kw] = self._events[kw][-self.MAX_TIMESTAMPS_PER_KEYWORD:]
            self._engagement[kw] = self._engagement[kw][-self.MAX_TIMESTAMPS_PER_KEYWORD:]

        # Trim total keywords if too many
        if len(self._events) > self.MAX_KEYWORDS:
            self._cleanup_old_keywords()

    def add_events_from_post(
        self,
        keywords:  List[str],
        hashtags:  List[str],
        platform:  str   = "unknown",
        likes:     int   = 0,
        shares:    int   = 0,
        replies:   int   = 0,
    ) -> None:
        """
        Convenience method: records all keywords from one post.

        Args:
            keywords:  List of extracted keywords
            hashtags:  List of hashtags from the post
            platform:  Which platform
            likes, shares, replies: Engagement metrics

        Example:
            wm.add_events_from_post(
                keywords = ["artificial intelligence", "chatgpt"],
                hashtags = ["#AI", "#OpenAI"],
                platform = "twitter",
                likes    = 120,
                shares   = 45,
            )
        """
        # Engagement score = weighted sum of interactions
        engagement = 1.0 + (likes * 1.0) + (shares * 2.0) + (replies * 1.5)

        ts = time.time()

        for keyword in keywords:
            self.add_event(keyword, engagement, platform, ts)

        for hashtag in hashtags:
            # Normalize hashtag
            clean = hashtag.lower().strip()
            if not clean.startswith("#"):
                clean = "#" + clean
            self.add_event(clean, engagement * 1.5, platform, ts)
            # Add without # as well (for matching)
            self.add_event(clean[1:], engagement, platform, ts)

    def get_count(
        self,
        keyword:      str,
        window_hours: int = 1,
    ) -> int:
        """
        Returns how many times a keyword appeared in the window.

        Args:
            keyword:      The keyword to count
            window_hours: Window size in hours (1, 6, or 24)

        Returns:
            Count of occurrences in the time window

        Example:
            count = wm.get_count("#AI", window_hours=1)
            # Returns: 47 (saw #AI 47 times in last hour)
        """
        kw        = keyword.lower().strip()
        cutoff    = time.time() - (window_hours * 3600)
        timestamps = self._events.get(kw, [])
        return sum(1 for ts in timestamps if ts >= cutoff)

    def get_engagement_sum(
        self,
        keyword:      str,
        window_hours: int = 1,
    ) -> float:
        """
        Returns total engagement score for a keyword in the window.
        Higher = more engaging posts used that keyword.
        """
        kw     = keyword.lower().strip()
        cutoff = time.time() - (window_hours * 3600)
        events = self._engagement.get(kw, [])
        return sum(score for ts, score in events if ts >= cutoff)

    def get_velocity(
        self,
        keyword:      str,
        current_window_hours: int = 1,
        previous_window_hours: int = 1,
    ) -> float:
        """
        Calculates how fast a keyword is growing.

        VELOCITY = (current_count - previous_count) / previous_count

        Example:
            - 1 hour ago: "#AI" appeared 20 times
            - Last hour:  "#AI" appeared 60 times
            - Velocity:   (60-20)/20 = 2.0 = 200% growth! 📈

        Args:
            keyword:               The keyword to measure
            current_window_hours:  How long is "current" period
            previous_window_hours: How long is "previous" period

        Returns:
            Velocity as a float:
              > 0 = growing  (positive trend)
              < 0 = declining (negative trend)
              0.0 = stable
        """
        kw = keyword.lower().strip()

        now = time.time()

        # Current window: last N hours
        current_cutoff  = now - (current_window_hours  * 3600)
        # Previous window: the N hours before that
        previous_cutoff = now - (current_window_hours + previous_window_hours) * 3600

        timestamps = self._events.get(kw, [])

        current_count = sum(
            1 for ts in timestamps if ts >= current_cutoff
        )
        previous_count = sum(
            1 for ts in timestamps
            if previous_cutoff <= ts < current_cutoff
        )

        if previous_count == 0:
            # Appeared from nothing → maximum positive velocity
            return 1.0 if current_count > 0 else 0.0

        velocity = (current_count - previous_count) / previous_count
        return round(velocity, 4)

    def get_top_keywords(
        self,
        top_n:        int = 20,
        window_hours: int = 1,
        min_count:    int = 2,
    ) -> List[dict]:
        """
        Returns the most frequently seen keywords in the window.

        Args:
            top_n:        How many keywords to return
            window_hours: Which time window to use
            min_count:    Minimum occurrences to include

        Returns:
            List of keyword dicts sorted by count (highest first):
            [
              {
                "keyword":        "#AI",
                "count":          47,
                "engagement_sum": 1250.5,
                "velocity":       0.85,
                "platform_breakdown": {"twitter": 30, "reddit": 17},
                "first_seen":     "2024-01-15T14:00:00",
              },
              ...
            ]
        """
        cutoff = time.time() - (window_hours * 3600)
        results = []

        for kw, timestamps in self._events.items():
            # Count occurrences in window
            count = sum(1 for ts in timestamps if ts >= cutoff)

            if count < min_count:
                continue

            results.append({
                "keyword":          kw,
                "count":            count,
                "engagement_sum":   self.get_engagement_sum(
                    kw, window_hours
                ),
                "velocity":         self.get_velocity(kw),
                "velocity_pct":     round(
                    self.get_velocity(kw) * 100, 2
                ),
                "platform_breakdown": dict(
                    self._platforms.get(kw, {})
                ),
                "first_seen": self._first_seen.get(kw, datetime.now(timezone.utc)).isoformat(),
            })

        # Sort by count descending
        results.sort(key=lambda x: x["count"], reverse=True)

        return results[:top_n]

    def get_trending_hashtags(
        self,
        top_n:        int = 20,
        window_hours: int = 1,
    ) -> List[dict]:
        """
        Returns only hashtags (keywords starting with #)
        sorted by velocity × count score.

        Hashtags that are BOTH frequent AND growing fast
        rank highest.
        """
        all_keywords = self.get_top_keywords(
            top_n=top_n * 3,  # Get more to filter
            window_hours=window_hours,
            min_count=2,
        )

        # Filter to hashtags only
        hashtags = [
            kw for kw in all_keywords
            if kw["keyword"].startswith("#")
        ]

        # Score = count × (1 + velocity)
        for ht in hashtags:
            ht["trend_score"] = round(
                ht["count"] * (1 + max(ht["velocity"], 0)),
                2
            )

        # Sort by trend_score
        hashtags.sort(key=lambda x: x["trend_score"], reverse=True)

        return hashtags[:top_n]

    def get_window_stats(self) -> dict:
        """
        Returns statistics about the window manager's state.
        Useful for monitoring and debugging.
        """
        now = time.time()

        # Count active keywords in each window
        def count_active(hours):
            cutoff = now - (hours * 3600)
            return sum(
                1 for timestamps in self._events.values()
                if any(ts >= cutoff for ts in timestamps)
            )

        return {
            "total_keywords_tracked": len(self._events),
            "active_1h":              count_active(1),
            "active_6h":              count_active(6),
            "active_24h":             count_active(24),
            "memory_keywords":        len(self._events),
        }

    def _cleanup_old_keywords(self) -> None:
        """
        Removes keywords not seen in the last 24 hours.
        Called automatically to prevent memory from growing forever.
        """
        cutoff = time.time() - (24 * 3600)
        to_delete = []

        for kw, timestamps in self._events.items():
            # Remove timestamps older than 24 hours
            recent = [ts for ts in timestamps if ts >= cutoff]
            if not recent:
                to_delete.append(kw)
            else:
                self._events[kw] = recent

        for kw in to_delete:
            self._events.pop(kw, None)
            self._engagement.pop(kw, None)
            self._platforms.pop(kw, None)
            self._first_seen.pop(kw, None)

        if to_delete:
            logger.debug(
                f"Cleaned up {len(to_delete)} expired keywords"
            )

    def clear(self) -> None:
        """Clears all stored data. Use for testing only."""
        self._events.clear()
        self._engagement.clear()
        self._platforms.clear()
        self._first_seen.clear()


# Module-level singleton — shared across the whole app
window_manager = WindowManager()
