# Where our healthcare money goes, and what to do about it

*One-page summary for non-technical readers. Based on synthetic data for 1,163 members. Amounts in US dollars.*

## The headline

**One in ten members accounts for about 80% of a year's claim costs.** Most members cost little. A small group costs a great deal. The biggest wins come from finding that group early and managing their care well.

## What we built

1. **A cost forecast.** It predicts each member's cost for next year. It is about 20% more accurate than assuming "next year will be like this year" (average error $12.8k against $16.1k per member).
2. **Member segments.** Five groups of members with similar needs, so care and products can be planned group by group.
3. **A claims review list.** Claims and prescriptions that look wrong, ranked, each with a plain-English reason.

## What we found and what we recommend

**1. A few small groups drive a third of costs.**

| Group | Share of members | Share of next year's cost | Recommendation |
|---|---|---|---|
| Complex chronic (elderly, 4+ long-term conditions) | 1% | 16% | Assign a care coordinator; pharmacist medication review; follow-up after every hospital discharge |
| Maternity | 6% | 18% | Early antenatal registration; a fixed-price maternity package |
| Cardiometabolic risk (middle-aged, high blood pressure, overweight) | 47% | 29% | Chronic disease programme with blood pressure and sugar checks; pharmacy refill reminders |
| Young & healthy | 39% | 35% | Prevention and family planning; register new pregnancies early. A few new pregnancies make up a third of this group's cost |
| Non-users (no visits all year) | 7% | 2% | Invite for a health check, so their health isn't a blind spot |

**2. The forecast is good for planning, not for picking individuals.** It finds about half of next year's most expensive members. The rest are sudden illnesses and new pregnancies that past claims don't reveal. Use it to prioritise outreach, and don't treat a "low-risk" result as a guarantee.

**3. $14.7M of recent claims and prescriptions deserve a second look (379 records).**

- **Prescriptions:** 25 records ($5.2M). They include strong painkillers (opioids) supplied for 90+ days with no recorded reason, an opioid combined with a sedative (a known dangerous combination), medicines dated before they existed, and inhaler prescriptions still active after the member's death.
- **Hospitals and clinics:** 3 out of 63 bill 30–180 times more than others for the same type of visit. Two are urgent-care clinics billing for heart procedures that need a hospital.
- **Other:** emergency visits recorded as lasting up to 19 days.

Every flag goes to a reviewer, never to an automatic denial. About one in five of the computer model's own flags turned out to be legitimate (COVID-19 isolation admissions).

## Suggested next steps

1. **Pilot** care coordination and pharmacist medication reviews for the complex-chronic group. Measure admissions after 6 months.
2. **Work the review list** from the top, and record each outcome (confirmed or cleared) so the rules improve over time.
3. **Validate** the forecast on real claims data before any operational use.
4. **Add lab results** (e.g. blood sugar, kidney function) to catch more of the sudden high-cost members.

*Details: notebooks 01–04 and `docs/model_card.md`.*
