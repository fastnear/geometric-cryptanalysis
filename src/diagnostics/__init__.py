"""
Geometric Signature Analysis (GSA) - Diagnostics Module
========================================================

Public-key-only ECDSA diagnostic toolkit for detecting implementation vulnerabilities.

This module provides a frozen API (v1.0.0) following semantic versioning:
- MAJOR version for incompatible API changes
- MINOR version for backwards-compatible functionality additions
- PATCH version for backwards-compatible bug fixes

All analysis is strictly public-key-only (no private keys used or required).

Core Components:
    SECP256K1Analyzer: Production vulnerability detector for secp256k1 signatures
    FalsificationFramework: Statistical testing framework with rigorous controls
    SignalExplorer: Parameter space gradient exploration
    IterationEngine: Autonomous technique refinement

Example:
    >>> from src.diagnostics import SECP256K1Analyzer
    >>> analyzer = SECP256K1Analyzer()
    >>> analyzer.load_signatures_from_file("signatures.csv")
    >>> report = analyzer.run_full_analysis()
    >>> print(report['summary']['verdict'])  # PASS/FAIL/WARN

Frozen API v1.0.0 - Breaking changes will increment major version.
"""

__version__ = '1.0.0'
__author__ = 'GSA Team'
__license__ = 'Apache-2.0'

# Core diagnostic classes
from .secp256k1_analyzer import SECP256K1Analyzer, SECP256K1_N, SECP256K1_P
from .falsification import (
    FalsificationFramework,
    FalsificationTest,
    VerdictType,
    TestResult
)
from .signal_explorer import SignalExplorer
from .iteration_engine import IterationEngine

# Public API exports
__all__ = [
    # Core analyzers
    'SECP256K1Analyzer',

    # Constants
    'SECP256K1_N',
    'SECP256K1_P',

    # Falsification framework
    'FalsificationFramework',
    'FalsificationTest',
    'VerdictType',
    'TestResult',

    # Advanced tools
    'SignalExplorer',
    'IterationEngine',

    # Metadata
    '__version__'
]
