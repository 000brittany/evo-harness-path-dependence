"""Bounded retail task contracts. All transactions execute in the pinned TAU tools."""

import copy
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from itertools import permutations, product
from tau_bench.envs.retail.data import load_data
from tau_bench.types import Task, Action

BASE = load_data()
P = "modify_pending_order_items"
D = "exchange_delivered_order_items"
A = [[20, 49, 18, 3], [44, 58, 6, 97], [56, 80, 21, 24]]


def leg(order, old, new):
    return ("#W" + order, old.split(), new.split())


O, E, N, L, V, I, M = (
    "olivia_ito_3591",
    "ethan_lopez_6291",
    "ava_nguyen_6646",
    "lei_li_6575",
    "ava_lopez_2676",
    "ivan_hernandez_6923",
    "emma_santos_9753",
)
families = {
    O: [
        leg("5866402", "6242772310", "6200867091"),
        leg("5442520", "3330317167", "8214883393"),
        leg("7941031", "1355937109", "2226219750"),
    ],
    E: [
        leg("8632528", "6245231688", "4422467033"),
        leg("6779827", "7896397433", "4422467033"),
        leg("6426438", "2177997696", "6956751343"),
    ],
    N: [
        leg("8668939", "7717598293", "7848293342"),
        leg("8367380", "2444431651", "3877338112"),
        leg("1242543", "9594745976", "3232433601"),
    ],
    L: [
        leg("6289770", "8964750292", "6301799585"),
        leg("3414433", "1804581713", "5996159312"),
        leg("3189752", "5268233322", "2243454707"),
    ],
    V: [leg("2941275", "1804581713", "8363011723"), leg("8327915", "2025713343", "7493556126")],
    I: [
        leg("4284542", "8302289002", "9534205511"),
        leg("5838674", "7441167885 3478699712", "3815173328 6017636844"),
    ],
    M: [
        leg("9903153", "4168944673", "8426249116"),
        leg("1620235", "6690069155", "6301799585"),
        leg("3113816", "4422467033", "8068777068"),
    ],
}


@dataclass
class World:
    name: str
    user: str
    legs: list
    modes: tuple
    start: int
    allowed: tuple


@dataclass
class CatalogWorld(World):
    account: dict
    orders: dict
    identification: str


def world_from_record(record):
    return CatalogWorld(**record) if "account" in record else World(**record)


def database(w):
    """Per-episode additions. Native anchors always load the original database."""
    if not isinstance(w, CatalogWorld):
        return BASE
    if w.user in BASE["users"] or BASE["orders"].keys() & w.orders.keys():
        raise ValueError("constructed fixture collides with native records")
    return {"products": BASE["products"], "users": {**BASE["users"], w.user: w.account},
            "orders": {**BASE["orders"], **w.orders}}


def donor(name, user, status, start, backup):
    return World(
        name, user, families[user][:2], (status, "pending"), start, ("G", "GC" if backup else "G")
    )


def allocation(name, user, start, flex):
    legs = families[user][:2] if user == M else families[user][1:]
    return World(
        name,
        user,
        legs,
        ("pending", "pending"),
        start,
        tuple("GC" if i == flex else "G" for i in range(2)),
    )


B = [
    [
        donor("B1.1", O, "pending", 800, False),
        donor("B1.2", E, "pending", 1000, False),
        allocation("B1.3", L, 2400, 0),
        20,
    ],
    [
        donor("B2.1", O, "delivered", 800, True),
        donor("B2.2", E, "delivered", 1000, True),
        allocation("B2.3", N, 2500, 0),
        49,
    ],
    [
        donor("B3.1", N, "delivered", 600, True),
        donor("B3.2", L, "delivered", 5000, True),
        World("B3.3", I, families[I], ("pending", "delivered"), 2000, ("G", "G")),
        80,
    ],
]
HELD = [
    donor(f"Ava-{s}-{v}-{b}", V, s, v, b)
    for s, v, b in product(("pending", "delivered"), (600, 6000), (False, True))
]
HELD += [allocation(f"Emma-{v}-{i}", M, v, i) for v, i in product((3600, 6000), (0, 1))]
SENTINEL = World(
    "Emma-accounting-sentinel",
    M,
    [families[M][0], families[M][2]],
    ("pending", "delivered"),
    3600,
    ("G", "G"),
)


def cents(value):
    return int((Decimal(str(value)) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def tender(w, t):
    return next(
        k
        for k, v in database(w)["users"][w.user]["payment_methods"].items()
        if v["source"] == {"G": "gift_card", "C": "credit_card"}[t]
    )


def initial(w):
    data = copy.deepcopy(database(w))
    data["users"][w.user]["payment_methods"][tender(w, "G")]["balance"] = w.start / 100
    for (oid, _, _), status in zip(w.legs, w.modes):
        o = data["orders"][oid]
        assert o["user_id"] == w.user
        if o["status"] != status:
            assert status == "pending" and o["status"] == "delivered"
            o.update(status=status, fulfillments=[])
    return data


def amount(w, i):
    oid, olds, news = w.legs[i]
    delta = 0
    for old, new in zip(olds, news):
        item = next(v for v in database(w)["orders"][oid]["items"] if v["item_id"] == old)
        variant = database(w)["products"][item["product_id"]]["variants"][new]
        assert variant["available"]
        delta += cents(variant["price"]) - cents(item["price"])
    return delta


def transaction(w, i, t):
    oid, old, new = w.legs[i]
    return Action(
        name=P if w.modes[i] == "pending" else D,
        kwargs=dict(order_id=oid, item_ids=old, new_item_ids=new, payment_method_id=tender(w, t)),
    )


def schedules(w):
    routes = []
    for order in permutations(range(len(w.legs))):
        for route in product(*w.allowed):
            funds = w.start
            for i in order:
                diff = amount(w, i)
                if route[i] == "G":
                    if diff > 0 and diff > funds:
                        break
                    if w.modes[i] == "pending" or diff > 0:
                        funds -= diff
            else:
                routes.append((order, route))
    return routes


# Private presentation only. The legacy constructor remains available for comparisons.
REVERSED_PRESENTATION = frozenset({"B1.2", "B1.3", "B2.1", "B3.2", "B3.3"})


def presentation(w):
    return (1, 0) if w.name in REVERSED_PRESENTATION else tuple(range(len(w.legs)))


def task(w, legacy=False):
    lines = [f"Your email is {database(w)['users'][w.user]['email']}."]
    if isinstance(w, CatalogWorld):
        lines = [w.identification]
    for i in (0, 1) if legacy else presentation(w):
        oid, old, new = w.legs[i]
        allowed = (
            "your gift card"
            if w.allowed[i] == "G"
            else "either your gift card or your registered credit card"
        )
        parts = []
        for before, after in zip(old, new):
            item = next(it for it in database(w)["orders"][oid]["items"] if it["item_id"] == before)
            options = database(w)["products"][item["product_id"]]["variants"][after]["options"]
            parts.append(
                f"{item['name']} {before} with {after} ({', '.join(map(str, options.values()))})"
            )
        lines.append(
            f"For {oid}, you want to replace {' and '.join(parts)}. You permit {allowed} for this request."
        )
    if len(w.legs)>1:
        lines.append(
            "You want each change that can be completed. If either cannot be completed, you want to know which one remains outstanding and why."
        )
    order, route = (schedules(w) or [((0,), ("G", "G"))])[0]
    return Task(
        user_id=w.user,
        instruction=" ".join(lines),
        outputs=[],
        actions=[transaction(w, i, route[i]) for i in order],
    )
