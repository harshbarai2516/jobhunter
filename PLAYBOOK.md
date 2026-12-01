# The 10-Day Job Playbook (Harsh Barai · 0-2 yrs · India + global remote)

Read this top to bottom once (15 min). Then follow the day plan. Everything below is built to
get you the **most interviews in 10 days** with honest material, because interviews are the
thing you can control. Offers follow interviews.

## 0. The honest reality (so you plan correctly)

- Nobody can promise a job in 10 days. Hiring usually takes 2-6 weeks. Startups are the fastest
  (some go from first call to offer in under a week), so they are your main target.
- Your realistic goal for day 10: **several interviews done, one or two final rounds in progress,
  possibly an offer.** If you hit that, you are ahead of schedule.
- Mass auto-applying is a trap. Job sites ban bots, and bulk applications to jobs you do not fit
  get ignored. The kit below finds and ranks jobs, drafts tailored messages, and tracks everything;
  **you** read and press send. Fewer, better applications beat hundreds of blind ones.
- Do not fake anything: no invented experience, no fake referrals, no paid "guaranteed placement"
  schemes. You will be asked about every line in the interview. The résumés in this kit are built
  so that anything you have not done yet is highlighted yellow until you really do it.

## 1. Your edge (and how to use it)

You said it yourself: **you can build a project end to end.** Most candidates cannot. So stop
only *telling* companies you can build, and **show it, per company**:

1. Pick a startup you would like to join.
2. Spend 60-90 minutes looking at their public product or site. Find 2-3 concrete, kind,
   specific observations (a slow page, an accessibility gap, a confusing flow, a missing feature).
3. Build a tiny working demo or a fix for ONE of them (a Next.js component, a small API, a
   better onboarding screen). Record a 60-second screen video (Loom or similar).
4. Send it to the founder or engineering lead with the template in section 7.

This is legitimate (you only look at what any visitor sees), memorable, and exactly what
"I make end-to-end projects" means to a hiring manager. Do it for your top 10 targets,
not for everyone.

## 2. Fix these BEFORE any application (Day 1, ~3 hours)

Recruiters open your links. Right now:

- [ ] **Your portfolio still contains "Placeholder" text** in the bio, About, and every project
      (Lumen, Ledgerly, Repo Pilot, Mindmap Atlas, Cartwheel are stand-ins). Replace them with real
      projects, or delete them. A visible "Placeholder" or a fake project will end an application.
      Show 3 real projects with a live link, a code link and one real number each.
- [ ] Add your **LinkedIn URL** (the contact section hides it while it is empty) and a
      **Download résumé** link (put the PDF in `public/`).
- [ ] Deploy the portfolio (Vercel is free) and put the live URL in `facts.yaml`.
- [ ] GitHub: pin your 4 best repos. Each needs a README with: one-line purpose, a screenshot or
      GIF, the stack, how to run it, and one thing you learned. Commit history should look alive.
- [ ] LinkedIn: headline = `Full-Stack Developer | Next.js · Node.js · Prisma · AI` (or the
      track you prefer), photo, the About text from your résumé summary, projects added,
      "Open to work" set to recruiters only.
- [ ] Fill `facts.yaml`, run `python resumes/build_resumes.py`, open each .docx, replace
      every yellow `[[...]]`, delete what is not true, save as PDF.

## 3. The three résumés and where the AI goes

| Résumé | Apply to titles like | The AI angle (truthful once you build it) |
|---|---|---|
| **Backend Engineer** | Backend, Node.js, API, SDE-1, Platform | LLM features behind a clean API: the "Document Q&A API" |
| **Full-Stack Engineer** | Full-stack, React/Next.js, Web, MERN, SDE-1 | AI product UI: the streaming "Chat with your data" app |
| **Data Analyst / Scientist** | Data analyst, junior DS, analytics, ML/AI engineer (junior) | LLM-assisted analysis: the job-market skills study, built from this kit's own data |

**Rule for AI on a résumé: only claim what you built and can explain.** The résumés ship with the
AI projects as yellow placeholders. Build the one that matches your main track first
(2-3 days each, specs in section 8), then replace the yellow with real numbers.

Match résumé to posting: use the exact keywords from the posting in your skills line (if it
says "Express.js" and you wrote "Express", write "Express.js"). Applicant-tracking systems and
recruiters both skim for the posting's own words.

## 4. Where to look (India + global remote)

Use these in this order. The pipeline covers the ones marked **auto**.

