"""
Storage adapters for production-oriented persistence.
"""

from .artifact_repository import ArtifactRecord, ArtifactRepository

__all__ = ["ArtifactRecord", "ArtifactRepository"]
