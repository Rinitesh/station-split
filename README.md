# Station Split

**Nobody should leave a late train alone at 2 AM.**

During North Indian winters, fog delays trains by hours, so passengers get off at big stations in
the middle of the night. The metro is closed, cabs charge night rates, and travelling alone feels
unsafe, even though other people from the same night are heading the same way.

Station Split groups passengers **arriving at the same station around the same time and going to
nearby areas** into shared-cab groups of 2–4. When a train slips further or someone finds another
ride, the groups **re-form automatically** so nobody is left alone.

> Built by **Team Espada** (Rinitesh Singh, Niaran Aind) for **WeMakeDevs × AWS Builder Center: Winter Hacks 2026**.

**Live app:** https://kxeq4ss5afby2urvcnvv4ipqne0hfvsc.lambda-url.ap-south-1.on.aws/

**50 stations in 27 cities, 203 drop areas.** The focus is the fog belt of North India (Delhi NCR,
Lucknow, Kanpur, Prayagraj, Varanasi, Gorakhpur, Agra, Meerut, Bareilly, Jhansi, Patna, Jaipur,
Chandigarh, Amritsar, Ludhiana, Jalandhar, Ambala, Dehradun, Jammu, Gwalior, Bhopal), plus the big
late-night arrival hubs: Mumbai, Pune, Kolkata, Bengaluru, Chennai and Hyderabad. Station names
follow Indian Railways' official names, shown as "Name (CODE)", for example "Chhatrapati Shivaji
Maharaj Terminus (CSMT)".

---

## How it works

