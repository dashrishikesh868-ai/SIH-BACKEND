"""
trends/models/anomaly_detector.py
------------------------------------
Detects unusual spikes and anomalies in keyword frequency.

WHY ANOMALY DETECTION?
  Most trends grow gradually.
  But sometimes a keyword EXPLODES from 5 mentions/hour
  to 500 mentions/hour in 10 minutes.
  This is an anomaly — something unexpected is happening.

  Examples of anomalies:
    - Breaking news event (earthquake, election result)
    - Viral tweet that gets shared millions of times
    - Product launch or announcement
    - Celebrity controversy

METHODS WE USE:

  1. Z-Score Method (always available):
     - Calculate mean and std deviation of historical counts
     - If current count > mean + (3 × std_dev) → anomaly
     - Simple, fast, no libraries needed

  2. IQR Method (Interquartile Range):
     - Uses median and quartiles instead of mean
     - More robust to extreme outliers
     - Q3 + 1.5 × IQR is the typical threshold

  3. Prophet (if installed):
     - Meta's time series forecasting library
     - More accurate but requires more data
     - Detects seasonality patterns (e.g., keywords trending
       every Monday)
"""

import math
import statistics
from typing import List, Dict, Optional, Tuple
from datetime import datetime, timezone
from loguru import logger
from dataclasses import dataclass


@dataclass
class AnomalyPoint:
    """Represents a detected anomaly in trend data."""
    keyword:        str
    timestamp:      datetime
    observed_value: float
    expected_value: float
    severity:       float   # How many std deviations above normal
    severity_label: str     # "low", "medium", "high", "critical"
    method:         str     # Which detection method found it


