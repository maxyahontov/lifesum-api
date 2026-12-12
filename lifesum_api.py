#!/usr/bin/env python3
"""Unofficial client for the Lifesum API (the one the iOS app talks to).

Zero dependencies, Python 3.9+. Not affiliated with or endorsed by Lifesum.
Use it only with your own account.

Library:
    from lifesum_api import Lifesum
    ls = Lifesum(token="...")            # or Lifesum.login(email, password)
    ls.diary("2026-12-12")
    ls.add_quick("2026-12-12", "breakfast", "Omelette, 2 eggs",
                 calories=220, protein=14.5, fat=17, carbs=1.5)

CLI:
    export LIFESUM_TOKEN=...             # see docs/TOKEN.md
    python3 lifesum_api.py diary 2026-12-12
    python3 lifesum_api.py search omelette --lang en --country us
    python3 lifesum_api.py add-quick 2026-12-12 breakfast "Omelette" 220 --protein 14.5 --fat 17 --carbs 1.5
    python3 lifesum_api.py add-food 2026-12-12 snack 17534736 --measurement-id 1 --amount 150
    python3 lifesum_api.py import entries.json
    python3 lifesum_api.py delete 10500000001
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from typing import Any, Optional

__version__ = "0.1.0"

API = "https://api.lifesum.com"
MEALS = ("breakfast", "lunch", "dinner", "snack")
# The API sits behind a WAF that rejects default library user agents
# (Python-urllib, curl, browsers). Any custom string works.
USER_AGENT = f"lifesum-api/{__version__} (+https://github.com/maxyahontov/lifesum-api)"


class LifesumError(Exception):
    def __init__(self, status: int, body: str, path: str):
        super().__init__(f"HTTP {status} on {path}: {body[:300]}")
        self.status, self.body, self.path = status, body, path


class Lifesum:
    def __init__(self, token: str, timeout: float = 30, user_agent: str = USER_AGENT):
        if token.lower().startswith("bearer "):
            token = token[7:]
        self.token = token.strip()
        self.timeout = timeout
        self.user_agent = user_agent

    # ---------- auth ----------
    @classmethod
    def login(cls, email: str, password: str, **kw: Any) -> "Lifesum":
        """Email + password login. Does not work for accounts created with
        Sign in with Apple / Google (they have no password)."""
        data = _request("POST", "/gatekeeper/v1/login/lifesum", None,
                        {"email": email, "password": password},
                        kw.get("user_agent", USER_AGENT), kw.get("timeout", 30))
        return cls(data["access_token"], **kw)

    def token_info(self) -> dict:
        """Decoded JWT claims (no signature check) - handy for the expiry."""
        payload = self.token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        return json.loads(base64.urlsafe_b64decode(payload))

    # ---------- low level ----------
    def request(self, method: str, path: str, body: Any = None) -> Any:
        return _request(method, path, self.token, body, self.user_agent, self.timeout)

    # ---------- diary ----------
    def diary(self, date: str) -> list[dict]:
        """All food tracked on a day (YYYY-MM-DD). Empty list if nothing."""
        data = self.request("GET", f"/food-tracker/v2/track/food/{date}")
        return (data or {}).get("data", [])

    def add_quick(self, date: str, meal: str, title: str, calories: float,
                  protein: float = 0, fat: float = 0, carbs: float = 0) -> dict:
        """Quick entry: a title with your own calories and macros (grams)."""
        _check_meal(meal)
        return self.request("POST", "/food-tracker/v2/track/quick", {
            "meal_date": _meal_date(date), "meal_type": meal, "title": title,
            "calories": calories, "protein": protein, "fat": fat, "carbs": carbs,
        })

    def add_food(self, date: str, meal: str, food_id: int | str, measurement_id: int,
                 amount: float = 1, servingsize_id: Optional[int] = None) -> dict:
        """Track a food from the Lifesum database.

        measurement_id / servingsize_id pick the unit; see docs/API.md.
        Common values: measurement_id=1 -> grams (amount = grams),
        measurement_id=2 -> a serving of the food (amount = number of servings).
        """
        _check_meal(meal)
        body = {"meal_date": _meal_date(date), "meal_type": meal, "food_id": str(food_id),
                "measurement_id": measurement_id, "amount": amount}
        if servingsize_id is not None:
            body["servingsize_id"] = servingsize_id
        return self.request("POST", "/food-tracker/v2/track/food", body)

    def delete(self, entry_id: int | str) -> None:
        """Delete a diary entry (food or quick) by the id from diary()."""
        self.request("DELETE", f"/food-tracker/v1/track/food/{entry_id}")

    # ---------- other reads ----------
    def search(self, query: str, lang: str = "en", country: str = "us") -> dict:
        q = urllib.parse.quote(query)
        return self.request("GET", f"/food-search/v1/foods/{lang}/{country}/{q}")

    def timeline(self, date: str) -> dict:
        """Water, exercise and a per-meal track count for a day."""
        return self.request("GET", f"/timeline/v2/date/{date}")

    def profile(self) -> dict:
        return self.request("GET", "/userprofile/v3/me")

    def settings(self) -> dict:
        return self.request("GET", "/usersettings/v1/settings")

    def streaks(self) -> dict:
        return self.request("GET", "/streaks/v1/streaks/dashboard")


# ---------- helpers ----------
def _request(method: str, path: str, token: Optional[str], body: Any,
             user_agent: str, timeout: float) -> Any:
    headers = {"accept": "application/json", "user-agent": user_agent,
               "x-request-id": str(uuid.uuid4()).upper()}
    data = None
    if body is not None:
        headers["content-type"] = "application/json"
        data = json.dumps(body).encode()
    if token:
        headers["authorization"] = f"Bearer {token}"
    req = urllib.request.Request(API + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        raise LifesumError(e.code, e.read().decode(errors="replace"), path) from None


def _meal_date(date: str) -> str:
    time.strptime(date, "%Y-%m-%d")  # validates
    return f"{date}T00:00:00Z"


def _check_meal(meal: str) -> None:
    if meal not in MEALS:
        raise ValueError(f"meal must be one of {MEALS}, got {meal!r}")


def nutrients(entry: dict) -> dict:
    """{'calories': .., 'protein': .., ...} from a diary entry."""
    return {n["key"]: n["value"] for n in entry.get("nutrients", [])}


# ---------- CLI ----------
def _print_diary(entries: list[dict]) -> None:
    tot = {"calories": 0.0, "protein": 0.0, "fat": 0.0, "carbs": 0.0}
    for e in sorted(entries, key=lambda e: MEALS.index(e["meal_type"]) if e["meal_type"] in MEALS else 9):
        n = nutrients(e)
        for k in tot:
            tot[k] += n.get(k, 0)
        print(f'{e["id"]:>12}  {e["meal_type"]:<9} {e["track_type"]:<5} {n.get("calories", 0):7.1f} kcal  '
              f'P {n.get("protein", 0):5.1f}  F {n.get("fat", 0):5.1f}  C {n.get("carbs", 0):5.1f}  {e["title"]}')
    print(f'{"":>12}  {"TOTAL":<15} {tot["calories"]:7.1f} kcal  P {tot["protein"]:5.1f}  '
          f'F {tot["fat"]:5.1f}  C {tot["carbs"]:5.1f}')


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Unofficial Lifesum API client")
    p.add_argument("--json", action="store_true", help="print raw JSON")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("login", help="email/password login, prints the token")
    s.add_argument("email")
    sub.add_parser("token", help="show token expiry")
    s = sub.add_parser("diary", help="food tracked on a day")
    s.add_argument("date")
    s = sub.add_parser("search", help="search the food database")
    s.add_argument("query")
    s.add_argument("--lang", default="en")
    s.add_argument("--country", default="us")
    s = sub.add_parser("add-quick", help="quick entry with own calories/macros")
    s.add_argument("date"); s.add_argument("meal", choices=MEALS); s.add_argument("title")
    s.add_argument("calories", type=float)
    s.add_argument("--protein", type=float, default=0)
    s.add_argument("--fat", type=float, default=0)
    s.add_argument("--carbs", type=float, default=0)
    s = sub.add_parser("add-food", help="track a database food")
    s.add_argument("date"); s.add_argument("meal", choices=MEALS); s.add_argument("food_id")
    s.add_argument("--measurement-id", type=int, required=True)
    s.add_argument("--servingsize-id", type=int)
    s.add_argument("--amount", type=float, default=1)
    s = sub.add_parser("import", help="bulk quick entries from a JSON file (see examples/)")
    s.add_argument("file")
    s = sub.add_parser("delete", help="delete diary entries by id")
    s.add_argument("ids", nargs="+")
    for name in ("timeline", "profile", "settings", "streaks"):
        s = sub.add_parser(name)
        if name == "timeline":
            s.add_argument("date")
    a = p.parse_args(argv)

    if a.cmd == "login":
        import getpass
        print(Lifesum.login(a.email, getpass.getpass("Password: ")).token)
        return 0

    token = os.environ.get("LIFESUM_TOKEN")
    if not token:
        p.error("set LIFESUM_TOKEN (see docs/TOKEN.md)")
    ls = Lifesum(token)
    out: Any = None
    if a.cmd == "token":
        c = ls.token_info()
        print("expires:", time.strftime("%Y-%m-%d %H:%M", time.localtime(c["exp"])))
        return 0
    if a.cmd == "diary":
        out = ls.diary(a.date)
        if not a.json:
            _print_diary(out); return 0
    elif a.cmd == "search":
        out = ls.search(a.query, a.lang, a.country)
        if not a.json:
            for f in out.get("food", [])[:25]:
                print(f'{f["id"]:>10}  {f["calories"]:>5} kcal/100  P {f["protein"]:<5} F {f["fat"]:<5} '
                      f'C {f["carbohydrates"]:<5} {f["title"]}' + (f' ({f["brand"]})' if f.get("brand") else ""))
            return 0
    elif a.cmd == "add-quick":
        out = ls.add_quick(a.date, a.meal, a.title, a.calories, a.protein, a.fat, a.carbs)
    elif a.cmd == "add-food":
        out = ls.add_food(a.date, a.meal, a.food_id, a.measurement_id, a.amount, a.servingsize_id)
    elif a.cmd == "import":
        rows = json.load(open(a.file, encoding="utf-8"))
        for r in rows:
            res = ls.add_quick(r["date"], r["meal"], r["title"], r["calories"],
                               r.get("protein", 0), r.get("fat", 0), r.get("carbs", 0))
            print(res["id"], r["date"], r["meal"], r["calories"], r["title"])
            time.sleep(0.3)
        return 0
    elif a.cmd == "delete":
        for i in a.ids:
            ls.delete(i); print("deleted", i)
        return 0
    elif a.cmd == "timeline":
        out = ls.timeline(a.date)
    else:
        out = getattr(ls, a.cmd)()
    if a.cmd in ("add-quick", "add-food") and not a.json:
        n = nutrients(out)
        print(f'{out["id"]}  {out["meal_type"]}  {n.get("calories", 0)} kcal  {out["title"]}')
        return 0
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except LifesumError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
