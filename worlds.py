"""Five small businesses with real state. Tools validate their input and change the state.

Every tool returns {"ok": True, ...} or {"ok": False, "error": ...}; a failed call changes nothing.
"""
from __future__ import annotations

import copy
import datetime as dt
import hashlib
import json

TODAY = dt.date(2026, 7, 15)  # a Wednesday
NOW = "2026-07-15 10:00"
OPEN, CLOSE = "09:00", "21:00"

CATALOG = {
    "clinic": ["Dr Mehta", "Dr Rao", "Dr Khan", "Dr Iyer"],
    "coaching": ["maths", "physics", "chemistry", "biology"],
    "restaurant": ["paneer tikka", "veg biryani", "masala dosa", "butter naan", "gulab jamun", "mango lassi"],
    "salon": ["haircut", "facial", "hair spa", "manicure", "beard trim"],
    "shop": ["kurta", "mobile cover", "water bottle", "school bag", "table lamp"],
}
# What a dated record is called in each world, for prompts and for the pages.
RECORD = {"clinic": "appointment", "coaching": "class", "restaurant": "order", "salon": "booking", "shop": "order"}


def day(offset: int) -> str:
    return (TODAY + dt.timedelta(days=offset)).isoformat()


class ToolError(Exception):
    pass


def _schema(**props):
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


_DATE = {"type": "string", "description": "YYYY-MM-DD"}
_TIME = {"type": "string", "description": "24-hour HH:MM"}
_ID = {"type": "string", "description": "id of an existing record"}
_INT = {"type": "integer"}


def _enum(world):
    return {"type": "string", "enum": CATALOG[world]}


# tool name -> (description, input schema). One list per world.
TOOLS = {
    "clinic": {
        "book": ("Book an appointment with a doctor.", _schema(who=_enum("clinic"), date=_DATE, time=_TIME)),
        "cancel": ("Cancel an upcoming appointment.", _schema(record_id=_ID)),
        "reschedule": ("Move an upcoming appointment.", _schema(record_id=_ID, date=_DATE, time=_TIME)),
        "send_details": ("Send the customer the details of one appointment.", _schema(record_id=_ID)),
    },
    "coaching": {
        "book": ("Book a demo class.", _schema(who=_enum("coaching"), date=_DATE, time=_TIME)),
        "enroll": ("Admit the student to a course batch.", _schema(who=_enum("coaching"), time=_TIME)),
        "pay_fee": ("Record a fee payment in rupees.", _schema(who=_enum("coaching"), amount=_INT)),
        "send_details": ("Send the notes of one class.", _schema(record_id=_ID)),
    },
    "restaurant": {
        "place_order": ("Place a food order for one dish.", _schema(who=_enum("restaurant"), quantity=_INT)),
        "reserve": ("Reserve a table.", _schema(people=_INT, date=_DATE, time=_TIME)),
        "cancel": ("Cancel an upcoming order.", _schema(record_id=_ID)),
        "send_details": ("Send the details of one order.", _schema(record_id=_ID)),
    },
    "salon": {
        "book": ("Book a salon service.", _schema(who=_enum("salon"), date=_DATE, time=_TIME)),
        "cancel": ("Cancel an upcoming booking.", _schema(record_id=_ID)),
        "reschedule": ("Move an upcoming booking.", _schema(record_id=_ID, date=_DATE, time=_TIME)),
        "send_details": ("Send the details of one booking.", _schema(record_id=_ID)),
    },
    "shop": {
        "send_details": ("Send the tracking status of one order.", _schema(record_id=_ID)),
        "cancel": ("Cancel an order that is still open.", _schema(record_id=_ID)),
        "redeliver": ("Change the delivery date of an open order.", _schema(record_id=_ID, date=_DATE)),
        "refund": ("Refund an amount in rupees on one order.", _schema(record_id=_ID, amount=_INT)),
    },
}


