from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any

# Back-compat: jaribu kuchota nativestr kama ilivyokuwa zamani,
# vinginevyo tumia fallback ndogo iliyo salama.
try:
    # mfano: from redis._compat import nativestr (au package nyingine)
    from ..helpers import nativestr  # type: ignore[attr-defined]
except (ModuleNotFoundError, ImportError, AttributeError):  # no blind except

    def nativestr(x: Any) -> str:
        """
        Fallback ya kubadilisha bytes->str kwa utf-8 bila kuvunja.
        Kwa strings/repr za kawaida, hurudisha str kama ilivyo.
        """
        if isinstance(x, bytes):
            return x.decode("utf-8", "replace")
        return str(x)


def list_to_dict(a_list: Sequence[Sequence[Any]]) -> dict[str, str]:
    """
    Badilisha list ya pair-tuples -> dict ya str->str, ukitumia nativestr.
    Mfano input: [[b'k', b'v'], [b'a', b'b']]
    """
    out: dict[str, str] = {}
    for pair in a_list:
        if not pair:
            continue
        k = nativestr(pair[0])
        v = nativestr(pair[1]) if len(pair) > 1 else ""
        out[k] = v
    return out


def parse_range(response: Iterable[Sequence[Any]], **_: Any) -> list[tuple[int, float]]:
    """
    Parse TS.RANGE/TS.REVRANGE response:
    Input item: [timestamp, value] (bytes/str/int, bytes/str/float)
    Output: list[(ts:int, value:float)]
    """
    out: list[tuple[int, float]] = []
    for r in response:
        ts = int(r[0])
        val = float(r[1])
        out.append((ts, val))
    return out


def _first_key(d: dict[str, Any]) -> str:
    # Kwa stable sorting: chukua key ya kwanza (tunajua kila dict ina key 1)
    return next(iter(d.keys()))


def parse_m_range(response: Iterable[Sequence[Any]]) -> list[dict[str, list[Any]]]:
    """
    Parse TS.MRANGE/TS.MREVRANGE response:
      item = [key, labels, samples]
        key: bytes/str
        labels: [[k, v], ...]
        samples: [[ts, val], ...]
    Output item: {key: [labels_dict, range_list]}
    Kisha sorted kwa key ili iwe deterministic.
    """
    res: list[dict[str, list[Any]]] = []
    for item in response:
        key = nativestr(item[0])
        labels = list_to_dict(item[1])
        samples = parse_range(item[2])
        res.append({key: [labels, samples]})
    return sorted(res, key=_first_key)


def parse_get(response: Sequence[Any] | None) -> tuple[int, float] | None:
    """
    Parse TS.GET:
      response None au [ts, value]
    Output: (ts:int, value:float) au None
    """
    if not response:
        return None
    return int(response[0]), float(response[1])


def parse_m_get(response: Iterable[Sequence[Any]]) -> list[dict[str, list[Any | None]]]:
    """
    Parse TS.MGET:
      item = [key, labels, latest] ambapo latest ni None au [ts, value]
    Output item: {key: [labels_dict, ts|None, value|None]}
    Sorted kwa key ili iwe deterministic.
    """
    res: list[dict[str, list[Any | None]]] = []
    for item in response:
        key = nativestr(item[0])
        labels = list_to_dict(item[1])
        latest = item[2]
        if not latest:
            res.append({key: [labels, None, None]})
        else:
            ts = int(latest[0])
            val = float(latest[1])
            res.append({key: [labels, ts, val]})
    return sorted(res, key=_first_key)


__all__ = [
    "nativestr",
    "list_to_dict",
    "parse_range",
    "parse_m_range",
    "parse_get",
    "parse_m_get",
]
