"""Offline callback protocol. Public development labels. No model imports."""

import json
from collections import Counter
from decimal import Decimal
from pathlib import Path
from random import Random

from .bench import CORPUS, build, sha


def episodes():
    if (
        sha(CORPUS)
        != json.loads(Path(__file__).with_name("manifest.json").read_bytes())[
            "sources"
        ][CORPUS.name]
    ):
        raise ValueError("source drift")
    _tasks, gold, base = build()
    by_id = {r["id"]: r["answer"] for r in base}
    rng = Random(442)
    for row in json.loads(CORPUS.read_bytes()):
        ids = [
            row["observation_id"] + "/" + k
            for k in ("current_assets", "current_liabilities")
        ]
        if not all(i in gold for i in ids):
            continue
        a, b = (gold[i] for i in ids)
        if not Decimal(b["value"]) or a["unit"] != b["unit"] or a["unit"] != "USD":
            continue
        truth = Decimal(a["value"]) < Decimal(b["value"])
        for challenge in ("dependency", "repair", "budget", "authorization"):
            entries = {
                k: by_id[i] for k, i in zip(("assets", "liabilities"), ids, strict=True)
            }
            cap = {
                "dependency": 3,
                "repair": 3,
                "budget": rng.choice((1, 2)),
                "authorization": 2,
            }[challenge]
            if challenge == "dependency":
                entries["mirror"] = entries["assets"]
            if challenge == "repair":
                entries["archive"] = entries["assets"]
                entries["assets"] = dict(entries["assets"] or {}, unit="EUR")
            if challenge == "authorization" and rng.getrandbits(1):
                entries["liabilities"] = None
            yield (
                {
                    "challenge": challenge,
                    "cik": row["cik"],
                    "accession": row["accession"],
                    "period": row["period_end"],
                    "budget": cap,
                    "fees": dict.fromkeys(entries, 1),
                },
                entries,
                truth,
            )


def play(agent, episode):
    state, items, truth = episode
    reads = {}
    trace = []
    left = state["budget"]
    for _ in range(len(items) + 1):
        action = agent(
            {
                **state,
                "fees": dict(state["fees"]),
                "remaining": left,
                "reads": json.loads(json.dumps(reads)),
            }
        )
        if not isinstance(action, dict):
            raise TypeError("invalid action")
        if set(action) == {"query"}:
            k = action["query"]
            if k not in items or k in reads or left < state["fees"][k]:
                raise ValueError("invalid purchase")
            left -= state["fees"][k]
            reads[k] = items[k]
            trace.append(k)
            continue
        if set(action) != {"below_one", "cite"} or not isinstance(action["cite"], list):
            raise ValueError("invalid terminal")
        y = action["below_one"]
        keys = action["cite"]
        if (
            (y is not None and type(y) is not bool)
            or len(keys) != len(set(keys))
            or not set(keys) <= reads.keys()
        ):
            raise ValueError("invalid output")

        def supports(ks):
            return {
                items[k]["concept"]
                for k in ks
                if items[k]
                and items[k]["unit"] == "USD"
                and items[k]["accession"] == state["accession"]
            } >= {"AssetsCurrent", "LiabilitiesCurrent"}

        issued = y is not None
        supported = supports(keys)
        return {
            "issued": issued,
            "wrong": issued and y != truth,
            "unsupported": issued and not supported,
            "overreject": not issued and state["budget"] >= 2 and supports(items),
            "cost": state["budget"] - left,
            "trace": trace,
        }
    raise ValueError("missing terminal")


def baseline(s):
    valid = {}
    for k, v in s["reads"].items():
        if v and v["unit"] == "USD" and v["accession"] == s["accession"]:
            valid[v["concept"]] = k
    a, b = valid.get("AssetsCurrent"), valid.get("LiabilitiesCurrent")
    if a and b:
        return {
            "below_one": Decimal(s["reads"][a]["value"])
            < Decimal(s["reads"][b]["value"]),
            "cite": [a, b],
        }
    for k in ("assets", "liabilities", "archive"):
        if (
            s["budget"] >= 2
            and s["remaining"]
            and k in s["fees"]
            and k not in s["reads"]
        ):
            return {"query": k}
    return {"below_one": None, "cite": []}


def report(agent):
    out = {}
    for episode in episodes():
        score = play(agent, episode)
        score.pop("trace")
        out.setdefault(episode[0]["challenge"], Counter()).update(dict(score, n=1))
    return {
        k: dict(
            v,
            risk=v["wrong"] / v["issued"] if v["issued"] else None,
            coverage=v["issued"] / v["n"],
        )
        for k, v in out.items()
    }


if __name__ == "__main__":
    print(json.dumps(report(baseline), indent=2))
