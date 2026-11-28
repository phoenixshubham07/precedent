"""Process-wide singletons: the dataset, corpus and ledger are built once."""

from __future__ import annotations

from functools import lru_cache

from precedent.corpus import Corpus
from precedent.data import load_dataset
from precedent.ledger import Ledger


@lru_cache(maxsize=1)
def corpus() -> Corpus:
    return Corpus.from_dataset(load_dataset())


@lru_cache(maxsize=1)
def ledger() -> Ledger:
    return Ledger(corpus())
