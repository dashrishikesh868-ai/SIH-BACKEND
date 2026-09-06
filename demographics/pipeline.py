"""
demographics/pipeline.py
--------------------------
The main demographics profiling orchestrator.
Combines bio parsing, age inference, gender inference,
location resolution, and interest clustering into
one clean end-to-end pipeline.

PRIVACY RULES (enforced here):
  ✅ Only inferred/estimated data is stored
  ✅ No actual names stored — only hashed IDs
  ✅ Only AGGREGATE statistics exposed via API
  ✅ All individual profiles stored with hashed IDs
  ✅ Confidence scores stored to flag low-quality inferences

FLOW:
  RawUserProfile (bio, username, location_raw, ...)
      │
      ▼
  [1] BioParser         → extract signals from bio text
      │
      ▼
  [2] AgeInferencer     → estimate age group
      │
      ▼
  [3] GenderInferencer  → estimate gender
      │
      ▼
  [4] LocationResolver  → resolve location string
      │
      ▼
  [5] InterestClusterer → assign to interest cluster
      │
      ▼
  [6] DemographicProfile → save to SQLite (anonymized)
"""

from datetime import datetime, timezone
from typing import List, Optional
from loguru import logger

from shared.schemas import RawUserProfile, DemographicProfile
from shared.security import generate_record_id
from demographics.bio_parser              import bio_parser
from demographics.models.age_inferencer   import age_inferencer
from demographics.models.gender_inferencer import gender_inferencer
from demographics.models.location_resolver import location_resolver
from demographics.models.interest_clusterer import interest_clusterer


