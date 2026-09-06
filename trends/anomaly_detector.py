"""
trends/anomaly_detector.py
-----------------------------
Detects abnormal spikes in keyword frequency.

WHAT IS AN ANOMALY?
  Normal behavior: "#AI" mentioned 50-100 times per day
  Anomaly:         "#AI" suddenly mentioned 5000 times in 1 hour
  → This is an anomaly! Something unusual happened.

WHY DETECT ANOMALIES?
  - Breaking news events cause sudden spikes
  - Viral moments create unusual activity
  - Bot attacks can flood with fake trends
  - Detecting anomalies helps prioritize what to investigate

METHODS:
  1. IsolationForest (ML-based)
     → Scikit-learn algorithm
     → Treats anomalies as "isolated" points in data space
     → Works well with no prior assumptions

  2. Z-Score (statistical)
     → Measures how many standard deviations from mean
     → Z-score > 3 = anomaly (appears in < 0.3% of normal data)

  3. Simple Threshold (fallback)
     → If velocity > 500% → anomaly
     → Simple but always works
"""

from typing import List, Dict, Optional
from loguru import logger
from dataclasses import dataclass


@dataclass
class AnomalyPoint:
    """Represents a detected anomaly."""
    keyword:        str
    observed_value: float    # What we saw
    expected_value: float    # What we expected
    severity:       float    # How unusual (0-1)
    severity_label: str      # "low", "medium", "high", "critical"
    velocity:       float    # Growth rate %
    detected_at:    str      # ISO timestamp


