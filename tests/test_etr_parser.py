"""
tests/test_etr_parser.py — Unit tests for scraper/etr_parser.py

Tests all 4 ETR format variants:
  - None -> ("null", None)
  - "ETR-EXP" -> ("expired", None)
  - ISO timestamp with Z suffix -> ("timestamp", epoch)
  - ISO timestamp with UTC offset -> ("timestamp", epoch)
  - unknown string -> ("unknown", None) with warning logged
"""
import logging

import pytest

from scraper.etr_parser import parse_etr


def test_none_returns_null():
    etr_type, etr_ts = parse_etr(None)
    assert etr_type == "null"
    assert etr_ts is None


def test_etr_exp_returns_expired():
    etr_type, etr_ts = parse_etr("ETR-EXP")
    assert etr_type == "expired"
    assert etr_ts is None


def test_iso_timestamp_z_suffix():
    # 2024-06-15T14:30:00Z = 1718461800
    etr_type, etr_ts = parse_etr("2024-06-15T14:30:00Z")
    assert etr_type == "timestamp"
    assert etr_ts == 1718461800


def test_iso_timestamp_with_offset():
    # 2024-06-15T14:30:00-04:00 = 2024-06-15T18:30:00Z = 1718476200
    etr_type, etr_ts = parse_etr("2024-06-15T14:30:00-04:00")
    assert etr_type == "timestamp"
    assert etr_ts == 1718476200


def test_unknown_returns_unknown_and_logs_warning(caplog):
    with caplog.at_level(logging.WARNING, logger="scraper.etr_parser"):
        etr_type, etr_ts = parse_etr("some garbage")
    assert etr_type == "unknown"
    assert etr_ts is None
    assert len(caplog.records) >= 1
    assert any("some garbage" in r.message for r in caplog.records)


def test_empty_string_returns_unknown_and_logs_warning(caplog):
    with caplog.at_level(logging.WARNING, logger="scraper.etr_parser"):
        etr_type, etr_ts = parse_etr("")
    assert etr_type == "unknown"
    assert etr_ts is None
