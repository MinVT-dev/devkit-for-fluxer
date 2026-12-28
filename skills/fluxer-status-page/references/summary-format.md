# The summary Fluxer reads

From `StatusPageDetector.ts` (server) and `StatusPage.ts` (apps) in the Fluxer source, December 2026. The format isn't in the official docs, so it may change. `status_page.py verify` tests a page against these rules.

## Finding it

The instance's server asks for `STATUS_URL/api/summary.json` and `STATUS_URL/summary.json`, with its web app as `Origin`. It accepts a page when all of this is true:

- a 2xx answer within 5 seconds, of at most 1 MiB
- `Access-Control-Allow-Origin` is `*` or exactly the web app's origin
- the JSON has the right shape

It puts the result in discovery as `status_page_format`:

| Value | Meaning |
| --- | --- |
| `fluxer` | `/api/summary.json` is readable. This wins if both are |
| `instatus` | Only `/summary.json` is, in the Instatus format |
| `null` | Neither is. The apps only link to the page |

It looks again after 6 hours when the page was readable and after 24 hours when it wasn't. After a time-out, 408, 429 or 5xx it tries again sooner, from 1 minute up to 30. The address is used as it is, so a slash at the end breaks it.

## `/api/summary.json`

```json
{
  "status": {"indicator": "minor", "description": "Uploads fail"},
  "components": [{"id": "api", "name": "API", "description": "", "status": "degraded_performance"}],
  "events": [
    {
      "id": "2026-12-28-uploads-fail",
      "name": "Uploads fail",
      "type": "incident",
      "status": "investigating",
      "impact": "minor",
      "url": "https://status.example.com/incidents/2026-12-28-uploads-fail/",
      "starts_at": "2026-12-28T12:00:00Z",
      "ends_at": null,
      "updates": [{"posted_at": "2026-12-28T12:05:00Z", "status": "investigating", "body": "We're looking into it."}]
    }
  ]
}
```

Required: `status.indicator` as a string and `events` as an array. The apps don't read `components`.

| Event field | Rule |
| --- | --- |
| `type` | `incident` or `maintenance`. Others are ignored |
| `status` of an incident | `investigating`, `identified`, `monitoring`, or `resolved`, which hides it. Anything else counts as `investigating` |
| `status` of maintenance | `scheduled`, `in_progress`, or `completed`, which hides it. Anything else drops the event |
| `impact` | `critical`, `major` or `minor`. `none`, null and unknown values count as `minor` |
| `url` | Required. Without it the event isn't shown |
| `starts_at` | Required, ISO 8601 |
| `ends_at` | Required for maintenance, and after `starts_at` |
| `updates[].posted_at` | The newest one is the "updated" time |

One incident shows at a time: the one with the highest impact. If it has no `url`, nothing shows, even when another incident does have one. Maintenance in progress shows as an incident when there is no other.

## `/summary.json` (Instatus)

Instatus pages work without changes. Any of `page`, `activeIncidents` or `activeMaintenances` makes the shape valid.

- Incidents need `id`, `name`, `status` (`INVESTIGATING`, `IDENTIFIED`, `MONITORING`), `impact` (`MAJOROUTAGE`, `PARTIALOUTAGE`, `DEGRADEDPERFORMANCE`, `UNDERMAINTENANCE`) and `url`.
- Maintenance needs `status` (`NOTSTARTEDYET`, `INPROGRESS`), `start` and `duration` in minutes.

## How often the apps look

About every 60 to 75 seconds while the app is visible. A 4xx answer (other than 408 and 429) or JSON in the wrong shape stops it until the app is reloaded, so publish files in one step. A cache of 30 to 60 seconds is fine.
