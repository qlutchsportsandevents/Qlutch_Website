/**
 * Everything the landing page says lives in this one file.
 *
 * How to edit:
 * - Change any text between quotes and save. Keep the commas and brackets as they are.
 * - Empty lists ([]) show clearly labelled placeholder cards on the site, never fake content.
 * - `null` means "not provided yet": the site shows a placeholder slot for it.
 * - Dates are written as YYYY-MM-DD.
 * - Video and image paths start with / and point into the landing/public folder
 *   (e.g. "/videos/final-day.mp4" is landing/public/videos/final-day.mp4).
 *   See README.md, "Adding a clip".
 */

/* ------------------------------------------------------------------ types */

export type IconName =
  | "cricket"
  | "football"
  | "badminton"
  | "pickleball"
  | "volleyball"
  | "basketball";

export type SportStatus = "organised" | "coming_soon";

export interface Sport {
  id: string;
  name: string;
  status: SportStatus;
  /** One line about the format, shown on organised cards. */
  format?: string;
  icon: IconName;
}

export interface Clip {
  id: string;
  /** Tournament name, shown in the caption. */
  title: string;
  venue: string;
  /** YYYY-MM-DD */
  date: string;
  mp4: string;
  webm?: string;
  poster: string;
  orientation: "vertical" | "landscape";
  /** The featured clip gets the big tile. Mark one. */
  featured?: boolean;
}

export interface GoogleReview {
  name: string;
  rating: 1 | 2 | 3 | 4 | 5;
  text: string;
  /** YYYY-MM-DD */
  date: string;
}

export interface InstagramComment {
  /** Without the @ */
  handle: string;
  text: string;
  likes: number;
  /** Optional link to the post the comment is on. */
  postUrl?: string;
}

export interface VideoTestimonial {
  name: string;
  /** e.g. "Captain, Team X". Optional. */
  caption?: string;
  mp4: string;
  webm?: string;
  poster: string;
}

export interface Reason {
  /** Set in big type in the middle of the wheel. */
  title: string;
  /** One or two words, shown under the figure on the wheel. */
  short: string;
  /** Which moving sport figure rides the wheel. */
  figure: FigureName;
  text: string;
}

export interface Photo {
  /** Path in /public, e.g. "/images/season1-group.webp" */
  src: string;
  /** Describe what is in the picture, for screen readers. */
  alt: string;
  width: number;
  height: number;
}

/** The moving sport figures in the marquee (components/ui/Pictograms.tsx). */
export type FigureName = "batsman" | "bowler" | "smash" | "kick" | "spike";

export interface TeamMember {
  name: string;
  role: string;
  /** Square photo, e.g. "/images/team/shreyas.webp". Leave out to show their initials. */
  photo?: string;
}

export interface Fixture {
  /** Shown as written, e.g. "December" or "12 Jan" */
  when: string;
  title: string;
  detail: string;
}

export interface Innings {
  team: string;
  /** "runs/wickets", e.g. "75/1" */
  score: string;
  /** Overs batted, e.g. "5.1" */
  overs: string;
}

export interface Result {
  /** "Final", "Semi-final 1" or "Group A" */
  stage: string;
  /** Batted first. */
  first: Innings;
  second: Innings;
  /** As CricHeroes words it, e.g. "won by 32 runs" (the winner's name is added). */
  margin: string;
  winner: "first" | "second";
}

export interface TableRow {
  team: string;
  played: number;
  won: number;
  lost: number;
  points: number;
  /** Net run rate, signed, e.g. "+3.560". Leave out if unknown: the column is dropped. */
  nrr?: string;
}

/** A season's results, shown by components/sections/SeasonResults.tsx. */
export interface SeasonResultsData {
  /** CricHeroes page with the full scorecards. */
  source: string;
  champion: string;
  runnerUp: string;
  /** How teams went through, shown under the tables. */
  note: string;
  /** Final first, then any semi-finals. */
  knockouts: Result[];
  /** The top two in each table are marked as going through. */
  tables: { name: string; rows: TableRow[] }[];
  /** Every match before the knockouts. */
  league: Result[];
}

export interface Sponsor {
  name: string;
  /** What they sponsored, shown under the name. */
  note?: string;
  /** Path to a logo in /public. Without one, the name is shown in type. */
  logo?: string;
  url?: string;
}

/* ------------------------------------------------------------------ content */

