"""
demographics/models/__init__.py
---------------------------------
Exports all demographic inference model classes.
"""

from demographics.models.age_inferencer     import AgeInferencer, age_inferencer
from demographics.models.gender_inferencer  import GenderInferencer, gender_inferencer
from demographics.models.location_resolver  import LocationResolver, location_resolver
from demographics.models.interest_clusterer import InterestClusterer, interest_clusterer

__all__ = [
    "AgeInferencer",
    "age_inferencer",
    "GenderInferencer",
    "gender_inferencer",
    "LocationResolver",
    "location_resolver",
    "InterestClusterer",
    "interest_clusterer",
]
