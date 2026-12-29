# SentinelTravel

SentinelTravel is a security operations dashboard for spotting account-takeover signals in authentication logs. It reads login events, compares each successful login against what is normal for that user, and raises scored alerts when something looks wrong: a login from a place the account could not physically have reached in time, a sign-in from a new country or device, VPN or Tor traffic, failed attempts followed by a success, MFA problems, or logins at hours the user never works.

The whole system runs on synthetic data. The sample company (NexusCorp), its employees, IP addresses, and attack scenarios are all generated for demonstration and testing. There is no real user data anywhere in the project.

## What's new in this version

The headline change is an analyst filter and watchlist on the dashboard. Earlier versions showed every alert at once with no way to narrow the view. Now there is a control bar above the threat grid that lets an analyst:

- Search alerts by free text across user email, alert id, city, country, and the reason codes behind each alert.
- Filter by severity (critical, high, medium, low) and by triage status (open, investigating, confirmed, false positive, suppressed, duplicate).
- Pin alerts to a watchlist and flip the view to show only pinned alerts. The watchlist is saved in the browser with localStorage, so it survives a page reload.

The filter drives every panel at once, so the threat grid, the briefing list, and the world map always show the same set of alerts, and a counter shows how many of the total are currently visible.

The rest of the version is groundwork that was missing before:

- A fix for the documented run command. `uvicorn backend.main:app` failed because the backend used top-level imports that only worked when you ran it from inside the `backend` folder. The backend is now a proper package with relative imports, so the command in this README works from the repository root, and so does the `detection.py` CLI wrapper.
- A test suite. `backend/tests` covers the detection engine (distance, impossible travel, baseline anomalies, credential stuffing, the new atypical-hour signal, suppression and duplicate rules) and the API (health, sample data, triage transitions, notes, audit log, exports, timeline). It runs against a throwaway database.
- A GitHub Actions workflow that runs the tests and builds the frontend on every push and pull request.
- Dockerfiles for the backend and frontend plus a `docker-compose.yml` that runs both.
- An MIT license.
- CORS configuration through an environment variable instead of the previous `allow_origins=["*"]` with credentials, which browsers reject.
- A new atypical-hour risk signal. Once a user has a few successful logins on record, a login during an hour they have never authenticated in adds to the risk score.
- Two frontends had drifted apart in the repository. The root app was the one wired to the build, so the stale `frontend/` copy was removed and the root is now the single source.

## How detection works

The engine groups `login_events` by `user_email`, sorts them by time, and compares each successful login with the previous successful login for that account. Failed logins are kept for credential-stuffing context but never become a travel baseline.

Distance between two logins uses the Haversine formula:

```text
a = sin2(dlat/2) + cos(lat1) * cos(lat2) * sin2(dlon/2)
c = 2 * atan2(sqrt(a), sqrt(1-a))
distance_km = 6371 * c
```

Required speed is distance divided by the time between the two logins:

```text
required_speed_kmh = distance_km / (time_difference_minutes / 60)
```

Impossible travel fires when the required speed is above 900 km/h, which is roughly the cruising speed of a commercial jet. You can change that threshold with the `SENTINELTRAVEL_IMPOSSIBLE_TRAVEL_KMH` environment variable. Two cross-continent logins with the same timestamp resolve to an effectively infinite speed. The engine handles first logins, failed logins, same-city events, missing coordinates, negative time gaps, gradual legitimate travel, duplicate suppression, and trusted corporate VPN context.

## Risk scoring

Scores are capped at 100.

| Signal | Points |
| --- | ---: |
| Impossible travel | +50 |
| New country | +20 |
| New city | +10 |
| New device | +15 |
| New browser or OS | +10 |
| VPN or proxy | +20 |
| Failed then successful login | +10 |
| MFA failed or not completed | +25 |
| New ASN | +10 |
| Atypical login hour | +10 |
| Suspicious IP reputation | +15 |
| Malicious IP reputation | +30 |
| Tor exit node | +25 |

| Severity | Score |
| --- | --- |
| Low | 0-29 |
| Medium | 30-59 |
| High | 60-79 |
| Critical | 80-100 |

## Confidence score

Each alert also carries a confidence value so an analyst can tell how much evidence sits behind it. The API returns a `confidence_breakdown` with the parts that made it up.

| Factor | Weight |
| --- | ---: |
| Valid coordinates | 0.25 |
| Valid timestamp | 0.20 |
| Previous login exists | 0.20 |
| Multiple risk signals | 0.25 |
| Baseline available | 0.10 |

## MITRE ATT&CK mapping

