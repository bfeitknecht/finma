"""Importers for Swiss banks and brokers. Each returns `finma.ledger.Transaction`s."""

from collections.abc import Callable

from finma.importers import findependent, postfinance
from finma.ledger import Transaction

# The `kind` of the API and of `finma import`.
IMPORTERS: dict[str, Callable[[str], list[Transaction]]] = {
    "camt053": postfinance.parse_camt053,
    "postfinance-csv": postfinance.parse_csv,
    "findependent": findependent.parse,
}