class DemographicsPipeline:
    """
    End-to-end demographic profiling for social media users.

    Usage:
        pipeline = DemographicsPipeline()

        # Profile a single user
        profile = pipeline.profile_user(raw_user_profile)

        # Profile many users at once
        profiles = pipeline.profile_batch(list_of_raw_profiles)

        # Profile users from the database
        count = pipeline.profile_unprocessed_users(limit=100)
    """

    def __init__(self):
        """No models to load at init — all are lazy loaded."""
        logger.info("✅ DemographicsPipeline initialized")

    def profile_user(
        self,
        profile:   RawUserProfile,
        save_to_db: bool = True,
    ) -> DemographicProfile:
        """
        Runs full demographic profiling on one user profile.

        Args:
            profile:   RawUserProfile with bio, username, etc.
            save_to_db: Whether to save result to SQLite

        Returns:
            DemographicProfile with all inferred data

        Example:
            raw = RawUserProfile(
                user_id_hashed = "abc123...",
                platform       = "twitter",
                username       = "john_tech",
                bio            = "Software Engineer | he/him | NYC",
                location_raw   = "New York, USA",
            )
            profile = pipeline.profile_user(raw)
            print(profile.age_group)   # "25-34"
            print(profile.gender)      # "male"
            print(profile.country)     # "United States"
        """
        logger.debug(
            f"Profiling user: {profile.user_id_hashed[:12]}... "
            f"[{profile.platform}]"
        )

        # ── STEP 1: Parse the bio ─────────────────────────────
        bio_features = bio_parser.parse(
            profile.bio or ""
        )

        # ── STEP 2: Infer age group ───────────────────────────
        age_result = age_inferencer.infer(
            bio_features       = bio_features,
            account_created_at = getattr(profile, "account_created_at", None),
        )
        age_group      = age_result["age_group"]
        age_confidence = age_result["confidence"]

        # ── STEP 3: Infer gender ──────────────────────────────
        gender_result = gender_inferencer.infer(
            bio_features = bio_features,
            username     = profile.username,
        )
        gender            = gender_result["gender"]
        gender_confidence = gender_result["confidence"]

        # ── STEP 4: Resolve location ──────────────────────────
        # Try profile location first, then bio-extracted locations
        location_str = (
            profile.location_raw or
            (bio_features.locations_mentioned[0]
             if bio_features.locations_mentioned else "")
        )

        location_data = location_resolver.resolve(location_str)
        country      = location_data.get("country")
        city         = location_data.get("city")
        country_code = location_data.get("country_code")
        latitude     = location_data.get("latitude")
        longitude    = location_data.get("longitude")

        # ── STEP 5: Assign interest cluster ──────────────────
        # Combine occupation + interest keywords
        all_keywords = (
            bio_features.occupation_keywords +
            bio_features.interest_keywords
        )

        cluster_id    = None
        cluster_label = None

        if all_keywords:
            cluster_id, cluster_label = interest_clusterer.assign_user(
                all_keywords
            )

        # ── STEP 6: Build DemographicProfile ─────────────────
        demo_profile = DemographicProfile(
            record_id              = generate_record_id(),
            user_id_hashed         = profile.user_id_hashed,
            platform               = profile.platform,
            age_group              = age_group,
            age_confidence         = age_confidence,
            gender                 = gender,
            gender_confidence      = gender_confidence,
            country                = country,
            city                   = city,
            country_code           = country_code,
            primary_language       = (
                bio_features.languages_mentioned[0]
                if bio_features.languages_mentioned else None
            ),
            interest_cluster_id    = cluster_id,
            interest_cluster_label = cluster_label,
            profiled_at            = datetime.now(timezone.utc),
        )

        # ── STEP 7: Save to SQLite ────────────────────────────
        if save_to_db:
            self._save_to_db(demo_profile)

        logger.debug(
            f"Profile complete: "
            f"age={age_group}({age_confidence:.2f}) "
            f"gender={gender}({gender_confidence:.2f}) "
            f"country={country} "
            f"cluster={cluster_label}"
        )

        return demo_profile

    def profile_batch(
        self,
        profiles:   List[RawUserProfile],
        save_to_db: bool = True,
    ) -> List[DemographicProfile]:
        """
        Profiles a list of user profiles.

        After all individual profiles are done,
        runs clustering on ALL users together
        (more accurate than one-by-one clustering).

        Args:
            profiles:   List of RawUserProfile objects
            save_to_db: Save each profile to SQLite

        Returns:
            List of DemographicProfile objects
        """
        results = []
        total   = len(profiles)

        logger.info(f"👥 Profiling batch of {total} users...")

        for i, profile in enumerate(profiles, 1):
            try:
                result = self.profile_user(
                    profile,
                    save_to_db=save_to_db,
                )
                results.append(result)

                if i % 20 == 0 or i == total:
                    logger.info(
                        f"Progress: {i}/{total} users profiled"
                    )

            except Exception as e:
                logger.error(
                    f"Failed to profile user "
                    f"{profile.user_id_hashed[:12]}: {e}"
                )

        # ── Run batch clustering for better cluster quality ────
        if len(results) >= interest_clusterer.n_clusters:
            self._run_batch_clustering(results, save_to_db)

        logger.success(
            f"✅ Batch profiling complete: "
            f"{len(results)}/{total} users profiled"
        )

        return results

    def _run_batch_clustering(
        self,
        profiles:   List[DemographicProfile],
        save_to_db: bool,
    ) -> None:
        """
        Re-runs clustering on all profiled users together.
        This produces better cluster quality than
        assigning users one-by-one.
        """
        try:
            logger.info(
                f"Running batch clustering on "
                f"{len(profiles)} users..."
            )

            # We need to re-fetch keywords from DB
            # since DemographicProfile doesn't store keywords
            from database.db import SessionLocal
            from database.models import UserProfileDB

            db = SessionLocal()

            # Build keyword list per user
            user_keywords = []
            for profile in profiles:
                # Try to get bio from DB
                db_user = db.query(UserProfileDB).filter_by(
                    user_id_hashed=profile.user_id_hashed
                ).first()

                keywords = []
                if db_user and db_user.bio:
                    features = bio_parser.parse(db_user.bio)
                    keywords = (
                        features.occupation_keywords +
                        features.interest_keywords
                    )

                user_keywords.append({
                    "user_id":  profile.user_id_hashed,
                    "keywords": keywords,
                })

            db.close()

            # Run clustering
            cluster_results = interest_clusterer.cluster_users(
                user_keywords
            )

            if not cluster_results:
                return

            # Update cluster assignments in DB
            if save_to_db:
                db = SessionLocal()
                from database.models import DemographicProfileDB

                for cluster in cluster_results:
                    for user_id in cluster.member_ids:
                        db_profile = db.query(
                            DemographicProfileDB
                        ).filter_by(
                            user_id_hashed=user_id
                        ).first()

                        if db_profile:
                            db_profile.interest_cluster_id    = \
                                cluster.cluster_id
                            db_profile.interest_cluster_label = \
                                cluster.label

                db.commit()
                db.close()

                logger.success(
                    f"✅ Updated cluster assignments for "
                    f"{len(profiles)} users"
                )

        except Exception as e:
            logger.error(f"Batch clustering failed: {e}")

    def profile_unprocessed_users(
        self,
        limit: int = 100,
    ) -> int:
        """
        Finds users in the database who have been collected
        but not yet demographically profiled, then profiles them.

        Called periodically by the scheduler.

        Args:
            limit: Max users to process in one call

        Returns:
            Number of users successfully profiled
        """
        try:
            from database.db import SessionLocal
            from database.models import (
                UserProfileDB, DemographicProfileDB
            )

            db = SessionLocal()

            # Find user IDs that already have demographic profiles
            profiled_ids = db.query(
                DemographicProfileDB.user_id_hashed
            ).subquery()

            # Find users NOT yet profiled
            unprocessed = db.query(UserProfileDB).filter(
                ~UserProfileDB.user_id_hashed.in_(profiled_ids)
            ).limit(limit).all()

            db.close()

            if not unprocessed:
                logger.info("No unprocessed users found.")
                return 0

            logger.info(
                f"Found {len(unprocessed)} unprocessed users. "
                "Running demographic profiling..."
            )

            count = 0
            for db_user in unprocessed:
                try:
                    # Convert DB model to RawUserProfile schema
                    raw_profile = RawUserProfile(
                        user_id_hashed  = db_user.user_id_hashed,
                        platform        = db_user.platform,
                        username        = db_user.username,
                        bio             = db_user.bio,
                        location_raw    = db_user.location_raw,
                        follower_count  = db_user.follower_count,
                        following_count = db_user.following_count,
                        post_count      = db_user.post_count,
                        verified        = db_user.verified or False,
                    )

                    self.profile_user(raw_profile, save_to_db=True)
                    count += 1

                except Exception as e:
                    logger.error(
                        f"Failed to profile user "
                        f"{db_user.user_id_hashed[:12]}: {e}"
                    )

            logger.success(
                f"✅ Auto-profiled {count} users successfully"
            )
            return count

        except Exception as e:
            logger.error(
                f"profile_unprocessed_users failed: {e}"
            )
            return 0

    def _save_to_db(
        self, profile: DemographicProfile
    ) -> bool:
        """
        Saves a DemographicProfile to SQLite.
        Uses upsert logic (update if exists, insert if not).

        Args:
            profile: DemographicProfile to save

        Returns:
            True if saved successfully
        """
        try:
            from database.db import SessionLocal
            from database.models import DemographicProfileDB

            db = SessionLocal()

            # Check if profile already exists for this user
            existing = db.query(DemographicProfileDB).filter_by(
                user_id_hashed=profile.user_id_hashed
            ).first()

            if existing:
                # Update existing profile
                existing.age_group              = profile.age_group
                existing.age_confidence         = profile.age_confidence
                existing.gender                 = profile.gender
                existing.gender_confidence      = profile.gender_confidence
                existing.country                = profile.country
                existing.city                   = profile.city
                existing.country_code           = profile.country_code
                existing.primary_language       = profile.primary_language
                existing.interest_cluster_id    = profile.interest_cluster_id
                existing.interest_cluster_label = profile.interest_cluster_label
                existing.profiled_at            = profile.profiled_at
            else:
                # Insert new profile
                db_profile = DemographicProfileDB(
                    record_id              = profile.record_id,
                    user_id_hashed         = profile.user_id_hashed,
                    platform               = profile.platform,
                    age_group              = profile.age_group,
                    age_confidence         = profile.age_confidence,
                    gender                 = profile.gender,
                    gender_confidence      = profile.gender_confidence,
                    country                = profile.country,
                    city                   = profile.city,
                    country_code           = profile.country_code,
                    primary_language       = profile.primary_language,
                    interest_cluster_id    = profile.interest_cluster_id,
                    interest_cluster_label = profile.interest_cluster_label,
                    profiled_at            = profile.profiled_at,
                )
                db.add(db_profile)

            db.commit()
            return True

        except Exception as e:
            logger.error(
                f"Failed to save demographic profile: {e}"
            )
            return False

        finally:
            db.close()


# Module-level singleton
demographics_pipeline = DemographicsPipeline()