1. **Join**: pick your station, enter your train number, expected arrival, where you're going and how many bags you have.
2. **Match**: you're grouped with people who
   - arrive at the same station **within 30 minutes** of you,
   - are going to areas **within 8 km** of yours,
   - fit in one cab (**max 4 people, 6 bags**),
   - match your choices (**women-only**, **who can join your group**, and nobody you've **blocked**).
3. **Re-form**: when a train's time changes, anyone who no longer fits moves out and is re-matched.
   If a group drops to one person, that person is re-matched straight away.
4. **See your group**: members see each other's first names, trains, areas and bags as soon as
   the group forms. 15 minutes before the first person arrives, the group is **fixed**.
   While you wait, the app shows (without names) why each other person at the station isn't
   in your group, e.g. "arrives 50 min apart" or "going 27 km away".
5. **Ride**: meet at the station's pickup point. The first person to arrive books **one** Ola, Uber
   or prepaid-booth cab, and the others pay their share by UPI. The app shows each person's share
   next to the solo fare.

Station Split **doesn't book cabs or handle money**. It only builds the group.

## Try it with friends

1. Everyone creates an account and verifies their email.
2. Everyone picks the **same station**.
3. Enter arrival times **within 30 minutes** of each other, going to areas **within 8 km**
   (e.g. Noida Sector 18 and Mayur Vihar). If someone signed up with Gmail, people who chose
   *Ask me* will see a request and must tap **Accept**.
4. Click **Find my group**. Whoever joins second is grouped instantly; the others' screens
   update within about 3 seconds.

If two people enter the **same train number**, the first reported time is used. Joining never
moves anyone else's train. A newer time is reported with **Update arrival time**, which re-forms
the groups and is logged with who reported it.

## Trust and safety

- Everyone **verifies their email** (Amazon Cognito).
- Badges: **College email** (academic domains such as `.ac.in`, `.edu`, `.edu.in`), **Work email**
  (a company domain), **Personal email** (Gmail, Yahoo, Outlook… and known disposable-email domains).
  College and work emails count as *official*.
- **Who can join your group?** chosen when you join:
  - *Anyone with a verified email*: fastest matching.
  - *Ask me about personal emails* (the default for official emails): people with an official email
    join automatically; someone with only a personal email who fits your trip appears as a
    **request** with their first name, arrival and area. **Accept** lets them join; **Decline**
    means you'll never be matched.
  - *Official emails only*: personal emails are never matched with you.
- **Group chat**: members agree where to meet ("main exit, red jacket"). Only current members can
  read or post; messages are plain text (up to 300 characters, no faster than one per second), the
  last 60 are kept, and DynamoDB deletes a chat two days after its last message.
- **Women-only** groups ("woman" is self-declared).
- Only people in your group see your first name. Others at the station see only arrival time and area.
- **Block** anyone, and you'll never be grouped together again.
- **Share your trip with family** (WhatsApp or the phone's share sheet).
- Pickup is always a named public point at the station.

## Architecture (free tier only)

```
 Browser ──HTTPS──> Lambda Function URL ──> AWS Lambda (Python 3.13, arm64)
    │                                         ├─ serves the website (index.html, app.js, styles.css)
    │                                         ├─ API: checks the Cognito access token, runs the matcher
    │                                         └─> Amazon DynamoDB (one item per station + one per group chat)
    │
    └── sign up / sign in / email code ──> Amazon Cognito (Lite tier)
```

One Lambda serves both the website and the API. That avoids API Gateway (free for 12 months only)
and CloudFront (new AWS accounts must be verified first), and the page and API share one origin.

| Service | Why | Cost |
|---|---|---|
| **AWS SAM** (open source) | Whole stack in one `template.yaml`, one-command deploy | Free |
| **AWS Lambda** + Function URL | Website, API and matching engine over HTTPS | 1M requests/month always free |
| **Amazon DynamoDB** | Station state, provisioned 10 RCU / 10 WCU | Inside the always-free 25 / 25 |
| **Amazon Cognito** (Lite) | Sign-up, email verification, tokens | 10,000 MAU free |
| **AWS Budgets** (optional) | Emails you if the bill ever passes $1 | First 2 budgets free |

### Consistency: groups that keep changing safely

Each station's state lives in **one DynamoDB item** with a `version` number. Every change (join,
leave, delay, block) does **read → recompute → conditional write**
(`ConditionExpression: version = :v`). If two people act at the same moment, one write fails, and
that request re-reads and retries. So a rider can never end up in two groups, and a full group can
never be over-filled.

### The matching engine

`backend/src/matcher.py` is pure Python with no AWS code. `recompute(state, now)` runs after
every change **and on every read**, so time-based steps happen even if nobody clicks anything:

1. **Repair** groups: drop people who left, then remove whoever conflicts most (usually the person
   whose train slipped) until the group is valid, and dissolve groups of one.
2. **Housekeeping**: groups whose last member arrived 45+ min ago have left the station; people still
   alone 45 min after arrival expire; trains with nobody on them are dropped.
3. **Match** waiting riders, earliest arrival first: join an open group if one fits, otherwise start
   a new group with the closest compatible waiting riders.
4. **Fix** groups 15 minutes before their first arrival. Fixed groups can lose people but don't take new ones.

Existing groups are kept whenever they're still valid, so people's groups don't reshuffle for no reason.

**Train times** come from passengers. The first person to enter a train number sets its time;
later joiners on that train use it. *Update arrival time* applies a new time to everyone on that
train if it differs by more than 5 minutes, and every change is logged with who reported it.
Times must be within 30 minutes in the past and 12 hours ahead.

**Limits**: 200 active passengers per station (keeps each DynamoDB item well under its 400 KB limit),
JSON bodies up to 4 KB, strict security headers (CSP, no framing, no referrer), and a schema
version on stored data so an upgrade never crashes on old entries.

## Tests

```bash
python3 -m unittest discover -s backend/tests
```

61 tests: every matching rule, the approval flow (request, accept, decline, official emails
skipping approval), group chat (members only, limits, history cap, expiry), input validation,
train-time updates, housekeeping, all 50 stations (official name format, every area reachable), "why
not matched" explanations, a 400-step random stress test that checks nobody is ever in two groups,
and API tests (friends grouping and seeing names, groups fixed on read, other cities, old-data
upgrade, security headers) using an in-memory DynamoDB and a fake Cognito. The API tests need
`boto3`; without it they're skipped.

## Deploy your own

Needs the AWS CLI (logged in), AWS SAM CLI and Python 3.

```bash
BUDGET_EMAIL=you@example.com ./deploy.sh
```

`BUDGET_EMAIL` is optional (it sets up a $1 cost alert). This runs the tests, deploys the stack to
`ap-south-1` (Mumbai), and prints the live URL.
To remove everything: `sam delete --stack-name station-split --region ap-south-1`.

## Honest limits of this version

- **Train times come from passengers.** Indian Railways has no free public API for live running status.
- **Trust is email-based.** A real launch would add government-ID checks through DigiLocker and a
  licensed KYC provider.
- **Fares are rough estimates** (straight-line distance × 1.4, ₹80 + ₹22/km), not quotes.
- **Scale limits of the free setup:** Cognito's built-in email sender delivers about 50 verification
  emails a day (a launch would switch to Amazon SES), and a new AWS account runs at most 10 Lambda
  requests at the same moment. Pages refresh every 3 seconds (each request takes ~50 ms).
- Covers 50 stations in 27 cities (203 drop areas). Coordinates are approximate.
- Chat refreshes every 3 seconds (no WebSockets, to stay on the free tier).

## Project layout

```
backend/
  template.yaml        AWS SAM: Cognito, Lambda + Function URL, DynamoDB, optional Budget
  src/places.py        cities, stations (official names) and drop areas
  src/matcher.py       matching engine (pure Python)
  src/handler.py       website + API routes, Cognito token check, optimistic locking
  tests/               matcher and API tests
frontend/
  index.html, styles.css, app.js   the web app (no build step, no third-party code)
deploy.sh              one-command deploy
```
## Roadmap

- **Live train status**: pull real-time arrival updates automatically once a suitable railway data source is integrated, reducing reliance on passenger reports.
- **Stronger identity checks**: add optional DigiLocker / licensed KYC verification alongside the existing email-domain badges.
- **Real-time updates**: move from 3-second polling to WebSockets (plus push notifications) for instant group changes and chat messages.
- **Production email delivery**: switch Cognito verification emails to Amazon SES to lift the default ~50 emails/day limit.
- **Wider coverage & routing**: expand beyond the initial 50 stations and 203 drop areas, and replace straight-line fare estimates with road-distance estimates.