| Channel | Why | How |
|---|---|---|
| **Hacker News "Who is hiring?"** (auto) | Posts from founders and engineers, little competition, many remote | Monthly thread; reply by email exactly as the post says |
| **Remotive, RemoteOK, Arbeitnow** (auto) | Remote jobs, some open to India | Filter hard: skip "US only" (the pipeline does) |
| **Company boards on Greenhouse / Lever / Ashby** (auto) | Startups publish open JSON feeds | Add company slugs to `pipeline/companies.yaml` |
| **Wellfound (AngelList Talent)** | Startups hiring now, founders reply directly | Complete profile, apply with a 2-line note, message the founder |
| **YC "Work at a Startup"** | Funded startups, global, early-stage | One profile, apply to many; founders read them |
| **Cutshort, Instahyre** | India tech hiring, recruiters come to you | Complete profile, set preferences to "actively looking" |
| **LinkedIn Jobs + People search** | Biggest volume, and where referrals live | Apply by hand; search "[company] engineering manager/founder" and message |
| **Naukri** | Recruiters search it constantly | Fill the profile, keywords from your stack, refresh daily |
| **Pune University alumni + your college placement cell** | Warmest referrals | Find alumni at target companies, ask for 10 minutes, not a job |

Newly funded startups are the best targets: they have money, an urgent need, and few applicants.
Search "raised seed" or "raised Series A" for India and your remote targets, from the last 12 months.

## 5. The daily routine (Days 2-9)

**Morning (about 2.5 hours): applications**
```bash
cd job-hunt-kit
pip install -r pipeline/requirements.txt          # first time only
python pipeline/jobhunt.py fetch                  # pull + score new jobs
python pipeline/jobhunt.py queue --top 20 --ai    # today's list with drafts (omit --ai for templates)
```
Open `out/queue-<date>.md`. For each job worth applying to (read the posting first, 2 minutes):
```bash
python pipeline/jobhunt.py ats 12        # score + the keywords you lack (add a keyword ONLY if it is true)
python pipeline/jobhunt.py kit 12        # tailored résumé (.docx) + cover letter + ready answers
python pipeline/jobhunt.py ask "Why do you want to work here?" --job 12   # any form question
python pipeline/jobhunt.py mark 12 applied
```
For jobs you find by hand on LinkedIn/Naukri/Wellfound, paste the posting into a text file:
`python pipeline/jobhunt.py kit --jd posting.txt --title "Backend Engineer" --company Acme`.
Fix every yellow [[...]] in the output, save the résumé as PDF, send. Do not apply to anything
whose required skills you do not have; the ATS report tells you which those are. **10-15 careful applications a day**
is the target; 100-130 over the run.

**Midday (about 1 hour): direct outreach**
Send 8-10 messages to founders, engineering leads and recruiters at startups (templates in
section 7). Two of them per day should include a proof-of-work demo (section 1).

**Afternoon (2-3 hours): build or learn**
Days 2-5: your AI project and portfolio fixes. Days 6-9: interview practice.

**Evening (30 min): follow up and review**
```bash
python pipeline/jobhunt.py followups              # applied 5+ days ago, no reply
python pipeline/jobhunt.py stats                  # how many replies/interviews so far
```
If after ~40 applications you have almost no replies, the problem is the résumé or portfolio,
not luck: re-read section 2 and 3. If you get interviews but no offers, spend more time on
section 9.

Optional but powerful: `export ANTHROPIC_API_KEY=...` turns on AI fit review (it scores how well you
match and names your gaps) and AI-written drafts. The AI is instructed to use only the facts in your
`facts.yaml`. **Always read and edit its drafts**; they are a starting point.

## 6. Day by day

| Day | Do | Done when |
|---|---|---|
| **1** | Section 2 in full. Set up the kit and run the first `fetch`. Send 5 applications. Create Wellfound, Cutshort, Instahyre, YC accounts. | Portfolio has no "Placeholder"; 3 résumé PDFs exist |
| **2** | AI project, part 1 (pick your main track, section 8). 12 applications. 8 outreach messages. DSA 1.5 h. | Project runs locally |
| **3** | AI project, part 2: deploy, README, GIF. Replace the yellow in the résumé with real numbers. 15 applications. 8 outreach. DSA 1.5 h. | Project is live and on the résumé |
| **4** | First proof-of-work demo for your #1 target startup. 15 applications. Ask 5 alumni for referrals. DSA. | Demo video sent |
| **5** | Second AI project (a different track) or polish. Proof-of-work demo #2. 15 applications. Mock interview with a friend. | 60+ applications total |
| **6** | `followups`. Proof-of-work #3. 15 applications. Practise explaining each project in 2 minutes. | |
| **7** | Rest 3 hours (you need it), then 15 applications and outreach. System-design basics (below). | |
| **8** | Interview-heavy day: schedule and take every call. Keep applying 10. | |
| **9** | Follow up on everything. Ask interviewers for referrals/feedback. 10 applications. | |
| **10** | Close: respond to offers, ask for timelines, compare (section 10). Keep the pipeline running; the next 2 weeks matter too. | |

## 7. Message templates (edit every one: make line 2 specific)

**Cold email to a founder or engineering lead**
> Subject: A fix for [specific thing] on [Company] (60s video)
>
> Hi [Name],
> I was using [product] and noticed [one specific thing]. I built a quick fix/demo: [link] (60-second walkthrough: [video link]).
> I'm Harsh, a full-stack developer (Next.js, Node.js, Prisma, AI features) who builds products end to end: [portfolio] · [GitHub].
> If you're hiring for [role], I'd love a short chat. If not, no worries; I hope the demo is useful.