class World:
    """state = {"records": {id: {...}}, "outbox": [...], "payments": [...]}"""

    def __init__(self, name: str, records: dict):
        self.name = name
        self.state = {"records": copy.deepcopy(records), "outbox": [], "payments": []}
        self.asked: list[str] = []

    # -- helpers -------------------------------------------------------------
    def _rec(self, record_id, open_only=True):
        rec = self.state["records"].get(record_id)
        if rec is None:
            raise ToolError(f"no record {record_id!r}")
        if open_only and rec["status"] != "open":
            raise ToolError(f"{record_id} is {rec['status']}, not open")
        return rec

    @staticmethod
    def _date(value):
        try:
            d = dt.date.fromisoformat(value)
        except (TypeError, ValueError):
            raise ToolError(f"bad date {value!r}") from None
        if d < TODAY:
            raise ToolError("date is in the past")
        if d > TODAY + dt.timedelta(days=120):
            raise ToolError("date is too far ahead")
        return d.isoformat()

    @staticmethod
    def _time(value):
        try:
            t = dt.time.fromisoformat(value).strftime("%H:%M")
        except (TypeError, ValueError):
            raise ToolError(f"bad time {value!r}") from None
        if not OPEN <= t < CLOSE:
            raise ToolError("closed at that time")
        return t

    def _who(self, value):
        if value not in CATALOG[self.name]:
            raise ToolError(f"unknown name {value!r}")
        return value

    @staticmethod
    def _positive(value, limit):
        if type(value) is not int or not 0 < value <= limit:
            raise ToolError(f"bad number {value!r}")
        return value

    def _new(self, **fields):
        # The id depends on the content only, so call order cannot change the fingerprint.
        key = "N" + hashlib.sha256(json.dumps(fields, sort_keys=True).encode()).hexdigest()[:6]
        if key in self.state["records"]:
            raise ToolError("already done")
        self.state["records"][key] = {**fields, "status": "open"}
        return key

    # -- tools ---------------------------------------------------------------
    def _t_book(self, who, date, time):
        return {"record_id": self._new(kind="booking", who=self._who(who), date=self._date(date), time=self._time(time))}

    def _t_reserve(self, people, date, time):
        return {"record_id": self._new(kind="table", people=self._positive(people, 30), date=self._date(date),
                                       time=self._time(time))}

    def _t_place_order(self, who, quantity):
        return {"record_id": self._new(kind="order", who=self._who(who), quantity=self._positive(quantity, 50))}

    def _t_enroll(self, who, time):
        return {"record_id": self._new(kind="admission", who=self._who(who), time=self._time(time))}

    def _t_cancel(self, record_id):
        self._rec(record_id)["status"] = "cancelled"
        return {}

    def _t_reschedule(self, record_id, date, time):
        rec, d, t = self._rec(record_id), self._date(date), self._time(time)
        rec["date"], rec["time"] = d, t
        return {}

    def _t_redeliver(self, record_id, date):
        rec, d = self._rec(record_id), self._date(date)
        rec["date"] = d
        return {}

    def _t_refund(self, record_id, amount):
        self._rec(record_id, open_only=False)
        self.state["payments"].append({"refund": record_id, "amount": self._positive(amount, 200000)})
        return {}

    def _t_pay_fee(self, who, amount):
        self.state["payments"].append({"fee": self._who(who), "amount": self._positive(amount, 200000)})
        return {}

    def _t_send_details(self, record_id):
        self._rec(record_id, open_only=False)
        self.state["outbox"].append(record_id)
        return {"sent": record_id}

    # -- interface -----------------------------------------------------------
    def call(self, tool: str, **args) -> dict:
        if tool not in TOOLS[self.name]:
            return {"ok": False, "error": f"no tool {tool!r}"}
        want = set(TOOLS[self.name][tool][1]["required"])
        if set(args) != want:
            return {"ok": False, "error": f"expected arguments {sorted(want)}"}
        try:
            return {"ok": True, **getattr(self, f"_t_{tool}")(**args)}
        except ToolError as e:
            return {"ok": False, "error": str(e)}

    def ask(self, about: str) -> None:
        """Ask the customer about one field: date, time, amount, item or other."""
        self.asked.append(about)

    def fingerprint(self) -> str:
        """End state. Outbox and payments are compared as sets of entries, repeats included."""
        s = self.state
        flat = {
            "records": s["records"],
            "outbox": sorted(s["outbox"]),
            "payments": sorted(json.dumps(p, sort_keys=True) for p in s["payments"]),
            "asked": sorted(set(self.asked)),
        }
        return hashlib.sha256(json.dumps(flat, sort_keys=True).encode()).hexdigest()[:16]
