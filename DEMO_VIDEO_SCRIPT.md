# JobShield Demo Video Script (~2:30)

Record with `streamlit run app.py` already running and `demo_cache.json` already
generated (`python -m scripts.generate_demo_cache`) so the demo buttons load
instantly and don't depend on live calls succeeding on camera. If you want one
truly *live* moment for credibility, do it as a bonus at the end (Step 6),
not as the main demo.

Screen-record the browser tab. Voice-over reads naturally, don't rush --
if it runs a bit over 2:30, that's fine, clarity beats hitting an exact time.

---

## 1. Hook (0:00-0:20)

**Show:** Slide 2 of the deck (the stats), or just talk over a blank/title screen.

**Say:**
> "Job scam losses reported to the FTC jumped from 90 million to 501 million
> dollars in recent years. A third of job seekers have run into one. And
> only 61% of people feel confident they could actually spot a scam if they
> saw one. That's the real problem -- not that people don't know the risk
> exists, it's that they don't have a fast way to check a specific posting."

## 2. What it is (0:20-0:40)

**Show:** JobShield app, empty state, the "How this works" expander open.

**Say:**
> "JobShield is an agent that checks a job posting against the real world.
> Not a classifier trained on old examples -- it looks up the company's real
> domain, checks WHOIS registration, searches for reviews and complaints, all
> live, and explains exactly what it found."

## 3. Demo case 1 -- the subtle one (0:40-1:40, the core of the video)

**Show:** Click the "Subtle scam" example button.

**Say (while it's visible, walk through the evidence panel on screen):**
> "This one's deliberately not obvious -- no fake company name, no broken
> English. It's a 'send you a check to buy your own equipment' scam, worded
> naturally. Here's what JobShield found: [read 2-3 of the actual evidence
> bullets shown on screen, matching what you see]. The score is [X], flagged
> as [medium/high] risk."

**Show:** Click "Show the agent's work" to expand it briefly.

**Say:**
> "And this is the important part -- every one of these is a real check, not
> a guess. You can see exactly which tools ran and what they found."

## 4. Demo case 2 -- the obvious one, fast (1:40-2:00)

**Show:** Click the "Obvious scam" example button.

**Say:**
> "For comparison, here's a more obvious one -- impersonating a real company
> with a typosquatted domain. Caught immediately, [score]/100."

## 5. No false positive (2:00-2:15)

**Show:** Click the "Real posting" example button.

**Say:**
> Just as importantly, an effective security tool cannot cry wolf. When
> evaluating a completely legitimate, long-established corporate domain like
> Microsoft, the agent validates the engineering infrastructure cleanly,
> returning a perfect 0 out of 100 low-risk score.

## 6. (Optional, only if you trust the live path today) Live moment (2:15-2:30)

**Show:** Paste a real posting you find right now (or one from LinkedIn), hit
Analyze, let it actually run live on camera.

**Say:**
> "And this isn't limited to these three examples -- paste anything, and it
> checks it live."

**Skip this step entirely if you're not 100% confident the live path will behave
in front of a camera** -- three clean cached examples beat one risky live call.

## 7. Close (2:15/2:30-2:40)

**Show:** Slide 7 & 8 of the deck (roadmap) or just fade to the JobShield title screen.

**Say:**
> By combining deterministic code logic with cloud-scale agent execution
> JobShield protects job seekers globally. Our entire multi-agent pipeline runs
> natively on high-performance AMD Instinct GPUs using the open-source
> AMD ROCm compute stack hosted via Fireworks AI.
> "JobShield -- built for AMD Developer Hackathon ACT II. Thanks for watching."

---

## Recording notes

- Do a silent dry run first (click through all 3 buttons) to confirm nothing
  errors, *before* you start recording audio.
- Record in one take if you can -- editing takes time you don't have today.
  If you flub a line, pause, take a breath, and re-say the sentence; cut later
  only if you have time.
- If your OS has a built-in screen recorder (Windows: Win+Alt+R for Xbox Game
  Bar; Mac: Cmd+Shift+5), use that over installing new software right now.
- Keep the browser window at a normal size, not full 4K -- upload/processing
  time matters today.