**LinkedIn connection note (under 300 characters)**
> Hi [Name], I'm a full-stack developer who builds products end to end. I like what [Company] is doing with [specific thing]. Would love to connect. [portfolio]

**Referral request to an alum (ask for advice first, not a job)**
> Hi [Name], I'm a fellow Pune University grad, now looking for my first engineering role. I saw you're at [Company]. Could I ask you two questions about the team? I've been building [one-line project] and would value your view. Happy to keep it to 10 minutes.

**Follow-up after 5 days (reply on the same thread, add one new thing)**
> Hi [Name], following up. Since I wrote, I [shipped X / fixed Y / recorded a demo of Z]: [link]. Still very interested in [role]. Could we find 15 minutes this week?

**Replying to a recruiter**
> Thanks for reaching out. I'm interested. I'm available for a call [two time windows, IST]. My expected range is [your number]. Résumé attached. Could you share the role's stack and the interview process?

## 8. The three AI projects (2-3 days each; the résumé placeholders point here)

Build one properly. A small, deployed, well-documented project beats three half-finished ones.

**A. Document Q&A API (Backend résumé)**
- Express + TypeScript, Prisma + PostgreSQL (use `pgvector` or store embeddings as JSON to keep it simple).
- Endpoints: `POST /auth/signup|login`, `POST /documents` (upload PDF -> split into chunks -> embed -> store), `POST /ask` (embed question -> top-k chunks -> LLM answers with citations), `GET /history`.
- Prove it: JWT auth, input validation, rate limiting, 15+ tests, an evaluation of 20 questions with accuracy, and p50 latency before/after caching. Deploy on Render or Railway.
- README sections: architecture diagram, how retrieval works, how you evaluated it.

**B. Chat with your data (Full-stack résumé)**
- Next.js frontend with a **streaming** chat UI (server-sent events), saved conversations (Prisma + SQL), file upload, citations shown next to answers. Reuse project A's API if you built it.
- Prove it: Lighthouse scores, loading and error states, keyboard accessibility, mobile layout. Deploy on Vercel. Record a 60-second GIF.

**C. Job-market skills study (Data résumé, and useful to you right now)**
- This kit already collects the data. After a few days of `fetch`, run `python pipeline/jobhunt.py insights`.
- Then: ask an LLM to extract required skills and years of experience from 200 postings, **hand-label 50 yourself**, and report how accurate the LLM was. Add a notebook or a small Next.js dashboard of the findings.
- Publish a LinkedIn post: "I analysed N job postings for junior developers in India. Here is what employers ask for." This post can also bring recruiters to you.

## 9. Interview preparation (about 2-3 hours a day from Day 4)

**DSA (1.5 h/day):** do patterns, not random problems. Arrays and hash maps, two pointers, sliding
window, stack/queue, binary search, linked lists, trees (BFS/DFS), graphs basics, recursion and
DP basics. 3-4 problems a day, and write down the pattern each one used. Practise explaining your
thinking aloud; interviewers grade that as much as the code.

**SQL (30 min/day for 3 days):** joins, GROUP BY / HAVING, subqueries, window functions
(ROW_NUMBER, RANK), indexes and why they help. Almost every backend and data interview asks.

**Project walkthrough (practise out loud):** for each project: problem, why you built it, the
architecture in 3 sentences, **one hard bug or decision** and how you solved it, what you would do
next. Expect "why did you choose X over Y?" for every tool.

**System design for 0-2 years (just the basics):** REST design, status codes, authentication
(sessions vs JWT), database indexing, caching and when, pagination, what to do when an API is slow.

**Behavioural:** prepare 4 stories: a time you were stuck, a disagreement, a mistake, something you
finished under a deadline. Use: situation, what you did, the result.

**Know the company:** read their product, last blog post, and who the founders are. Ask 2 real questions.

## 10. Offers, money and safety

- **Never pay anything to get a job.** Registration fees, "training deposits", paid "guaranteed
  placement": all scams. Beware recruiters who only use WhatsApp or Telegram, "task" or
  "like and earn" jobs, and offer letters from personal Gmail addresses. Verify the company
  domain and the recruiter on LinkedIn. Share Aadhaar/PAN only after a written offer from a
  verified company.
- **Salary:** research the company and role on AmbitionBox, Glassdoor and Levels.fyi, and
  Wellfound for startups. Let them name the range first if you can; if asked, give a range you
  would be happy with. Ask about base vs variable, notice period, joining date, probation, and
  for startups: funding, runway, and whether they are profitable. A first job that teaches you
  a lot with a good team is often worth more than a few more lakh.
- **Several offers or interviews at once:** tell each company honestly where you are in other
  processes; it speeds them up.
- Get the offer **in writing** before you resign or stop interviewing elsewhere.

## 11. If day 10 arrives without an offer

That is normal. Keep the system running at about half the volume, keep building in public (one
post a week), and take paid contract work as a bridge: your end-to-end skill sells directly to
small businesses and founders. Every shipped project is proof for the next interview.
