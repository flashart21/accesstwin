# AccessTwin report
**Site:** https://www.toronto.ca  
**Task:** Find the garbage and recycling collection schedule  
**Score:** 1/4 visitors succeeded

## 👁️ Fatima (blind, uses a screen reader and the keyboard only): ✅ Succeeded
11 steps. I have reached the Waste Management Guide & Collection Schedules page, which lists the 2027 and 2026 collection schedules, so the goal is met.

## 👴 Jean (78 years old, low vision): ❔ Stuck, cause unclear
14 steps. Got stuck, but no accessibility barrier for this visitor was found on the page where they stopped: the task may be unclear or the site confusing. Visitor's words: Looked all over the same page for 14 steps (clicking and scrolling) without finding the way, and gave up.

## ✋ Karim (hand tremor, clicks are imprecise): ❌ Blocked
10 steps. Scrolled up and down ten times without finding the way, and gave up.
- **A control is smaller than 24 x 24 pixels: hard to hit with a shaky hand.** (16 places) (WCAG 2.5.8 Target Size (Minimum))  
  Fix: Make it at least 24 x 24 px and let the label text toggle it (<label for=...>).  
  `<button type="button" role="tab" aria-selected="true" aria-label="Go to slide 1" data-wt_track="no" class="dts-carousel-slide__indicator dts-carousel-slide__ind`

## 📖 Lina (dyslexia, reads short and simple sentences only): ❔ Stuck, cause unclear
10 steps. Got stuck, but no accessibility barrier for this visitor was found on the page where they stopped: the task may be unclear or the site confusing. Visitor's words: Scrolled up and down ten times without finding the way, and gave up.