const instagram = "qlutch_sports";

export const site = {
  brand: {
    name: "Qlutch",
    /** Longer name, used in the footer and page title. */
    company: "Qlutch Sports & Events",
    tagline: "Unleash your inner athlete",
    signoff: "Play. Compete. Qlutch it.",
    fullForm: "Quality League United Tournaments and Championships",
    city: "Chennai",
    founded: 2026,
    instagram,
    instagramUrl: `https://www.instagram.com/${instagram}/`,
    /** Your Google Business "write a review" link. null hides the button. */
    googleReviewUrl: null as string | null,
    /** Footer contact. null shows a placeholder. */
    phone: "+91 89399 15512" as string | null,
    email: "qlutchsportsandevents@gmail.com" as string | null,
    /** WhatsApp chat link for the same number (country code, no + or spaces). */
    whatsappUrl: "https://wa.me/918939915512" as string | null,
    /** Same chat, for a captain who needs a hand, with a message already typed in. */
    whatsappRegisterUrl: `https://wa.me/918939915512?text=${encodeURIComponent(
      "Hi Qlutch, I need a hand registering my team for your next tournament.\nTeam name: \nCaptain: ",
    )}` as string | null,
    /** Same chat, for a company entering the corporate tournament. */
    whatsappCorporateUrl: `https://wa.me/918939915512?text=${encodeURIComponent(
      "Hi Qlutch, we'd like to enter our company in the February Inter-Corporate Cricket Ball Tournament.\nCompany: \nContact person: ",
    )}` as string | null,
    /** Same chat, for a company with an event idea. */
    whatsappIdeaUrl: `https://wa.me/918939915512?text=${encodeURIComponent(
      "Hi Qlutch, we have an idea for a sports event.\nCompany: \nOur idea: ",
    )}` as string | null,
    /**
     * The live address, used for share previews. On Vercel this is filled in
     * automatically from the domain Vercel gives the project; set it here once you
     * have a custom domain (e.g. "https://qlutch.in").
     */
    siteUrl: process.env.VERCEL_PROJECT_PRODUCTION_URL
      ? `https://${process.env.VERCEL_PROJECT_PRODUCTION_URL}`
      : "http://localhost:3000",
  },

  hero: {
    /** Each string is one line of the big headline. */
    headline: ["UNLEASH", "YOUR", "INNER ATHLETE."],
    pitch:
      "Driven by sport, built on experience. We organise competitive tournaments and corporate sporting events, bringing athletes' insights and professional execution to every game.",
    /** Shorter pitch for phones, so both buttons fit on the first screen. */
    pitchShort: "Competitive cricket and corporate sports events in Chennai, run by players.",
    badge: "Chennai · Est. 2026",
    /**
     * Looping, muted background clip behind the headline (null shows none).
     * Stand-in: 18s of Season 1 match action cut from the highlights reel. Swap in the better
     * footage when it arrives: 1280px wide H.264 MP4, no audio, ~3–4 MB, plus a poster frame.
     */
    video: {
      mp4: "/videos/hero-season1.mp4",
      poster: "/images/hero-season1-poster.webp",
    } as { mp4: string; webm?: string; poster: string } | null,
  },

  /**
   * The orange strip under the hero. Each word is followed by a moving sport figure:
   * batsman, bowler, smash (badminton), kick (football) or spike (volleyball).
   */
  marquee: [
    { text: "Cricket", figure: "batsman" },
    { text: "Football", figure: "kick" },
    { text: "Play like it's the final", figure: "bowler" },
    { text: "Badminton", figure: "smash" },
    { text: "Volleyball", figure: "spike" },
    { text: "Unleash your inner athlete", figure: "batsman" },
    { text: "Corporate sports events", figure: "kick" },
    { text: "Play. Compete. Qlutch it.", figure: "smash" },
  ] satisfies { text: string; figure: FigureName }[],

  /**
   * The next big tournament, first on the page after the hero.
   * Fill in a fact's value once it is fixed; null shows "To be announced".
   */
  corporate: {
    /** Each string is one line of the heading. The last is orange. */
    heading: ["Inter-Corporate", "Cricket Ball", "Tournament"],
    month: "February",
    year: "2027",
    pitch: "Your company against the rest. Pick your best players, put your company's name on the scoreboard and settle it on the pitch.",
    facts: [
      { k: "Open to", v: "Company teams" },
      { k: "Played with", v: "Cricket ball" },
      { k: "Match dates", v: null },
      { k: "Venue", v: null },
    ] as { k: string; v: string | null }[],
    note: "Message us now and we'll send you the dates, venue and entry details as soon as they're fixed.",
  },

  about: {
    heading: "The Qlutch Way",
    /** Each string reveals as its own line. */
    lines: [
      "Qlutch is a Chennai-based sports and event management company specialising in competitive tournaments and corporate sporting events. Founded by active competitive athletes, we bring firsthand game knowledge to ensure strict rules, certified umpiring and seamless match-day execution.",
      "From open and league tournaments for local and community teams to corporate sports days, inter-company competitions and in-house leagues, we deliver engaging sporting experiences across multiple disciplines, including cricket, football, badminton, pickleball and volleyball for all. From planning and coordination to flawless event execution, we bring every game to life.",
    ],
    /** The two kinds of work, shown as cards. */
    offers: [
      {
        title: "Sports tournaments",
        text: "Open and league tournaments for local and community teams, from box cricket to full-day multi-sport events.",
      },
      {
        title: "Corporate events",
        text: "Sports days, inter-company tournaments and in-house leagues for companies, including selection trials for company teams.",
      },
    ],
  },

  founder: {
    name: "Aaditya",
    fullName: "B. Aaditya",
    role: "Founder, Qlutch",
    bio: [
      "A cricketer since the age of five, Aaditya has played the game at multiple levels, all the way to the Tamil Nadu Ranji Trophy probables. Today he is a professional cricketer and left-arm spin bowler, as passionate about the game as ever.",
      "Along the way he has met, learned from and been mentored by senior cricketers. He knows what players want from a match day because he is one of them.",
      "Qlutch was founded by Aaditya and his friends. With experience across state-level and TNCA league cricket, Qlutch is driven by a vision to create professionally managed tournaments built on sporting integrity, fair competition and high standards of execution.",
    ],
    /** Short facts shown under the bio. */
    facts: [
      { k: "Playing since", v: "Age five" },
      { k: "Today", v: "Professional cricketer, left-arm spin" },
      { k: "Mentored by", v: "Senior cricketers" },
    ],
    /** Portrait photo path, e.g. "/images/aaditya.webp". null shows a placeholder slot. */
    photo: "/images/aaditya.webp" as string | null,
    /** Aaditya's own words only. null shows a placeholder slot. Never invent one. */
    quote: "Play forever. Age never." as string | null,
  },

  /** The people behind Qlutch, shown under the founder. */
  team: [
    { name: "Adityanathan", photo: "/images/team/adityanathan.webp", role: "Represents MCC in TNCA 2nd Division cricket" },
    { name: "Shreyas", photo: "/images/team/shreyas.webp", role: "Consultant at EY; has represented multiple teams in TNCA 3rd Division cricket" },
    { name: "Anirudh", photo: "/images/team/anirudh.webp", role: "Advocate; represents Egmore CC in TNCA 2nd Division cricket" },
    { name: "Siva", photo: "/images/team/siva.webp", role: "Works at Santan; recreational cricketer and badminton player" },
    { name: "Aadarsh", photo: "/images/team/aadarsh.webp", role: "Editor; first-year B.Tech (AI) student at Newton School of Technology" },
    { name: "Taher Hamid", photo: "/images/team/taher.webp", role: "Official photographer; owner of Hamid Traders" },
  ] satisfies TeamMember[],

  /** Season 1. Its photos lead the Past tournaments section. */
  season1: {
    name: "Qlutch Champions Trophy",
    date: "2026-12-05",
    venue: "OMR Sports Arena, Chennai",
    summary:
      "Our first tournament: 8 teams of box cricket, 15 matches in one day, 6 overs a side.",
    /** The first photo gets the big tile, the second a wide one. */
    photos: [
      { src: "/images/season1-group.webp", alt: "Players and organisers with the trophies and medals after the Qlutch Champions Trophy", width: 1450, height: 760 },
      { src: "/images/season1-huddle.webp", alt: "Players talking on the turf between matches", width: 1059, height: 706 },
      { src: "/images/season1-team-yellow.webp", alt: "A team in yellow and black shirts posing with a trophy", width: 1300, height: 860 },
      { src: "/images/season1-trophy-team.webp", alt: "A team holding up a trophy in front of a cricket mural", width: 1090, height: 722 },
      { src: "/images/season1-presentation-1.webp", alt: "A trophy being presented to a player", width: 730, height: 560 },
      { src: "/images/season1-presentation-2.webp", alt: "A trophy being presented to a player on the turf", width: 920, height: 710 },
      { src: "/images/season1-trophies.webp", alt: "A team with their medals and trophies on the turf", width: 840, height: 700 },
      { src: "/images/season1-team-talk.webp", alt: "Players gathered on the turf before a match", width: 900, height: 750 },
    ] satisfies Photo[],

    /** Results, from CricHeroes. Top two in each group went through to the semi-finals. */
    results: {
      source: "https://cricheroes.com/tournament/2292300/qlutch-champions-trophy-season-1/matches/past-matches",
      champion: "Chengalpattu Street CRICKETERS",
      runnerUp: "Tornadoz",
      note: "Top two in each group went through. Teams level on points are split by net run rate.",
      /** Final first, then the semi-finals. */
      knockouts: [
        { stage: "Final", first: { team: "Chengalpattu Street CRICKETERS", score: "75/1", overs: "6.0" }, second: { team: "Tornadoz", score: "43/5", overs: "5.1" }, margin: "won by 32 runs", winner: "first" },
        { stage: "Semi-final 1", first: { team: "Tornadoz", score: "62/3", overs: "6.0" }, second: { team: "RETIRED VI", score: "57/1", overs: "6.0" }, margin: "won by 5 runs", winner: "first" },
        { stage: "Semi-final 2", first: { team: "Chengalpattu Street CRICKETERS", score: "78/4", overs: "6.0" }, second: { team: "CricIT Super Kings", score: "26/5", overs: "4.1" }, margin: "won by 52 runs", winner: "first" },
      ] satisfies Result[],
      tables: [
        {
          name: "Group A",
          rows: [
            { team: "RETIRED VI", played: 3, won: 2, lost: 1, points: 4, nrr: "+3.560" },
            { team: "CricIT Super Kings", played: 3, won: 2, lost: 1, points: 4, nrr: "+1.710" },
            { team: "Og titans", played: 3, won: 2, lost: 1, points: 4, nrr: "-0.437" },
            { team: "TopGun Falcons", played: 3, won: 0, lost: 3, points: 0, nrr: "-4.602" },
          ] satisfies TableRow[],
        },
        {
          name: "Group B",
          rows: [
            { team: "Chengalpattu Street CRICKETERS", played: 3, won: 2, lost: 1, points: 4, nrr: "+6.444" },
            { team: "Tornadoz", played: 3, won: 2, lost: 1, points: 4, nrr: "+4.909" },
            { team: "Black Knights", played: 3, won: 2, lost: 1, points: 4, nrr: "+3.091" },
            { team: "KVI Maindans", played: 3, won: 0, lost: 3, points: 0, nrr: "-13.667" },
          ] satisfies TableRow[],
        },
      ],
      /** The 12 group matches, in the order they were played. */
      league: [
        { stage: "Group A", first: { team: "TopGun Falcons", score: "47/4", overs: "6.0" }, second: { team: "CricIT Super Kings", score: "51/3", overs: "4.5" }, margin: "won by 3 wickets", winner: "second" },
        { stage: "Group A", first: { team: "Og titans", score: "44/2", overs: "6.0" }, second: { team: "RETIRED VI", score: "45/0", overs: "3.3" }, margin: "won by 7 wickets", winner: "second" },
        { stage: "Group A", first: { team: "RETIRED VI", score: "78/0", overs: "6.0" }, second: { team: "TopGun Falcons", score: "30/4", overs: "6.0" }, margin: "won by 48 runs", winner: "first" },
        { stage: "Group A", first: { team: "Og titans", score: "71/1", overs: "6.0" }, second: { team: "CricIT Super Kings", score: "65/4", overs: "6.0" }, margin: "won by 6 runs", winner: "first" },
        { stage: "Group A", first: { team: "RETIRED VI", score: "59/3", overs: "6.0" }, second: { team: "CricIT Super Kings", score: "61/2", overs: "4.3" }, margin: "won by 4 wickets", winner: "second" },
        { stage: "Group A", first: { team: "Og titans", score: "85/2", overs: "6.0" }, second: { team: "TopGun Falcons", score: "69/1", overs: "6.0" }, margin: "won by 16 runs", winner: "first" },
        { stage: "Group B", first: { team: "Black Knights", score: "107/1", overs: "6.0" }, second: { team: "KVI Maindans", score: "35/5", overs: "5.2" }, margin: "won by 72 runs", winner: "first" },
        { stage: "Group B", first: { team: "Chengalpattu Street CRICKETERS", score: "71/1", overs: "6.0" }, second: { team: "Tornadoz", score: "63/3", overs: "6.0" }, margin: "won by 8 runs", winner: "first" },
        { stage: "Group B", first: { team: "Black Knights", score: "54/2", overs: "6.0" }, second: { team: "Chengalpattu Street CRICKETERS", score: "50/4", overs: "6.0" }, margin: "won by 4 runs", winner: "first" },
        { stage: "Group B", first: { team: "Tornadoz", score: "116/4", overs: "6.0" }, second: { team: "KVI Maindans", score: "54/1", overs: "6.0" }, margin: "won by 62 runs", winner: "first" },
        { stage: "Group B", first: { team: "Black Knights", score: "44/3", overs: "6.0" }, second: { team: "Tornadoz", score: "45/1", overs: "3.4" }, margin: "won by 8 wickets", winner: "second" },
        { stage: "Group B", first: { team: "Chengalpattu Street CRICKETERS", score: "144/2", overs: "6.0" }, second: { team: "KVI Maindans", score: "32/4", overs: "6.0" }, margin: "won by 112 runs", winner: "first" },
      ] satisfies Result[],
    } satisfies SeasonResultsData,
  },

  /** Season 2. Add a photos list here (like season1) when there are pictures. */
  season2: {
    name: "Qlutch Champions Trophy",
    date: "2026-12-20",
    venue: "OMR Sports Arena, Chennai",
    summary: "Back two weeks later: 6 teams, 10 matches in one day, 6 overs a side.",

    /** Results, from CricHeroes. The table is worked out from the nine league results (2 points a win). */
    results: {
      source: "https://cricheroes.com/tournament/2326979/qlutch-champions-trophy-season-2/matches/past-matches",
      champion: "CricIT Super Kings",
      runnerUp: "Time Pass (Power Hands)",
      note: "The top two, both unbeaten, went through to the final.",
      knockouts: [
        { stage: "Final", first: { team: "CricIT Super Kings", score: "65/5", overs: "6.0" }, second: { team: "Time Pass (Power Hands)", score: "56/2", overs: "6.0" }, margin: "won by 9 runs", winner: "first" },
      ],
      tables: [
        {
          name: "League table",
          rows: [
            { team: "CricIT Super Kings", played: 3, won: 3, lost: 0, points: 6 },
            { team: "Time Pass (Power Hands)", played: 3, won: 3, lost: 0, points: 6 },
            { team: "Chengalpattu Street CRICKETERS", played: 3, won: 2, lost: 1, points: 4 },
            { team: "CORI WARRIORS", played: 3, won: 1, lost: 2, points: 2 },
            { team: "Team Tornadoz", played: 3, won: 0, lost: 3, points: 0 },
            { team: "SG Warriors", played: 3, won: 0, lost: 3, points: 0 },
          ],
        },
      ],
      /** The nine league matches, in the order they were played. */
      league: [
        { stage: "League", first: { team: "Time Pass (Power Hands)", score: "127/1", overs: "6.0" }, second: { team: "CORI WARRIORS", score: "21/3", overs: "6.0" }, margin: "won by 106 runs", winner: "first" },
        { stage: "League", first: { team: "Time Pass (Power Hands)", score: "76/1", overs: "6.0" }, second: { team: "SG Warriors", score: "53/2", overs: "6.0" }, margin: "won by 23 runs", winner: "first" },
        { stage: "League", first: { team: "Team Tornadoz", score: "27/3", overs: "6.0" }, second: { team: "Time Pass (Power Hands)", score: "28/3", overs: "5.5" }, margin: "won by 6 wickets", winner: "second" },
        { stage: "League", first: { team: "CricIT Super Kings", score: "120/1", overs: "6.0" }, second: { team: "SG Warriors", score: "72/0", overs: "6.0" }, margin: "won by 48 runs", winner: "first" },
        { stage: "League", first: { team: "SG Warriors", score: "5/5", overs: "2.5" }, second: { team: "Chengalpattu Street CRICKETERS", score: "7/1", overs: "0.4" }, margin: "won by 5 wickets", winner: "second" },
        { stage: "League", first: { team: "Chengalpattu Street CRICKETERS", score: "23/5", overs: "5.0" }, second: { team: "CORI WARRIORS", score: "25/0", overs: "1.4" }, margin: "won by 10 wickets", winner: "second" },
        { stage: "League", first: { team: "CORI WARRIORS", score: "20/5", overs: "5.4" }, second: { team: "CricIT Super Kings", score: "24/1", overs: "1.2" }, margin: "won by 4 wickets", winner: "second" },
        { stage: "League", first: { team: "CricIT Super Kings", score: "89/0", overs: "6.0" }, second: { team: "Team Tornadoz", score: "58/3", overs: "6.0" }, margin: "won by 31 runs", winner: "first" },
        { stage: "League", first: { team: "Chengalpattu Street CRICKETERS", score: "79/2", overs: "6.0" }, second: { team: "Team Tornadoz", score: "23/4", overs: "6.0" }, margin: "won by 56 runs", winner: "first" },
      ],
    } satisfies SeasonResultsData,
  },

  /** Other dates on the calendar, listed under the corporate tournament. */
  fixtures: [
    { when: "January", title: "Internal tennis-ball tournament", detail: "For the employees of a multinational bank." },
    { when: "January", title: "Selection trials", detail: "For a corporate cricket team." },
  ] satisfies Fixture[],

  goal: {
    statement: "Promoting fitness. Building teams. Creating experiences.",
    text: "Our goal is to inspire people to take up fitness while making it an enjoyable experience by encouraging active participation and team building through sport. As a sports and event management company, we strive to create professionally organised tournaments, engaging corporates and competitive platforms that bring people together. Through every event, we aim to promote healthier lifestyles, strengthen team spirit and deliver memorable sporting experiences built on passion, fair play and excellence.",
    pillars: [
      {
        title: "Promoting fitness",
        text: "Inspiring people to take up fitness and making it an enjoyable experience.",
      },
      {
        title: "Building teams",
        text: "Active participation and team spirit, built through sport.",
      },
      {
        title: "Creating experiences",
        text: "Memorable sporting experiences built on passion, fair play and excellence.",
      },
    ],
  },

  /** Add clips here (see README.md). Empty shows placeholder tiles. */
  clips: [] as Clip[],

  reviews: {
    google: [] as GoogleReview[],
    instagram: [] as InstagramComment[],
    video: [] as VideoTestimonial[],
  },

  sports: [
    {
      id: "cricket",
      name: "Cricket",
      status: "organised",
      icon: "cricket",
    },
    { id: "football", name: "Football", status: "organised", icon: "football" },
    { id: "badminton", name: "Badminton", status: "organised", icon: "badminton" },
    { id: "pickleball", name: "Pickleball", status: "organised", icon: "pickleball" },
    { id: "volleyball", name: "Volleyball", status: "organised", icon: "volleyball" },
  ] satisfies Sport[],

  whyUs: {
    reasons: [
      {
        title: "Your idea, made real",
        short: "Your idea",
        figure: "bowler",
        text: "Is there something new your company wants to try or organise? Bring it to us. We're there to make it come true.",
      },
      {
        title: "Your chance to play",
        short: "Your chance",
        figure: "batsman",
        text: "If you've always had the passion but never had the chance, this is your invitation. Come and play, and unleash the sporting star in you.",
      },
      {
        title: "Ignite your inner child",
        short: "Inner child",
        figure: "kick",
        text: "Leave the desk behind for a day. Run, dive, shout and celebrate the way you did when you were ten.",
      },
      {
        title: "Memories that stay",
        short: "Memories",
        figure: "spike",
        text: "The last-over finish, the team photo, the story everyone retells at work on Monday. Fun on the day and memorable long after.",
      },
    ] satisfies Reason[],
    /** The big closing line. The second part is orange. */
    closing: ["Enjoy the game.", "Leave the rest to us."],
  },

  cta: {
    headline: ["Your team.", "Our tournament."],
    text: "Register your team for our next tournament, or talk to us about a sports event for your company.",
  },

  /** Past and present sponsors. SiXiT sponsored the first tournament only. */
  sponsors: [{ name: "SiXiT", logo: "/brand/sixit.png", note: "Season 1 sponsor · 5 Dec 2026" }] as Sponsor[],
};

export type Site = typeof site;
