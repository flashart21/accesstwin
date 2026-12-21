# AccessTwin on real public websites

**What:** the four virtual visitors (Sarah, blind, keyboard and screen reader; George, 78, low vision; Mike, hand
tremor; Emma, dyslexia) were each given one concrete "find information" task on eight public websites, starting from
the home page. AccessTwin 1.0.0, Claude Haiku 5.5, safe mode on (nothing is ever submitted), 20 December 2026.

**How to reproduce:** `python study/run_study.py` (about 15 minutes). Per-site Markdown reports are in this folder; the
full HTML reports with replays are produced by the same command but not committed (several MB each).
Raw data: [`results.json`](results.json).

## Results

| Site | Task | Visitors who succeeded | What AccessTwin found |
|---|---|---|---|
| gov.uk | How old must you be to apply for a provisional driving licence? | **4/4** | Nothing blocking. Every visitor quoted the answer (15 years and 9 months) in 5 to 7 steps. |
| canada.ca | How to apply for Employment Insurance benefits | **4/4** | Nothing blocking. Emma needed 17 steps (long pages), the others 6 or 7. |
| a11yproject.com | Find the accessibility checklist | **4/4** | Nothing blocking: the checklist is one clear link away (2 or 3 steps). |
| w3.org/WAI | What is new in WCAG 2.2 | **3/4** | George (low vision, blurred screen) wandered into other W3C pages and ran out of steps; no barrier found where he stopped. |
| ontario.ca | How to renew a driver's licence | **2/4** | Sarah and George found the page. Mike got lost in the menus. Emma hit a "too many requests" page from the site (a rate limit, not an accessibility problem: AccessTwin now reports such pages as *refused*). |
| um6p.ma | How to apply to study at UM6P | **2/4** | Sarah and Mike reached the admissions page in 3 steps. **George was blocked by low-contrast text** on the admissions page (axe-core `color-contrast` and AccessTwin's `pale-text`). Emma was stuck on the same page, no barrier found for her. |
| toronto.ca | Find the garbage and recycling collection schedule | **1/4** | Only Sarah, with the screen-reader list of links, found the schedule. George and Emma searched the home page without finding the way. Mike gave up too; the home page has 16 controls under 24 × 24 px (carousel buttons, WCAG 2.5.8), which AccessTwin reports as his barrier. He gave up while scrolling, not after missing a click, so this link is a likely cause, not a proof: the replay shows it. |
| cnss.ma | Find the customer service phone number | not counted | The site's firewall rejects the automated test browser ("Request Rejected") before any page is shown. Two other Moroccan public sites tried in the preparation (marocpme.gov.ma, service-public.ma) did the same. |

**Overall:** 20 of 28 counted journeys succeeded. Where a visitor failed, AccessTwin names a barrier for that visitor
in 2 cases (low contrast on um6p.ma for George, small targets on toronto.ca for Mike, the second one a likely cause rather than a proven one); in the other cases it says
"stuck, cause unclear" instead of inventing a cause.

## What this shows

- **Well-known accessible sites pass.** GOV.UK, Canada.ca and the A11Y Project, often cited as references, gave 12/12
  successes: AccessTwin does not cry wolf on good sites (this is also measured in the benchmark, see the README).
- **The visitors are different, and that is the point.** On toronto.ca the blind visitor succeeded where the three
  sighted visitors did not: the screen-reader link list is a faster route than a long, busy home page. On um6p.ma
  the same page worked for Sarah and Mike but not for George, because of its pale text.
- **A failure comes with a reason or with an honest "unclear".** A failure is only attributed to a barrier when the
  audit finds one that concerns that visitor on the page where they stopped.

## Honest limits

- **Bot walls.** Some sites block automated browsers (here cnss.ma, and also marocpme.gov.ma and service-public.ma).
  AccessTwin detects these pages and does not count them, but it cannot test those sites. The fix is to test a
  staging copy or ask the site owner to allow the test browser; AccessTwin does not try to get around the wall.
- **Variance.** The visitors are played by a language model: the same visit can end differently from one run to the
  next, especially on long pages. In a first pass of this study (same tasks, before the last fixes) ontario.ca gave
  3/4 instead of 2/4, and um6p.ma 2/4 again but with different visitors failing. The benchmark measures this: see "same verdict on every run" in the README.
  Run several times before drawing a conclusion about one visitor on one site.
- **"Stuck, cause unclear" is not "accessible".** A visitor can fail because the site is confusing for everyone,
  because the task is unclear, or because the model played the visitor badly. Those cases need a human look; the
  replays in the HTML report show every step.
- **Network.** During this study the test machine had several network outages; affected visits were re-run.
- Virtual visitors approximate real people. They help find blockers early; they do not replace testing with
  people with disabilities.
