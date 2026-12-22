# Lab 2, Part B: A Real Data API and Nested JSON (Open-Meteo)

## Objective

Call a real data API, pass query parameters, and extract values from a **nested JSON** response. Part A used a practice API with simple, flat data. Real APIs return objects inside objects and lists inside those, so being able to locate a value in the structure is the skill that lets an automation pass the right data to its next step.

**Tool used:** Bruno (API client)
**API used:** Open-Meteo Forecast API, `https://api.open-meteo.com/v1/forecast` (free tier, no account or key needed)
**Locations:** Nairobi (`latitude=-1.2864`, `longitude=36.8172`) and Ngong Hills, a trail-running location
**Screenshots:** in the `screenshots/` folder of this directory (files 08 to 12).

---

## Requests and results

| # | Request | Method | Key parameters | Status | What it demonstrates |
|---|---|---|---|---|---|
| 8 | Nairobi current weather | GET | `latitude=-1.2864`, `longitude=36.8172`, `current=temperature_2m,relative_humidity_2m,wind_speed_10m`, `timezone=Africa/Nairobi` | **200 OK** | Live measurements in a nested `current` object |
| 9 | Nairobi 3-day forecast | GET | Request 8 plus `daily=temperature_2m_max,temperature_2m_min,precipitation_sum`, `forecast_days=3` | **200 OK** | Daily data returned as parallel lists |
| 10 | Ngong Hills forecast | GET | Same as Request 9 with the coordinates of Ngong Hills | **200 OK** | The same call reused for a different place |
| 11 | Bad latitude | GET | `latitude=999` | **400 Bad Request** | A value outside the allowed range |
| 12 | Missing latitude | GET | `latitude` removed, `longitude` kept | **400 Bad Request** | A required parameter that is missing |

---

## How the API works

### The query parameters

| Parameter | Purpose | Required? |
|---|---|---|
| `latitude`, `longitude` | Where to get the weather for | **Yes** |
| `current` | Which live measurements to return | No |
| `daily` | Which per-day summaries to return | No |
| `forecast_days` | How many days of forecast (default 7) | No |
| `timezone` | The time zone for timestamps; the default is GMT. It is **required whenever `daily` is requested** | Only with `daily` |
| `temperature_unit` | Celsius (default) or Fahrenheit | No |

Parameters go after the `?` in the URL and are joined with `&`. Bruno's Params tab builds that string for me, and I can see it in the URL bar.

### The shape of the response

The response is JSON with some top-level fields and two kinds of nested block. An outline (values shortened):

```json
{
  "latitude": -1.28,
  "longitude": 36.82,
  "elevation": ...,
  "timezone": "Africa/Nairobi",
  "utc_offset_seconds": 10800,
  "current_units": { "temperature_2m": "°C", "wind_speed_10m": "km/h", ... },
  "current": { "time": "...", "temperature_2m": ..., "relative_humidity_2m": ..., "wind_speed_10m": ... },
  "daily_units": { ... },
  "daily": {
    "time": ["day 1", "day 2", "day 3"],
    "temperature_2m_max": [..., ..., ...],
    "temperature_2m_min": [..., ..., ...],
    "precipitation_sum": [..., ..., ...]
  }
}
```

Two features are worth remembering:

1. **Units are returned separately.** `current_units` and `daily_units` say what each number means, so I read them instead of assuming Celsius or km/h.
2. **Daily data comes as parallel lists, not a list of day-objects.** The first date goes with the first maximum, the first minimum and the first rain total, and so on. To turn this into "one record per day" an automation has to line the lists up by position (index 0 with index 0, index 1 with index 1).

---

## JSON path practice

A path uses a dot to step into an object and `[0]` to pick an item from a list. Lists start counting at **0**, so the second item is `[1]`.

| Question | Path or answer |
|---|---|
| Path to the current temperature (Request 8) | `current.temperature_2m` |
| Path to the unit of that temperature | `current_units.temperature_2m` |
| Current temperature in Nairobi | **19.3 °C** |
| Path to current wind speed, and its unit | `current.wind_speed_10m` and `current_units.wind_speed_10m` |
| Current wind speed in Nairobi | **12.7 km/h** |
| Path to the date of the **second** forecast day (Request 9) | `daily.time[1]` |
| Path to **tomorrow's** maximum temperature | `daily.temperature_2m_max[1]` |
| Path to **tomorrow's** minimum temperature | `daily.temperature_2m_min[1]` |
| Tomorrow's forecast in Nairobi | **maximum 24.6, minimum 15.5** (°C) |
| Path to total rain expected on **day 3** | `daily.precipitation_sum[2]` |
| Path to the elevation of the location | `elevation` (a top-level field) |
| Elevation of Nairobi | **1,671 m** |
| Elevation of Ngong Hills | **about 2,370 m** |

