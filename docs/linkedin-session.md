# LinkedIn post, written by a Claude session (founder, 23 Dec 2026: "yes option B")

A Claude session on the founder's monthly plan writes the Mon/Wed/Fri post. No Anthropic API credit is used.
The engine (`linkedin-personal`, started by the Supabase clock at about 08:10 WAT and by GitHub's own retries) makes a realistic 4:5
photo with the headline and posts it to his LinkedIn. If no checked post is in place it posts nothing and tells him once.

## His settled rules
- Mon, Wed, Fri only. Body 100 to 150 words. Hook at most 140 characters, a question at the end, 3 to 6 hashtags with #SGLearning.
- Thirteen categories: leadership, strategy, manufacturing, finance, economy, tech, interviews, headlines, history, situations,
  career, books, human. At most one manufacturing or finance post a week, so 2-3 of the 3 posts go wider. Never the same category
  as either of the last two posts. Nothing that repeats a topic, hook or lesson from the last 30 days.
- News only when it fits: a timeless history, book, human or career story is as good as a headline.
- Real facts only: every figure, date and quote verified on a credible page (Reuters, Bloomberg, BBC, FT, HBR, McKinsey, World Bank,
  IMF, the company's own filings, a primary source). Never invent a statistic, a quote, an interview or a personal experience.
  Keep confirmed facts apart from estimates and opinions ("an estimated", "analysts expect").
- Tell it as a story (founder, 23 Dec 2026: 'make it in easy humanise english language, relatable story'): open on a scene, a
  moment or a person, in short sentences a school student could read; then the turn; then link it to everyday office life the
  reader has seen themselves; end on a short, punchy line and an easy question about the reader's own work. Never a lecture.
- Simple, human English; no corporate jargon, no motivational quotes, no "In today's fast-paced world", no em-dash, at most one emoji.
  A CEO or COO should learn something new. One practical takeaway.
- Picture: a realistic editorial photograph (the `scene`), no real person's face, no logos, no text in the photo. The engine writes
  the headline (`card.title`, at most 60 characters) over it.

## Steps (by 07:30 WAT on the posting day; the session runs at about 05:20 WAT)
1. `cd ~/arthvan-media && git pull --ff-only`
2. `python -m engine.linkedin_personal history`: the next posting day, the last 30 days' posts and his own posts. Pick a category
   and a subject that the rules above allow.
3. Research with web search. Read the pages, not only the snippets. Two sources for any key figure.
4. Write `content/linkedin_next.json`:
   ```json
   {"date": "YYYY-MM-DD", "asked": true, "item": {
     "id": "live-YYYY-MM-DD", "pillar": "<category>", "hook": "...", "body": "...", "question": "...?",
     "hashtags": ["#Tag1", "#Tag2"], "card": {"title": "headline, at most 60 characters"},
     "facts": "each figure: where it comes from", "sources": ["https://..."],
     "topic": "the subject in a few words", "lesson": "the takeaway in one sentence", "why": "why it is worth discussing",
     "scene": "one realistic photo scene, no text, no logos, no recognisable real person"}}
   ```
5. `python -m engine.linkedin_personal check` until it prints PASS.
6. Commit `content/linkedin_next.json` ("linkedin: post planned for <date>, <topic>") and push.
   Tell the founder nothing; the engine sends him the link, the sources and why, once it is posted.
