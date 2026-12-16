"""Lectura de parquet solo con DuckDB (`gronestats/web_bundle/parquet_io.py`): la API desplegada no instala pyarrow, y aquí se contrasta con pyarrow y pandas."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
import pytest

from gronestats.web_bundle.parquet_io import count_duplicated_keys, parquet_columns, read_parquet_frame


@pytest.fixture
def path(tmp_path: Path) -> Path:
    target = tmp_path / "t.parquet"
    pd.DataFrame({"a": [1, 1, 2, 2, 2], "b": ["x", "x", "y", "z", "z"], "c": [0.5, None, 1.5, 2.5, 3.5]}).to_parquet(target, index=False)
    return target


def test_the_column_names_come_in_file_order_like_pyarrow(path: Path) -> None:
    assert parquet_columns(path) == pq.read_schema(path).names == ["a", "b", "c"]


def test_a_path_with_a_quote_still_opens(tmp_path: Path) -> None:
    target = tmp_path / "o'higgins.parquet"
    pd.DataFrame({"a": [1]}).to_parquet(target, index=False)

    assert parquet_columns(target) == ["a"]
    assert read_parquet_frame(target)["a"].tolist() == [1]


def test_the_duplicated_keys_are_counted_like_pandas(path: Path) -> None:
    frame = pd.read_parquet(path)

    assert count_duplicated_keys(path, ("a", "b")) == int(frame[["a", "b"]].duplicated().sum()) == 2
    assert count_duplicated_keys(path, ("a",)) == int(frame[["a"]].duplicated().sum()) == 3
    assert count_duplicated_keys(path, ("c",)) == 0


def test_empty_keys_are_equal_to_each_other_like_in_pandas(tmp_path: Path) -> None:
    target = tmp_path / "nulls.parquet"
    frame = pd.DataFrame({"k": [None, None, "a"], "n": [None, None, 1.0]})
    frame.to_parquet(target, index=False)

    assert count_duplicated_keys(target, ("k", "n")) == int(frame.duplicated().sum()) == 1


def test_the_frame_has_the_same_values_as_pandas_and_respects_the_requested_columns(path: Path) -> None:
    expected = pd.read_parquet(path)

    pd.testing.assert_frame_equal(read_parquet_frame(path), expected, check_dtype=False)
    assert read_parquet_frame(path, ["c", "a"]).columns.tolist() == ["c", "a"]
