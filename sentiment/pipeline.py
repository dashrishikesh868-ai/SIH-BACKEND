"""
sentiment/pipeline.py
----------------------
The main sentiment analysis orchestrator.
Combines ALL 4 models into one clean end-to-end pipeline.

FLOW:
  Input text
      │
      ▼
  [1] TextPreprocessor   → clean text (remove URLs, emojis→text, etc.)
      │
      ▼
  [2] SarcasmDetector    → is it sarcastic? (True/False + confidence)
      │
      ▼
  [3] PolarityClassifier  → positive / negative / neutral
      │    ↑ if sarcasm detected (> 0.75) → FLIP polarity!
      ▼
  [4] EmotionClassifier   → joy, anger, anxiety, excitement, sadness...
      │
      ▼
  [5] StanceClassifier    → supportive / against / neutral
      │
      ▼
  [6] SentimentResult     → save to SQLite/Supabase + return to caller

WHY SAVE TO DB?
  Every analysis result is stored in SQLite / Supabase database.
  This lets us:
    - Show historical sentiment charts over time
    - Calculate aggregate statistics
    - Build the sentiment timeline on the dashboard
"""

from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from loguru import logger

from shared.schemas import SentimentResult, RawPost
from shared.security import generate_record_id
from sentiment.preprocessor import preprocessor
from sentiment.models.polarity_model import polarity_classifier
from sentiment.models.emotion_model import emotion_classifier
from sentiment.models.sarcasm_model import sarcasm_detector
from sentiment.models.stance_model import stance_classifier
from shared.constants import SARCASM_FLIP_THRESHOLD


