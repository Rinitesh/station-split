# Station Split: nobody should leave a late train alone at 2 AM

**Team Espada:** Rinitesh Singh (leader), Niaran Aind
**Live app:** https://kxeq4ss5afby2urvcnvv4ipqne0hfvsc.lambda-url.ap-south-1.on.aws/
**Code:** https://github.com/Rinitesh/station-split
**Built for:** WeMakeDevs × AWS Builder Center, Winter Hacks 2026

---

## The problem

Every winter, fog across North India delays trains by hours. A train that should arrive at 9 PM
pulls into New Delhi, Lucknow or Patna at 2 AM. By then the metro is closed and buses have stopped.
Cabs charge night rates, and taking one alone at that hour doesn't feel safe, especially for
students and women.

The frustrating part is that you're rarely the only one. The same platform has dozens of people from
the same delayed trains, many going to the same part of the city. They just don't know about each
other. And the plans they could make keep breaking, because the fog keeps moving the arrival time.

## What Station Split does

Station Split groups passengers who are **arriving at the same station around the same time and
going to nearby areas** into shared cabs of 2 to 4 people. When a train slips again or someone finds
another ride, the groups **re-form automatically** so nobody is left alone.

1. **Join.** Pick your city and station, then enter your train number, expected arrival, where
   you're going and how many bags you have.
2. **Get matched.** You're grouped with people who arrive within 30 minutes of you, are going to an
   area within 8 km of yours, and fit in one cab (max 4 people, 6 bags).
3. **Meet your group.** You see your co-riders' first names right away, and a private group chat
   lets you agree where to meet ("main exit, red jacket"). The app shows the pickup point, who books
   the cab (the first person to arrive), and your share of the fare next to the solo fare.
4. **Stay matched as plans change.** If your train slips by an hour, you move out of your group and
   are re-matched with people on your new timing. Fifteen minutes before the first arrival, the
   group is fixed.

If you're still waiting, the app tells you why in plain words, without revealing anyone's identity:
"arrives 50 min apart", "going 27 km away", or "waiting for their approval". Nobody is left staring
at a spinner wondering what's wrong.

Station Split doesn't book cabs or handle money. One person books an Ola, Uber or prepaid cab, and
the others pay their share by UPI.

## Safety and trust

This app puts strangers in a car together at night, so safety came first:

- **Verified email for everyone**, with badges: College email, Work email or Personal email.
- **You decide who can join your group.** The default for people with an official email is *Ask me*:
  anyone with only a personal email (Gmail, Yahoo…) who fits your trip appears as a request.
  **Accept** lets them in; **Decline** means you'll never be matched with them. You can also choose
  *Official emails only* or *Anyone*.
- **Women-only groups.**
- **Names stay private.** Only your group sees your first name and chat. Other people at the station
  see only an arrival time and an area.
- **Block** anyone in your group, and share your trip with family over WhatsApp in one tap.

## Coverage

50 stations in 27 cities with 203 drop areas. The focus is the fog belt (Delhi NCR, Lucknow,
Kanpur, Prayagraj, Varanasi, Gorakhpur, Agra, Patna, Jaipur, Chandigarh, Amritsar, Ludhiana and
more), plus the major late-night arrival hubs: Mumbai, Pune, Kolkata, Bengaluru, Chennai and
Hyderabad. Station names follow Indian Railways' official names, for example "Chhatrapati Shivaji
Maharaj Terminus (CSMT)".

## How we built it on AWS

```
Browser ──HTTPS──> Lambda Function URL ──> AWS Lambda (Python 3.13, arm64)
   │                                        ├─ serves the website
   │                                        ├─ API: checks the login token, runs the matching engine
   │                                        └─> Amazon DynamoDB (one item per station, one per group chat)
   └── sign up / sign in / email code ──> Amazon Cognito
```

| Service | What it does here |
|---|---|
| **AWS Lambda** + Function URL | Serves the website and the API from one function, over HTTPS |
| **Amazon DynamoDB** | Stores each station's riders, groups and trains, plus group chats (with TTL cleanup) |
| **Amazon Cognito** | Sign-up, email verification and login tokens |
| **AWS SAM** | The whole stack in one template, deployed with one command |
| **Amazon CloudWatch** | Logs and error checks |

The entire app runs **inside the AWS free tier**. We deliberately skipped API Gateway and
CloudFront: one Lambda serving both the page and the API keeps it simple and free.

## Engineering decisions we're proud of

**Correct under concurrency.** Two people can join the same station at the same instant. Each
station's state is one DynamoDB item with a version number, and every change does read, recompute,
then a *conditional write* that only succeeds if nobody else wrote in between. If it fails, the
request re-reads and retries. So a person can never end up in two groups, and a full cab can never
be over-filled.

**Groups heal instead of reshuffling.** When something changes, the engine first repairs existing
groups: it removes only the person who no longer fits (usually the one whose train slipped), then
matches whoever is waiting. People whose plans didn't change keep their group.

**Time keeps moving even when nobody clicks.** The engine also runs whenever a station is read, so
groups get fixed on time and stale entries expire without any scheduled job.

**A train's time can't be silently overwritten.** The first person to enter a train number sets its
time. A newer time has to be reported explicitly, and every change is logged with who reported it.
We added this after real testing with friends: someone typed a different time for the same train
and broke a group that had already formed.

**Tested.** 61 automated tests cover every matching rule, the approval flow, the chat, all 50
stations, and a 400-step random stress test that checks nobody is ever in two groups.

## What we learned

The first version looked fine in a demo, but failed the first time our friends tried it together.
Three of them couldn't be grouped, and the app gave no hint why. Reading the live DynamoDB data
showed three causes: a too-strict filter, a distance limit that was slightly too tight, and train
times being overwritten. That's why the app now explains every non-match. Testing with real people,
even three friends, found problems that unit tests never did.

## Honest limits and what's next

- **Train times come from passengers.** Indian Railways has no free public API for live running
  status. Next step: integrate an official feed if one becomes available.
- **It needs several users at the same station on the same night.** The plan is to launch at one
  station during fog season through college groups, then grow city by city.
- **No notifications yet.** You need to keep the page open. Next: push notifications or SMS when
  your group forms.
- **Trust is email-based.** A real launch would add phone verification and optional ID checks.
- **Chat refreshes every 3 seconds** instead of using WebSockets, to stay on the free tier.

## Try it

Open the live app, create an account, and ask a friend to join the **same station** with an arrival
time within 30 minutes of yours and a nearby area. You'll be grouped within seconds, and you can
chat to plan where to meet.