class AnomalyDetector:
    """
    Detects unusual spikes in keyword frequency data.

    Usage:
        detector = AnomalyDetector()

        # Check if current count is anomalous
        # given historical hourly counts
        result = detector.detect_spike(
            keyword="bitcoin",
            current_count=850,
            historical_counts=[45, 52, 48, 61, 50, 55, 49]
        )
        if result:
            print(f"ANOMALY: {result.keyword} — {result.severity_label}")
    """

    def __init__(self):
        """
        Store historical data for rolling anomaly detection.
        key: keyword → list of (timestamp, count) tuples
        """
        self._history: Dict[str, List[Tuple[float, int]]] = {}
        # How many historical windows to keep per keyword
        self.max_history_points = 168  # 7 days × 24 hours
        logger.info("AnomalyDetector initialized")

    def _get_severity_label(self, z_score: float) -> str:
        """
        Converts a Z-score to a human-readable severity label.

        Z-score tells us how many standard deviations
        the current value is above the mean.

          Z < 2.0  → low      (slightly unusual)
          Z < 3.0  → medium   (moderately unusual)
          Z < 5.0  → high     (very unusual)
          Z >= 5.0 → critical (extremely unusual)
        """
        if z_score < 2.0:
            return "low"
        elif z_score < 3.0:
            return "medium"
        elif z_score < 5.0:
            return "high"
        else:
            return "critical"

    def add_data_point(
        self,
        keyword:   str,
        count:     int,
        timestamp: Optional[float] = None,
    ) -> None:
        """
        Records a count data point for a keyword.
        Call this every time you count keyword occurrences.

        Args:
            keyword:   The keyword to track
            count:     How many times it appeared in the window
            timestamp: Unix timestamp (default: now)
        """
        import time
        kw = keyword.lower().strip()
        ts = timestamp or time.time()

        if kw not in self._history:
            self._history[kw] = []

        self._history[kw].append((ts, count))

        # Keep only recent history
        if len(self._history[kw]) > self.max_history_points:
            self._history[kw] = self._history[kw][
                -self.max_history_points:
            ]

    def detect_spike_zscore(
        self,
        keyword:           str,
        current_count:     int,
        historical_counts: Optional[List[int]] = None,
        z_threshold:       float = 2.5,
    ) -> Optional[AnomalyPoint]:
        """
        Detects anomaly using Z-score method.

        Z-score = (current - mean) / std_deviation

        Args:
            keyword:           The keyword to check
            current_count:     Latest count to check
            historical_counts: Manual list of past counts
                              (if None, uses stored history)
            z_threshold:       How many std devs = anomaly
                              Default 2.5 (top ~1% of values)

        Returns:
            AnomalyPoint if anomaly detected, None otherwise

        Example:
            # Historical: [40, 45, 50, 42, 48] avg ≈ 45
            # Current: 300 → Z-score ≈ 22 → CRITICAL anomaly!
            result = detector.detect_spike_zscore(
                "bitcoin", 300, [40, 45, 50, 42, 48]
            )
        """
        kw = keyword.lower().strip()

        # Use stored history if no manual list provided
        if historical_counts is None:
            history = self._history.get(kw, [])
            historical_counts = [count for _, count in history[:-1]]

        if len(historical_counts) < 3:
            # Not enough data to detect anomalies
            return None

        mean = statistics.mean(historical_counts)
        try:
            std_dev = statistics.stdev(historical_counts)
        except statistics.StatisticsError:
            return None

        if std_dev == 0:
            # All historical values are the same
            if current_count > mean * 2:
                z_score = 5.0  # Clearly anomalous
            else:
                return None
        else:
            z_score = (current_count - mean) / std_dev

        if z_score < z_threshold:
            return None

        severity_label = self._get_severity_label(z_score)

        return AnomalyPoint(
            keyword        = keyword,
            timestamp      = datetime.now(timezone.utc),
            observed_value = float(current_count),
            expected_value = round(mean, 2),
            severity       = round(z_score, 2),
            severity_label = severity_label,
            method         = "zscore",
        )

    def detect_spike_iqr(
        self,
        keyword:           str,
        current_count:     int,
        historical_counts: Optional[List[int]] = None,
    ) -> Optional[AnomalyPoint]:
        """
        Detects anomaly using Interquartile Range (IQR) method.
        More robust than Z-score for skewed data.

        Anomaly threshold = Q3 + 1.5 × IQR
        Where IQR = Q3 - Q1 (the "middle 50% spread")

        Args:
            keyword:           The keyword to check
            current_count:     Latest count to check
            historical_counts: Past count values

        Returns:
            AnomalyPoint if anomaly detected, None otherwise
        """
        kw = keyword.lower().strip()

        if historical_counts is None:
            history = self._history.get(kw, [])
            historical_counts = [count for _, count in history[:-1]]

        if len(historical_counts) < 5:
            return None

        sorted_data = sorted(historical_counts)
        n = len(sorted_data)

        # Calculate Q1 and Q3
        q1 = sorted_data[n // 4]
        q3 = sorted_data[(3 * n) // 4]
        iqr = q3 - q1

        if iqr == 0:
            return None

        # Anomaly threshold
        upper_bound = q3 + (1.5 * iqr)

        if current_count <= upper_bound:
            return None

        # Calculate severity as multiple of IQR above upper bound
        severity = (current_count - upper_bound) / iqr

        return AnomalyPoint(
            keyword        = keyword,
            timestamp      = datetime.now(timezone.utc),
            observed_value = float(current_count),
            expected_value = round(upper_bound, 2),
            severity       = round(severity, 2),
            severity_label = self._get_severity_label(severity),
            method         = "iqr",
        )

    def detect_spike_prophet(
        self,
        keyword:    str,
        time_series: List[Tuple[datetime, int]],
    ) -> List[AnomalyPoint]:
        """
        Detects anomalies using Meta Prophet time series forecasting.
        More accurate but requires the 'prophet' library.

        Prophet is great because it handles:
          - Daily/weekly seasonality automatically
          - Holiday effects
          - Trend changes

        Args:
            keyword:     The keyword to analyze
            time_series: List of (datetime, count) tuples

        Returns:
            List of AnomalyPoint objects (could be multiple)
        """
        try:
            from prophet import Prophet
            import pandas as pd

            if len(time_series) < 10:
                return []

            # Convert to Prophet format (ds = date, y = value)
            df = pd.DataFrame(
                time_series, columns=["ds", "y"]
            )

            # Fit the model
            model = Prophet(
                interval_width  = 0.95,  # 95% confidence interval
                changepoint_prior_scale = 0.05,
                yearly_seasonality  = False,
                weekly_seasonality  = True,
                daily_seasonality   = True,
            )
            model.fit(df)

            # Predict on same timeframe
            forecast = model.predict(df)

            # Find anomalies: actual > upper confidence interval
            anomalies = []
            for i, row in forecast.iterrows():
                actual   = df.iloc[i]["y"]
                yhat_upper = row["yhat_upper"]

                if actual > yhat_upper:
                    excess   = actual - row["yhat"]
                    std_est  = (row["yhat_upper"] - row["yhat"]) / 2
                    severity = excess / std_est if std_est > 0 else 3.0

                    anomalies.append(AnomalyPoint(
                        keyword        = keyword,
                        timestamp      = df.iloc[i]["ds"],
                        observed_value = float(actual),
                        expected_value = round(row["yhat"], 2),
                        severity       = round(severity, 2),
                        severity_label = self._get_severity_label(
                            severity
                        ),
                        method         = "prophet",
                    ))

            return anomalies

        except ImportError:
            logger.debug(
                "Prophet not installed. "
                "Run: pip install prophet for better anomaly detection."
            )
            return []
        except Exception as e:
            logger.debug(f"Prophet anomaly detection failed: {e}")
            return []

    def check_keyword(
        self,
        keyword:       str,
        current_count: int,
    ) -> Optional[AnomalyPoint]:
        """
        Main anomaly check function.
        Uses stored history + tries Z-score first, then IQR.

        Args:
            keyword:       The keyword to check
            current_count: Current window count

        Returns:
            AnomalyPoint if anomaly detected, None otherwise

        Example:
            # First, record some history
            detector.add_data_point("bitcoin", 50)
            detector.add_data_point("bitcoin", 48)
            detector.add_data_point("bitcoin", 55)

            # Now check if current count is anomalous
            result = detector.check_keyword("bitcoin", 850)
            if result:
                print(f"Spike detected! severity={result.severity_label}")
        """
        # First record this data point
        self.add_data_point(keyword, current_count)

        kw      = keyword.lower().strip()
        history = self._history.get(kw, [])

        if len(history) < 4:
            return None

        historical_counts = [count for _, count in history[:-1]]

        # Try Z-score first
        result = self.detect_spike_zscore(
            keyword, current_count, historical_counts
        )

        # If Z-score found nothing, try IQR
        if not result and len(historical_counts) >= 5:
            result = self.detect_spike_iqr(
                keyword, current_count, historical_counts
            )

        return result

    def check_multiple_keywords(
        self,
        keyword_counts: Dict[str, int],
    ) -> List[AnomalyPoint]:
        """
        Checks multiple keywords for anomalies at once.

        Args:
            keyword_counts: Dict of keyword → current count

        Returns:
            List of detected anomalies (sorted by severity)
        """
        anomalies = []

        for keyword, count in keyword_counts.items():
            result = self.check_keyword(keyword, count)
            if result:
                anomalies.append(result)

        # Sort by severity (highest first)
        anomalies.sort(key=lambda x: x.severity, reverse=True)

        if anomalies:
            logger.info(
                f"🚨 Detected {len(anomalies)} anomalies: "
                + ", ".join(
                    f"{a.keyword}({a.severity_label})"
                    for a in anomalies[:3]
                )
            )

        return anomalies


# Singleton instance
anomaly_detector = AnomalyDetector()
