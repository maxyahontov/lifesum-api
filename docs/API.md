# Lifesum API reference (unofficial)

Reverse-engineered from the Lifesum iOS app (24.1.x) in December 2026. Lifesum has no
public API and can change any of this without notice.

## Basics

| | |
|---|---|
| Base URL | `https://api.lifesum.com` |
| Auth | `Authorization: Bearer <JWT>` (see [TOKEN.md](TOKEN.md)) |
| Body | JSON, `Content-Type: application/json` |
| User-Agent | **required to be non-default.** The API sits behind a WAF that answers `403` to `Python-urllib/*`, `curl/*` and plain browser user agents. Any custom string (e.g. `my-app/1.0`) works. |

No other headers are needed. The iOS app also sends `client-version`, `x-client-platform`,
`x-timezone`, `x-device-id`, `x-request-id` — all optional.

Responses: `401` = bad or expired token, `403` = blocked user agent, `204` = empty day.

Dates are `YYYY-MM-DD`. When writing, `meal_date` is midnight UTC of the diary day:
`"2026-12-12T00:00:00Z"`. `meal_type` is one of `breakfast`, `lunch`, `dinner`, `snack`.

---

## Auth

### `POST /gatekeeper/v1/login/lifesum`
Email + password login. Accounts created with Sign in with Apple / Google have no
password and can't use this.

```json
{"email": "you@example.com", "password": "..."}
```
→ `200 {"access_token": "<JWT>", ...}`, wrong credentials → `401`.

Tokens taken from the iOS app live **90 days**; tokens from the account website live
about 48 hours.

---

## Food diary

### `GET /food-tracker/v2/track/food/{date}`
Everything tracked on a day. `204` with an empty body if nothing.

```json
{"data": [
  {
    "id": "10500000001",              // entry id - use it for DELETE
    "title": "Croissant",
    "meal_type": "breakfast",
    "track_type": "food",             // "food" (database) or "quick"
    "image_url": "",
    "nutrients": [                    // for the eaten amount
      {"key": "calories", "value": 238.2, "unit": "kcal"},
      {"key": "carbs", "value": 21.96, "unit": "g"},
      {"key": "fat", "value": 15.3, "unit": "g"},
      {"key": "protein", "value": 3.24, "unit": "g"},
      {"key": "net_carbs", ...}, {"key": "fiber", ...}, {"key": "sugar", ...},
      {"key": "saturated_fat", ...}, {"key": "unsaturated_fat", ...},
      {"key": "cholesterol", "unit": "mg"}, {"key": "sodium", "unit": "mg"},
      {"key": "potassium", "unit": "mg"}
    ],
    "items": [{
      "id": "10500000001",
      "food": {"id": "12345678", "title": "...", "brand": "...", "category_id": 7, "verified": false},
      "serving": {"measurement": "serving", "amount": 1, "base_amount": 60, "base_unit": "grams",
                  "servings_name": "One croissant"},
      "nutrients": [...],
      "base_nutrients": [...],        // per 100 g / 100 ml
      "units": [                      // units you can track this food in
        {"measurement_id": 2, "servingsize_id": null, "name": "One croissant", "grams": 60, "is_current": true},
        {"measurement_id": 1, "servingsize_id": null, "name": "g", "grams": 1, "is_current": false},
        ...
      ]
    }]
  }
]}
```

### `POST /food-tracker/v2/track/quick`
Quick entry: own title, calories and macros. Stored exactly as sent.

```json
{
  "meal_date": "2026-12-12T00:00:00Z",
  "meal_type": "lunch",
  "title": "Soup 200 ml",
  "calories": 80,
  "protein": 3,
  "fat": 4,
  "carbs": 7
}
```
→ `200`, the new entry in the same shape as in the diary (`track_type: "quick"`).

### `POST /food-tracker/v2/track/food`
Track a food from the Lifesum database.

```json
{
  "meal_date": "2026-12-12T00:00:00Z",
  "meal_type": "breakfast",
  "food_id": "17534736",             // Greek yogurt, nonfat (Fage)
  "measurement_id": 2,
  "amount": 1,
  "servingsize_id": 5854             // "container", from serving_sizes; omit for grams/own serving
}
```

How the unit is chosen (verified):

| `measurement_id` | `servingsize_id` | `amount` means |
|---|---|---|
| `1` | – | grams (`amount: 100` = 100 g) |
| `2` | – | the food's own serving (`pcstext` / `pcsingram` in search results) |
| `2` | id | a generic serving size from `serving_sizes` in search results (e.g. "Tablespoon", "Standard serving") |
| `3`, `4`, `5`, `6` … | – | ml, cl, dl, tsp … (liquids) |

The `units` array of a tracked entry lists every valid combination for that food.

→ `200`, the new entry.

### `DELETE /food-tracker/v1/track/food/{entry_id}`
Deletes a diary entry, both `food` and `quick`. Note **v1** in the path. → `204`.

---

## Food database

### `GET /food-search/v1/foods/{lang}/{country}/{query}`
`lang` / `country` are two-letter codes and change ranking and the local database
(`en/us`, `ru/ru`, `de/de` …). The query is URL-encoded.

```json
{
  "food": [{
    "id": 17534736, "title": "Greek yogurt, nonfat", "brand": "Fage", "verified": true,
    "calories": 52, "protein": 10.13, "carbohydrates": 2.9, "fat": 0,   // per 100 g
    "fiber": 0, "sugar": 0, "saturatedfat": 0, "unsaturatedfat": 0,
    "sodium": 0, "potassium": 0, "cholesterol": 0,
    "categoryid": 35, "category": "Yogurts",
    "pcsingram": 0, "pcstext": "",            // the food's own serving, if it has one
    "gramsperserving": 227, "servingcategory": 121, "mlingram": 0, ...
  }],
  "serving_sizes": [                         // oid = servingsize_id for tracking
    {"oid": 689, "name": "cup", "proportion": 227, ...},
    {"oid": 5854, "name": "container", "proportion": 150, ...}
  ]
}
```

Nutrients in search results are per 100 g. `verified: true` marks foods checked by Lifesum.

---

## Other reads

| Endpoint | What |
|---|---|
| `GET /timeline/v2/date/{date}` | water, exercise (incl. Apple Health), track counts per meal |
| `GET /userprofile/v3/me` | profile: height, start/target weight, loss per week, units … |
| `GET /usersettings/v1/settings` | app settings: reminders, diary widgets, habit trackers |
| `GET /streaks/v1/streaks/dashboard` | streaks |
| `POST /v2/sync/check`, `POST /v2/sync/read?limit=200` | the app's legacy sync (not needed for the diary) |

## Seen but not documented yet

- `POST /timeline/v2/date` — writes timeline items (water, exercise).
- `GET /v2/accounts/userfiles/{date}/…`, `POST /v2/sync/update`.

## Gone

- `GET /food-tracker/v1/export/week/{monday}` (weekly CSV/PDF export used by older
  projects) returns `404` as of December 2026. The account website
  (account.lifesum.com → "Export my data") now gives a ZIP of CSV files instead.
