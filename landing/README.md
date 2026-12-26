# Qlutch landing page

The public marketing site for Qlutch: one page, static, built with Next.js (App Router),
TypeScript and Tailwind CSS. Motion uses GSAP + ScrollTrigger (scroll sequences),
Lenis (smooth scroll) and Motion (hover, tap, tabs, lightbox).

It lives in `landing/` inside the Qlutch repo and is separate from the Django app.

## Run it

```bash
cd landing
npm install
npm run dev        # http://localhost:3000
npm run build      # static site in landing/out
```

## Edit the content

Everything the page says is in **`content/site.ts`**. You never need to touch the components.

| What | Where in `content/site.ts` | Empty / `null` shows |
| --- | --- | --- |
| Hero headline, pitch, badge, background clip | `hero` (`hero.video`: muted loop, ~18s, H.264 MP4 + poster) | no background |
| About text | `about` | — |
| Founder photo, quote, bio and facts | `founder` | a labelled placeholder slot for photo/quote |
| The team (name, role, square photo) | `team` (`photo` per person, e.g. `/images/team/shreyas.webp`) | their initials on the card |
| Marquee words and figures | `marquee` (figure: batsman, bowler, smash, kick, spike) | — |
| What we do (tournaments, corporate events) | `about.offers` | — |
| February corporate tournament (first section) | `corporate` (`facts`: fill in dates and venue once fixed) | "To be announced" |
| The form behind "Register your interest" | not here: in the Django app, `corporate/event.py` (name, reply-by date) and `corporate/models.py` (the answers to pick from) | — |
| Other dates, listed under it | `fixtures` | list hidden |
| Past tournaments: photos, facts, results | `season1`, `season2` (tabs are listed in `PastTournaments.tsx`) | — |
| Goal and pillars | `goal` | — |
| Tournament clips (under Past tournaments) | `clips` | labelled placeholder tiles |
| Google reviews / Instagram comments / video testimonials | `reviews.google`, `reviews.instagram`, `reviews.video` | labelled placeholder cards |
| "Review us on Google" link | `brand.googleReviewUrl` | a disabled "Soon" button |
| Sports and their status | `sports` (`organised` or `coming_soon`) | — |
| Why choose us statements and closing line | `whyUs` | — |
| Sponsors | `sponsors` | strip hidden |
| Phone, email, WhatsApp, Instagram, tagline | `brand` | — |

Never put made-up reviews or quotes in the file: empty lists already show honest placeholders.

### Adding a review

```ts
google: [
  { name: "Full name as on Google", rating: 5, text: "Their review text", date: "2026-12-08" },
],
instagram: [
  { handle: "their_handle", text: "Their comment", likes: 12, postUrl: "https://www.instagram.com/p/..." },
],
```

## Adding a clip

1. Put the raw video anywhere on your computer.
2. From the `landing` folder run (needs `ffmpeg`, install with `brew install ffmpeg`):

   ```bash
   ./scripts/encode-clip.sh ~/Downloads/final-over.mov final-over
   ```

   This writes `public/videos/final-over.mp4` (H.264), `.webm` (VP9) and `.jpg` (poster),
   trims to 30 s (`MAX_SECONDS=15 ./scripts/...` for shorter), keeps each under ~5 MB, and
   prints a block to paste into `clips` in `content/site.ts`.
3. Fill in the title, venue and date in that block. Add `featured: true` to the one clip
   that should get the big tile.

Clips are served from `public/videos` (fine for a handful of clips on Vercel). If the
library grows past ~20 clips, move them to a video host such as Cloudinary and put the
full URLs in `mp4`, `webm` and `poster`; nothing else changes.

Video testimonials use the same script; paste them into `reviews.video` instead.

### Adding photos

Convert to WebP (keeps the page fast) and put them in `public/images`:

```bash
cwebp -q 80 photo.jpg -o public/images/season2-final.webp
```

Then add `{ src, alt, width, height }` to a `photos` list. `alt` describes what is in the
picture; width and height are the file's pixel size (`sips -g pixelWidth -g pixelHeight file`).

## Share image

`app/opengraph-image.png` is the preview WhatsApp and Instagram show for links.
Its source is `scripts/og/og.html`; after editing it run `./scripts/make-og.sh` (needs Chrome).

## Deploy (Vercel)

1. Import the repo in Vercel and set **Root Directory** to `landing`.
2. Framework preset: Next.js. No environment variables needed.
3. Share previews use the Vercel domain automatically (`VERCEL_PROJECT_PRODUCTION_URL`).
   With a custom domain later, set `brand.siteUrl` in `content/site.ts`.

## Phone tabs

Under 640px the page is split into five tabs (Home, Events, About, Results, Team). It is still one
page: `components/chrome/tabs.ts` lists the tabs, and the "Phone tabs" block at the end of
`app/globals.css` shows the sections that belong to the open one. A new section needs a line in both,
or phones will not show it.

## Motion and accessibility notes

- Reduced motion (`prefers-reduced-motion`): no intro, no smooth scroll, no pinning,
  no sideways timeline, no tilt. The hero video and the orange strip still play (slower strip).
- Touch devices: no custom cursor, native scrolling, Goal and Vision stack vertically.
- The intro plays once per browser session and any click, key or scroll skips it.
- Only `transform` and `opacity` are animated (plus one text colour fade in About).

Lighthouse (mobile, local static export, 6 Dec 2026): Performance 99, Accessibility 100,
Best Practices 100, SEO 100.
