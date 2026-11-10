# -*- coding: utf-8 -*-
"""
Shared Configuration Across All Pipeline Stages
================================================
This file contains settings shared by stage0, stage1, and stage2.
Edit this file once, and all stages inherit the settings.

Author: Alex Dickerson
Created: 2025-11-17
"""

import os
import decouple

# ============================================================================
# CREDENTIALS
# ============================================================================
# WRDS username - preferably set as environment variable
# Set in your shell: export WRDS_USERNAME="your_id"
#
# If not set as environment variable, fallback to hardcoded default:
# WRDS_USERNAME = os.getenv("WRDS_USERNAME", "your_wrds_username")
WRDS_USERNAME = decouple.config("WRDS_USERNAME")

# ============================================================================
# SHARED OUTPUT SETTINGS
# ============================================================================
OUTPUT_FORMAT = "parquet"  # Options: "parquet" (recommended), "csv"

# ============================================================================
# TRACE DATABASE SELECTION
# ============================================================================
# Which TRACE datasets to process across all stages
# Options: "enhanced", "standard", "144a"
#
# TRACE Standard starts on 2024-10-01. A date window that ends before then
# (the default Jan-Feb 2024 sample, for example) has no Standard trades, so
# Standard is left out of every stage instead of failing with no rows.
from datetime import date as _date

from settings import get_end_date

TRACE_STANDARD_START = _date(2024, 10, 1)
TRACE_MEMBERS = ["enhanced", "standard", "144a"]
if get_end_date() < TRACE_STANDARD_START:
    TRACE_MEMBERS.remove("standard")

# ============================================================================
# STAGE-SPECIFIC OUTPUT SETTINGS
# ============================================================================
# Stage 0: Error plot generation (WARNING: Can take VERY long to run)
STAGE0_OUTPUT_FIGURES = True  # Set to False to skip error plots for faster processing

# Stage 1: Always generates reports and figures (no config needed)
# Stage 1 outputs are essential for data quality assessment and always produced

# ============================================================================
# USAGE INSTRUCTIONS
# ============================================================================
# This file lives in src/. Each stage imports it from its location in src/:
#
#   # In src/stage0/ or src/stage1/ files:
#   sys.path.insert(0, str(Path(__file__).parent.parent))  # adds src/ to path
#   from config import WRDS_USERNAME, OUTPUT_FORMAT, TRACE_MEMBERS, STAGE0_OUTPUT_FIGURES
#
# This ensures single source of truth for shared settings across all stages.