class SentimentPipeline:
    """
    End-to-end sentiment analysis pipeline.

    Combines preprocessing, sarcasm detection, polarity,
    emotion, and stance models into a single easy call.

    Usage:
        pipeline = SentimentPipeline()

        # Analyze a single text
        result = pipeline.analyze_text(
            text="This is amazing!",
            post_id="post_123",
            platform="twitter"
        )

        # Analyze a full RawPost object
        result = pipeline.analyze_post(raw_post)

        # Analyze many posts at once
        results = pipeline.analyze_batch(list_of_raw_posts)
    """

    def __init__(self) -> None:
        """
        Pipeline is ready immediately.
        Individual AI models load lazily upon first use.
        """
        logger.info("✅ SentimentPipeline initialized")

    def analyze_text(
        self,
        text: str,
        post_id: str = "manual",
        platform: str = "unknown",
        save_to_db: bool = True,
    ) -> SentimentResult:
        """
        Analyzes a single piece of text through the full pipeline.

        Args:
            text:       Raw text to analyze (will be cleaned first)
            post_id:    ID of the post (for database linking)
            platform:   Platform name (twitter, reddit, etc.)
            save_to_db: Whether to save result to database

        Returns:
            SentimentResult Pydantic object with complete analysis fields
        """
        logger.debug(f"Analyzing: '{text[:60]}...' [platform={platform}]")

        # ── STEP 1: Preprocess ────────────────────────────────
        clean_text = preprocessor.clean(text)
        if not clean_text:
            clean_text = text  # Fallback to raw text if cleaning returns blank

        # ── STEP 2: Sarcasm Detection ─────────────────────────
        sarcasm_result = sarcasm_detector.detect(clean_text)
        is_sarcastic: bool = bool(sarcasm_result.get("is_sarcastic", False))
        sarcasm_confidence: float = float(sarcasm_result.get("confidence", 0.0))

        if is_sarcastic:
            logger.debug(f"Sarcasm detected (confidence={sarcasm_confidence:.2f})")

        # ── STEP 3: Polarity Classification ───────────────────
        polarity_result = polarity_classifier.predict(clean_text)
        polarity: str = polarity_result["label"]
        polarity_score: float = float(polarity_result["polarity_score"])

        # KEY RULE: If sarcasm is strong (> SARCASM_FLIP_THRESHOLD) → FLIP polarity!
        if is_sarcastic and sarcasm_confidence > SARCASM_FLIP_THRESHOLD:
            original_polarity = polarity
            if polarity == "positive":
                polarity = "negative"
                polarity_score = -abs(polarity_score if polarity_score != 0 else 0.8)
            elif polarity == "negative":
                polarity = "positive"
                polarity_score = abs(polarity_score if polarity_score != 0 else 0.8)
            logger.debug(
                f"Polarity flipped due to sarcasm: {original_polarity} → {polarity}"
            )

        # ── STEP 4: Emotion Detection ─────────────────────────
        emotion_result = emotion_classifier.predict(clean_text)
        primary_emotion: str = emotion_result["primary_emotion"]
        emotions: Dict[str, float] = emotion_result["emotion_scores"]

        # ── STEP 5: Stance Detection ──────────────────────────
        stance_result = stance_classifier.predict(
            clean_text,
            polarity=polarity,
            polarity_score=polarity_score,
        )
        stance: str = stance_result["stance"]
        stance_score: float = float(stance_result["score"])

        # ── STEP 6: Build SentimentResult ─────────────────────
        result = SentimentResult(
            record_id=generate_record_id(),
            post_id=post_id,
            platform=platform,
            polarity=polarity,
            polarity_score=polarity_score,
            emotions=emotions,
            primary_emotion=primary_emotion,
            stance=stance,
            stance_score=stance_score,
            is_sarcastic=is_sarcastic,
            sarcasm_confidence=sarcasm_confidence,
            analyzed_at=datetime.now(timezone.utc),
            model_version="1.0",
        )

        # ── STEP 7: Save to Database ──────────────────────────
        if save_to_db:
            self._save_to_db(result)

        logger.debug(
            f"Analysis complete: polarity={polarity} "
            f"emotion={primary_emotion} "
            f"stance={stance} "
            f"sarcasm={is_sarcastic}"
        )

        return result

    def analyze_post(
        self,
        post: RawPost,
        save_to_db: bool = True,
    ) -> SentimentResult:
        """
        Analyzes a full RawPost object.

        Args:
            post:       RawPost object from data ingestion
            save_to_db: Whether to save result to database
        """
        return self.analyze_text(
            text=post.content,
            post_id=post.post_id,
            platform=post.platform,
            save_to_db=save_to_db,
        )

    def analyze_batch(
        self,
        posts: List[RawPost],
        save_to_db: bool = True,
    ) -> List[SentimentResult]:
        """
        Analyzes a list of RawPost objects sequentially.

        Args:
            posts:      List of RawPost objects
            save_to_db: Save each result to database
        """
        results: List[SentimentResult] = []
        total = len(posts)

        logger.info(f"🧠 Analyzing batch of {total} posts...")

        for i, post in enumerate(posts, 1):
            try:
                result = self.analyze_post(post, save_to_db=save_to_db)
                results.append(result)

                if i % 10 == 0 or i == total:
                    logger.info(f"Progress: {i}/{total} posts analyzed")

            except Exception as e:
                logger.error(f"Failed to analyze post {post.post_id}: {e}")

        logger.success(
            f"✅ Batch analysis complete: {len(results)}/{total} posts analyzed"
        )
        return results

    def analyze_texts_batch(
        self,
        items: List[Dict[str, Any]],
        save_to_db: bool = True,
    ) -> List[SentimentResult]:
        """
        Analyzes a list of raw text + metadata dicts.
        Used by the API endpoint for bulk text analysis.

        Args:
            items:      List of dicts with keys: text, post_id, platform
            save_to_db: Save each result to database
        """
        results: List[SentimentResult] = []
        for item in items:
            try:
                result = self.analyze_text(
                    text=item.get("text", ""),
                    post_id=item.get("post_id", "manual"),
                    platform=item.get("platform", "unknown"),
                    save_to_db=save_to_db,
                )
                results.append(result)
            except Exception as e:
                logger.error(f"Batch item analysis failed: {e}")

        return results

    def _save_to_db(self, result: SentimentResult) -> bool:
        """
        Saves a SentimentResult to the SQLite / Supabase database.
        Implements upsert logic by post_id.
        """
        try:
            from database.db import SessionLocal
            from database.models import SentimentResultDB

            db = SessionLocal()

            # Check if this post was already analyzed
            existing = (
                db.query(SentimentResultDB)
                .filter_by(post_id=result.post_id)
                .first()
            )

            if existing:
                # Update existing record
                existing.platform = result.platform
                existing.polarity = result.polarity
                existing.polarity_score = result.polarity_score
                existing.emotions = result.emotions
                existing.primary_emotion = result.primary_emotion
                existing.stance = result.stance
                existing.stance_score = result.stance_score
                existing.is_sarcastic = result.is_sarcastic
                existing.sarcasm_confidence = result.sarcasm_confidence
                existing.analyzed_at = result.analyzed_at
                existing.model_version = result.model_version
            else:
                # Insert new record
                db_record = SentimentResultDB(
                    record_id=result.record_id,
                    post_id=result.post_id,
                    platform=result.platform,
                    polarity=result.polarity,
                    polarity_score=result.polarity_score,
                    emotions=result.emotions,
                    primary_emotion=result.primary_emotion,
                    stance=result.stance,
                    stance_score=result.stance_score,
                    is_sarcastic=result.is_sarcastic,
                    sarcasm_confidence=result.sarcasm_confidence,
                    analyzed_at=result.analyzed_at,
                    model_version=getattr(result, "model_version", "1.0.0"),
                )
                db.add(db_record)

            db.commit()
            return True

        except Exception as e:
            logger.error(f"Failed to save sentiment result to DB: {e}")
            return False

        finally:
            db.close()


# Module-level singleton — one pipeline instance for the entire application
sentiment_pipeline = SentimentPipeline()

__all__ = ["SentimentPipeline", "sentiment_pipeline"]
