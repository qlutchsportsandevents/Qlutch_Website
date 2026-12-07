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

export interface Stat {
  value: number;
  /** Text right after the number, e.g. "-a-side" */
  suffix?: string;
  label: string;
}

export interface VisionStep {
  phase: "Now" | "Next" | "Then";
  title: string;
  points: string[];
}

export interface Photo {
  /** Path in /public, e.g. "/images/season1-group.webp" */
  src: string;
  /** Describe what is in the picture, for screen readers. */
  alt: string;
  width: number;
  height: number;
}

export interface TeamMember {
  name: string;
  role: string;
}

export interface Fixture {
  /** Shown as written, e.g. "December" or "12 Jan" */
  when: string;
  title: string;
  detail: string;
  kind: "open" | "corporate";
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
    /** Opens a DM to Qlutch on Instagram. Used by every "Register a team" button. */
    registerUrl: `https://ig.me/m/${instagram}`,
    /** Your Google Business "write a review" link. null hides nothing: the button shows as "coming soon". */
    googleReviewUrl: null as string | null,
    /** Footer contact. null shows a placeholder. */
    phone: "+91 89399 15512" as string | null,
    email: "qlutchsportsandevents@gmail.com" as string | null,
    /** WhatsApp chat link for the same number (country code, no + or spaces). */
    whatsappUrl: "https://wa.me/918939915512" as string | null,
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
    headline: ["Play like", "it's the", "final."],
    pitch:
      "Cricket tournaments for teams and sports events for companies, run start to finish by Qlutch in Chennai. You bring the team. We handle the rest.",
    badge: "Chennai · Est. 2026",
    /**
     * Optional looping background clip (muted). null shows the animated ball instead.
     * e.g. { mp4: "/videos/hero.mp4", webm: "/videos/hero.webm", poster: "/videos/hero.jpg" }
     */
    video: null as { mp4: string; webm?: string; poster: string } | null,
  },

  /** Only real numbers. These count up when scrolled into view. */
  stats: [
    { value: 8, label: "Teams in Season 1" },
    { value: 15, label: "Matches in one day" },
    { value: 6, label: "Overs a side" },
    { value: 7, suffix: "-a-side", label: "Players a team" },
  ] satisfies Stat[],

  marquee: [
    "Tennis-ball cricket",
    "7-a-side",
    "6 overs",
    "Play like it's the final",
    "Chennai",
    "Turn up and play",
    "Unleash your inner athlete",
    "Corporate sports events",
    "Play. Compete. Qlutch it.",
  ],

  about: {
    heading: "We run the tournament. You play it.",
    /** Each string reveals as its own line. */
    lines: [
      "Qlutch is a sports and event management company from Chennai.",
      "We organise tournaments for teams and players, and sports events for companies.",
      "We play competitive sport ourselves, so we care about fair rules, good umpiring and a well-run match day.",
      "Teams just turn up and play.",
    ],
    handles: ["Venue", "Fixtures", "Umpiring", "Scoring", "Prizes"],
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
      "Aaditya founded Qlutch and runs it with a small team of people who play the game themselves.",
      "He is a left-arm spinner who plays 1st Division league cricket in Chennai, so he knows what a well-run tournament feels like from the middle.",
    ],
    /** Short facts shown under the bio. */
    facts: [
      { k: "Plays", v: "1st Division league, Chennai" },
      { k: "Bowls", v: "Left-arm spin" },
      { k: "Also", v: "State and TNCA league cricket" },
    ],
    /** Portrait photo path, e.g. "/images/aaditya.webp". null shows a placeholder slot. */
    photo: "/images/aaditya.webp" as string | null,
    /** Aaditya's own words only. null shows a placeholder slot. Never invent one. */
    quote: "Unleash your inner athlete." as string | null,
  },

  /** The people behind Qlutch, shown under the founder. */
  team: [
    { name: "Aditya Nathan", role: "Plays 2nd Division cricket for MCC" },
    { name: "Shreyas", role: "Works at EY and plays for the Eccentrics league team" },
    { name: "Anirudh", role: "Advocate; plays 2nd Division cricket for Egmore" },
    { name: "Siva", role: "Works at Santan" },
    { name: "Aadarsh", role: "Editor; first-year B.Tech (AI) student at Newton School of Technology" },
    { name: "Taher Hamid", role: "Official photographer; owner of Hamid Traders" },
  ] satisfies TeamMember[],

  /** Season 1, shown with its photos in the Season 1 section. */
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
  },

  /** What's next. Update as dates are fixed. */
  fixtures: [
    { when: "December", kind: "open", title: "Box cricket tournament, open to all teams", detail: "Our next public tournament after Season 1." },
    { when: "January", kind: "corporate", title: "Internal tennis-ball tournament", detail: "For the employees of a multinational bank." },
    { when: "January", kind: "corporate", title: "Selection trials", detail: "For a corporate cricket team." },
    { when: "February", kind: "open", title: "Semi-corporate tournament", detail: "A tournament for company and community teams." },
  ] satisfies Fixture[],

  goal: {
    statement: "Every tournament run properly. Then a lot more of them.",
    pillars: [
      {
        title: "Run every tournament properly",
        text: "Fixtures on time, honest scoring, prizes paid on the day.",
      },
      {
        title: "Grow a regular circuit in Chennai",
        text: "Not one-off events: a season of tournaments teams can plan around.",
      },
      {
        title: "Take that standard to inter-corporate leagues",
        text: "The same match-day quality, built for company teams.",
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
      format: "Tennis-ball · 7-a-side · 6 overs",
      icon: "cricket",
    },
    { id: "football", name: "Football", status: "coming_soon", icon: "football" },
    { id: "badminton", name: "Badminton", status: "coming_soon", icon: "badminton" },
    { id: "pickleball", name: "Pickleball", status: "coming_soon", icon: "pickleball" },
    { id: "volleyball", name: "Volleyball", status: "coming_soon", icon: "volleyball" },
  ] satisfies Sport[],

  vision: [
    {
      phase: "Now",
      title: "Turf tournaments in Chennai",
      points: [
        "One-day tennis-ball cricket tournaments",
        "Season 1, the Qlutch Champions Trophy, played 5 Dec 2026",
      ],
    },
    {
      phase: "Next",
      title: "Corporate events and inter-corporate leagues",
      points: [
        "Sports days, in-house leagues and selection trials",
        "Inter-company tournaments with the same match-day standard",
      ],
    },
    {
      phase: "Then",
      title: "More sports and the Qlutch app",
      points: [
        "Live scores and leaderboards",
        "Player profiles",
        "Find a team if you play solo",
      ],
    },
  ] satisfies VisionStep[],

  cta: {
    headline: ["Your team.", "Our tournament."],
    text: "Register your team for our next tournament, or talk to us about a sports event for your company.",
  },

  /** Past and present sponsors. SiXiT sponsored the first tournament only. */
  sponsors: [{ name: "SiXiT", logo: "/brand/sixit.png", note: "Season 1 sponsor · 5 Dec 2026" }] as Sponsor[],
};

export type Site = typeof site;
