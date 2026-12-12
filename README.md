# lifesum-api

Unofficial Python client and API reference for [Lifesum](https://lifesum.com): read your
food diary, search the food database, add and delete entries — from scripts, not the app.

Lifesum has no public API. Everything here was reverse-engineered from the iOS app's
traffic in December 2026 and tested against a live account. **Not affiliated with
Lifesum.** Use it with your own account only; Lifesum may change the API at any time.

- **Zero dependencies**, one file: [`lifesum_api.py`](lifesum_api.py), Python 3.9+.
- **API reference:** [`docs/API.md`](docs/API.md) — endpoints, request bodies, responses.
- **Getting a token:** [`docs/TOKEN.md`](docs/TOKEN.md) — email/password, or capture from
  the app with mitmproxy (works for Sign in with Apple / Google accounts).

## What works

| | Endpoint |
|---|---|
| Read a day's diary | `GET /food-tracker/v2/track/food/{date}` |
| Add a quick entry (own kcal / protein / fat / carbs) | `POST /food-tracker/v2/track/quick` |
| Add a database food (grams, servings, generic serving sizes) | `POST /food-tracker/v2/track/food` |
| Delete an entry | `DELETE /food-tracker/v1/track/food/{id}` |
| Search foods | `GET /food-search/v1/foods/{lang}/{country}/{query}` |
| Water / exercise timeline, profile, settings, streaks | see [API.md](docs/API.md) |
| Email + password login | `POST /gatekeeper/v1/login/lifesum` |

## Quick start

```sh
git clone https://github.com/maxyahontov/lifesum-api && cd lifesum-api
export LIFESUM_TOKEN=...                      # docs/TOKEN.md

python3 lifesum_api.py token                  # token expiry
python3 lifesum_api.py diary 2026-12-12
python3 lifesum_api.py search "greek yogurt"
python3 lifesum_api.py add-quick 2026-12-12 lunch "Soup 200 ml" 80 --protein 3 --fat 4 --carbs 7
python3 lifesum_api.py add-food 2026-12-12 snack 17534736 --measurement-id 1 --amount 150   # 150 g
python3 lifesum_api.py import examples/entries.json   # bulk quick entries
python3 lifesum_api.py delete 10500000001
```

```
 10500000001  breakfast quick   220.0 kcal  P  14.5  F  17.0  C   1.5  Omelette, 2 eggs
 10500000002  lunch     quick    80.0 kcal  P   3.0  F   4.0  C   7.0  Soup 200 ml
              TOTAL             300.0 kcal  P  17.5  F  21.0  C   8.5
```

Add `--json` before the command for raw API output.

## As a library

```python
from lifesum_api import Lifesum, nutrients

ls = Lifesum(token="...")              # or Lifesum.login("you@example.com", "password")
for e in ls.diary("2026-12-12"):
    print(e["meal_type"], e["title"], nutrients(e)["calories"])

ls.add_quick("2026-12-12", "dinner", "Chicken thigh 200 g",
             calories=316, protein=33.6, fat=20.4, carbs=0)
```

## Moving data from another tracker

Quick entries keep your numbers exactly, so moving a diary from another app is a matter
of producing a JSON list like [`examples/entries.json`](examples/entries.json) —
`date`, `meal` (`breakfast` / `lunch` / `dinner` / `snack`), `title`, `calories`,
`protein`, `fat`, `carbs` — and running `import`. That's how this was first used: two
days of a YAZIO diary moved into Lifesum, totals matching to 0.1 kcal.

## Notes

- The API rejects default user agents (`Python-urllib`, `curl`, browsers) with `403`;
  the client sends its own.
- Tokens from the mobile app are valid for 90 days.
- The weekly export endpoint used by older projects
  (`/food-tracker/v1/export/week/…`) is gone (`404`). For a full data export use
  account.lifesum.com → "Export my data".

## Related

- [zwisler-a/lifesum-mcp](https://github.com/zwisler-a/lifesum-mcp),
  [dhardtke/lifesum-export](https://github.com/dhardtke/lifesum-export) — weekly export
  (read-only), source of the login endpoint.

Pull requests with more endpoints (water, weight, exercise, recipes) are welcome.

## License

MIT
