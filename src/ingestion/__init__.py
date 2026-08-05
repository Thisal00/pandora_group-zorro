"""Dispatch, validation, and reporting for document ingestion."""

from .dispatcher import DocumentDispatcher, UnsupportedFormatError, dispatch_file
from .validator import DOMAIN_TERMS, count_domain_terms, validate_records

__all__ = [
    "DOMAIN_TERMS",
    "DocumentDispatcher",
    "UnsupportedFormatError",
    "count_domain_terms",
    "dispatch_file",
    "validate_records",
]