**Why index 1 means tomorrow:** index 0 is today, index 1 is tomorrow, and index 2 is the day after. Forgetting that lists start at 0 is a common cause of off-by-one errors in automations.

---

## Comparing Nairobi and Ngong Hills

I sent the same request for both places, changing only the latitude and longitude.

| Measure | Nairobi | Ngong Hills |
|---|---|---|
| Elevation | 1,671 m | about 2,370 m (roughly 700 m higher) |
| Relative humidity | 74% | 78% |
| Current temperature | 19.3 °C | 14.6 °C (4.7 °C cooler) |

**What the comparison shows:**

- **Elevation:** Ngong Hills sits roughly 700 metres above the city. Higher ground is usually cooler, and its conditions can differ from the city centre, which matters when planning a run.
- **Humidity:** slightly higher at Ngong Hills (78% against 74%).
- **Temperature:** Ngong Hills was **4.7 °C cooler** (14.6 °C against 19.3 °C). That fits the expected pattern, because air temperature typically falls by roughly 6 to 7 °C for every 1,000 m of height, so about 700 m of extra elevation predicts a drop of around 4 to 5 °C.
- **Caveat:** the two readings came from separate requests, so the times may differ slightly, and the figures come from a weather model's grid cell, not from a station on the hill.

The key point is that only the coordinates changed. The request, the parameters and the response structure stayed the same, so one automation can serve many locations by swapping those two values.

---

## Units

The response reports its units in `current_units` and `daily_units` (°C, km/h and mm by default). The API can return other units, for example with `temperature_unit=fahrenheit`, so an automation should either read those fields or set the unit explicitly in every request. Comparing two numbers that are in different units gives confident but wrong results, so this is worth doing even when the default seems obvious.

---

## Error handling: breaking the request on purpose

| Test | Status | Message returned |
|---|---|---|
| First attempt at Request 8 (no coordinates reached the API) | **400** | `Provide latitude and longitude, or a bounding_box.` |
| Request 11: `latitude=999` | **400** | `Latitude must be in range of -90 to 90°. Given: 999.0.` |
| Request 12: `latitude` removed, `longitude` kept | **400** | `Parameter 'latitude' and 'longitude' must have the same number of elements` |

Each response was JSON with `"error": true` and a `reason` field.

**What I learned from these:**

- All three are **4xx** errors, which means the problem is in my request. An automation should **log the reason and stop (or alert someone), not retry**, because sending the same bad request again would fail again.
- A **5xx** error would be different: it means the server has a problem, so retrying with a delay makes sense.
- **Different mistakes give different messages.** Leaving out *both* coordinates produced "Provide latitude and longitude", while leaving out only the latitude produced a message about the two parameters needing the same number of elements. The second message does not say plainly that latitude is missing, so I had to interpret it. Error text is a clue to the cause and I should read it carefully.
- A status code alone does not tell the whole story. The `reason` text in the body is what makes a failure diagnosable, so an automation should store it in its log.

---

## How this applies to my projects

### TerraPulse: a "run or no-run" message

A future automation could:
1. Call the forecast API each evening for a trail's coordinates, such as Ngong Hills.
2. Read tomorrow's values at `daily.temperature_2m_max[1]` and `daily.precipitation_sum[1]`.
3. Apply simple rules (for example, warn if rain is high or the temperature is extreme).
4. Send a short message to the community.

Every step in that list is something I practised in this lab, and setting the temperature unit explicitly keeps those rules reliable.

### Operations Hub

| Lab skill | Where I will use it |
|---|---|
| Query parameters | Filtering jobs, tickets or stock by status and date |
| Reading nested JSON | Extracting a customer's email from a job record that contains nested customer data |
| Parallel lists | Combining separate lists into one row per record before saving to a spreadsheet or database |
| Handling 4xx errors | Logging a bad request and alerting the owner instead of retrying forever |
| Reading units and time zones | Keeping dates and measurements correct across systems (Nairobi is UTC+3) |

---

## Key takeaways

- A request is made of a base URL and **query parameters**. Required parameters must be present, and a missing or invalid one produces a clear 4xx error.
- Real API responses are **nested**. I find a value by following a path of object names and list positions.
- **Lists start at 0**, so the first day is `[0]` and tomorrow is `[1]`.
- Some APIs return **parallel lists**, which an automation has to combine by position.
- **Read the units and time zone** the API reports instead of assuming them.
- Treat **4xx** errors as "fix the request, don't retry", and 5xx errors as "retry later".

## What I would do differently

- Save each request with a clear name from the start so the collection is easy to reuse.
- Set units explicitly in every request so values from different locations can be compared directly.
- Test the error cases earlier, because understanding failures makes the successful path easier to trust.

## Next step

**Part C:** catch a webhook with webhook.site and send a POST that looks like an Operations Hub support ticket, to see exactly what a receiving system gets.