class AnomalyDetector:
    """
    Detects unusual spikes in keyword frequency.

    Usage:
        detector = AnomalyDetector()
        anomalies = detector.detect(keyword_frequency_map)
        for anomaly in anomalies:
            print(f"ANOMALY: {anomaly.keyword} "
                  f"({anomaly.severity_label})")
    """

    def __init__(
        self,
        z_score_threshold:  float = 2.5,
        velocity_threshold: float = 300.0,
    ):
        """
        Args:
            z_score_threshold:  Z-score above this = anomaly (2.5 standard)
            velocity_threshold: Velocity % above this = anomaly
        """
        self.z_score_threshold  = z_score_threshold
        self.velocity_threshold = velocity_threshold

        # Try to import sklearn
        try:
            from sklearn.ensemble import IsolationForest
            self._sklearn_available = True
        except ImportError:
            self._sklearn_available = False
            logger.warning(
                "scikit-learn not installed. "
                "Using Z-score anomaly detection only.\n"
                "Run: pip install scikit-learn"
            )

        logger.info("AnomalyDetector initialized")

    def _severity_label(self, severity: float) -> str:
        """Converts numeric severity to label."""
        if severity >= 0.9:
            return "critical"
        elif severity >= 0.7:
            return "high"
        elif severity >= 0.5:
            return "medium"
        else:
            return "low"

    def _z_score_detection(
        self,
        frequency_map: Dict[str, int],
    ) -> List[str]:
        """
        Finds anomalies using Z-score statistical method.

        Z-score = (value - mean) / std_deviation
        If Z-score > threshold → anomaly

        Args:
            frequency_map: Dict of {keyword: frequency}

        Returns:
            List of anomalous keyword strings
        """
        if len(frequency_map) < 3:
            return []

        import statistics

        values = list(frequency_map.values())

        try:
            mean   = statistics.mean(values)
            stdev  = statistics.stdev(values)
        except statistics.StatisticsError:
            return []

        if stdev == 0:
            return []

        anomalous = []
        for keyword, freq in frequency_map.items():
            z_score = (freq - mean) / stdev
            if z_score > self.z_score_threshold:
                anomalous.append(keyword)

        return anomalous

    def _isolation_forest_detection(
        self,
        frequency_map: Dict[str, int],
    ) -> List[str]:
        """
        Uses IsolationForest ML algorithm to find anomalies.

        IsolationForest works by:
          1. Randomly partitioning the data
          2. Anomalies are "isolated" with fewer partitions needed
          3. Returns -1 for anomalies, 1 for normal points

        Args:
            frequency_map: Dict of {keyword: frequency}

        Returns:
            List of anomalous keyword strings
        """
        if not self._sklearn_available:
            return []

        if len(frequency_map) < 5:
            return []

        try:
            import numpy as np
            from sklearn.ensemble import IsolationForest

            keywords = list(frequency_map.keys())
            values   = np.array(
                list(frequency_map.values())
            ).reshape(-1, 1)

            # contamination = expected % of anomalies
            # 0.1 means we expect ~10% to be anomalies
            model = IsolationForest(
                contamination = 0.1,
                random_state  = 42,
            )
            predictions = model.fit_predict(values)

            # -1 = anomaly, 1 = normal
            anomalous = [
                keywords[i]
                for i, pred in enumerate(predictions)
                if pred == -1
            ]

            return anomalous

        except Exception as e:
            logger.error(f"IsolationForest failed: {e}")
            return []

    def detect(
        self,
        keyword_data: List[Dict],
    ) -> List[AnomalyPoint]:
        """
        Main detection function. Finds anomalous trending keywords.

        Args:
            keyword_data: List of dicts, each with:
              - keyword:        str
              - frequency:      int (current count)
              - prev_frequency: int (previous window count)
              - velocity:       float (growth rate %)

        Returns:
            List of AnomalyPoint for detected anomalies

        Example:
            data = [
                {"keyword": "#ai",    "frequency": 100,
                 "prev_frequency": 90, "velocity": 11.0},
                {"keyword": "#crash", "frequency": 5000,
                 "prev_frequency": 10, "velocity": 49900.0},
            ]
            anomalies = detector.detect(data)
            # Returns: [AnomalyPoint(keyword="#crash", severity="critical")]
        """
        from datetime import datetime

        if not keyword_data:
            return []

        # Build frequency map for statistical methods
        freq_map = {
            d["keyword"]: d.get("frequency", 0)
            for d in keyword_data
        }

        # ── Method 1: Z-score ─────────────────────────────────
        z_anomalies = set(self._z_score_detection(freq_map))

        # ── Method 2: IsolationForest ─────────────────────────
        if self._sklearn_available:
            iso_anomalies = set(
                self._isolation_forest_detection(freq_map)
            )
        else:
            iso_anomalies = set()

        # ── Method 3: Velocity threshold ──────────────────────
        velocity_anomalies = set(
            d["keyword"] for d in keyword_data
            if abs(d.get("velocity", 0)) > self.velocity_threshold
        )

        # Union of all detected anomalies
        all_anomalies = (
            z_anomalies | iso_anomalies | velocity_anomalies
        )

        if not all_anomalies:
            logger.debug("No anomalies detected")
            return []

        # ── Build AnomalyPoint objects ─────────────────────────
        results = []
        values  = list(freq_map.values())

        import statistics
        try:
            mean  = statistics.mean(values) if values else 0
            stdev = statistics.stdev(values) if len(values) > 1 else 1
        except Exception:
            mean  = 0
            stdev = 1

        for item in keyword_data:
            keyword = item["keyword"]
            if keyword not in all_anomalies:
                continue

            freq    = item.get("frequency", 0)
            prev    = item.get("prev_frequency", 0)
            velocity = item.get("velocity", 0.0)

            # Compute severity (0-1)
            # Based on how many std devs above mean
            if stdev > 0:
                z = (freq - mean) / stdev
                severity = min(z / 10.0, 1.0)
            else:
                severity = 0.5

            severity = max(0.0, min(severity, 1.0))

            results.append(AnomalyPoint(
                keyword        = keyword,
                observed_value = float(freq),
                expected_value = float(mean),
                severity       = round(severity, 4),
                severity_label = self._severity_label(severity),
                velocity       = velocity,
                detected_at    = datetime.utcnow().isoformat(),
            ))

        # Sort by severity
        results.sort(key=lambda x: x.severity, reverse=True)

        logger.info(
            f"Detected {len(results)} anomalies out of "
            f"{len(keyword_data)} keywords"
        )

        return results


# Singleton instance
anomaly_detector = AnomalyDetector()