| Technique | Trigger |
| --- | --- |
| T1078 Valid Accounts | Impossible travel after a successful login |
| T1110 Brute Force | Failed logins followed by a success |
| T1090 Proxy | VPN, proxy, or Tor usage |
| T1556 Modify Authentication Process | MFA failed or not completed |

## Triage workflow

```text
open
  |
  v
investigating
  |              |
  v              v
confirmed   false_positive
```

Every triage change writes an audit entry. Suppressed and duplicate alerts stay visible so a reviewer can see how noise reduction affected the queue.

## Project layout

```text
backend/            FastAPI app, detection engine, sample data, tests
  main.py           App entry point, routes, WebSocket
  detection.py      Detection engine and CLI report
  sample_data.py    Synthetic NexusCorp scenarios
  routes/           Login events, alerts, detection, dashboard, exports
  tests/            Pytest suite
src/                React dashboard (components, hooks, API client)
index.html          Vite entry point
Dockerfile          Frontend image (Vite build served by nginx)
backend/Dockerfile  Backend image
docker-compose.yml  Runs both together
```

## Running it locally

You need Python 3.12 and Node 20 or newer.

Start the backend:

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000
```

Generate the synthetic data once the API is up:

```bash
curl -X POST http://localhost:8000/generate-sample-data
```

Start the dashboard in a second terminal:

```bash
npm install
npm run dev
```

Open the Vite URL, usually http://localhost:5173.

Configuration is optional. Copy `.env.example` to `.env` to change the database path, the allowed CORS origins, the impossible-travel threshold, or the API URL the frontend uses.

## Running with Docker

```bash
docker compose up --build
```

The dashboard is served at http://localhost:8080 and the API at http://localhost:8000.

## Running the tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

The suite uses a temporary database and does not touch any `sentineltravel.db` you may have from running the app.

## Command line report

Generate sample data through the API first, then run the CLI from the repository root:

```bash
python detection.py
python detection.py --user firstname.lastname@nexuscorp.io
python detection.py --json
```

The report prints the login timeline and, for each alert, the distance, required speed, risk score, severity, reasons, recommended actions, MITRE mapping, and triage state.

## API reference

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/health` | Liveness check |
| GET | `/login-events` | List synthetic login events |
| POST | `/login-events` | Create a synthetic login event |
| POST | `/upload-login-events-csv` | Upload synthetic login events from CSV |
| GET | `/alerts` | List alerts |
| GET | `/alerts/{id}` | Get one alert |
| PATCH | `/alerts/{id}/triage` | Change triage status |
| POST | `/alerts/{id}/notes` | Add an analyst note |
| GET | `/alerts/{id}/notes` | List notes for an alert |
| GET | `/alerts/{id}/audit-logs` | List audit entries for an alert |
| POST | `/run-detection` | Rebuild alerts from login events |
| POST | `/generate-sample-data` | Reset and generate the NexusCorp scenarios |
| GET | `/dashboard/summary` | Summary stats, trends, countries, recent alerts |
| GET | `/users/{email}/timeline` | Login and alert timeline for one user |
| GET | `/alerts/{id}/export/json` | Export one alert as JSON |
| GET | `/alerts/export/csv` | Export alerts as CSV |
| GET | `/alerts/{id}/export/siem` | Export one alert as SIEM-style JSON |
| WS | `/ws/alerts` | Stream new alerts as they are created |

## WebSocket example

```js
const socket = new WebSocket("ws://localhost:8000/ws/alerts");
socket.onmessage = (event) => {
  const message = JSON.parse(event.data);
  if (message.type === "alert") {
    console.log(message.payload);
  }
};
```

## Synthetic scenarios

The sample generator picks ten random employees on each run and builds a baseline of normal business-hour logins, then layers in a fixed set of attack and edge cases:

- London to Singapore in one hour
- VPN or proxy from a new country
- Credential stuffing: several failures then a 3am success
- New device on a plausible business trip
- MFA failed from a new country
- MFA not completed with a VPN and new ASN
- Cross-continent logins at the same timestamp
- Gradual legitimate travel from New York to London to Dubai to Tokyo
- Tor exit node login
- Malicious IP reputation login
- Trusted corporate VPN that should be suppressed
- Duplicate same-user same-country alert within 24 hours
- New ASN from a familiar country
- New browser and OS from normal geography
- New country login to a higher-risk destination

## Ideas for later

- Anomaly detection with a trained model rather than fixed rules
- Ingestion from real identity providers such as Okta or Azure AD
- Live IP reputation lookups
- Email or chat alerting
- Authentication and role-based access on the API
