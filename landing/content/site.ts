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
      "Turf cricket tournaments in Chennai, run start to finish by Qlutch. You bring the team. We handle the rest.",
    badge: "Chennai · Est. 2026",
    /**
     * Optional looping background clip (muted). null shows the animated ball instead.
     * e.g. { mp4: "/videos/hero.mp4", webm: "/videos/hero.webm", poster: "/videos/hero.jpg" }
     */
    video: null as { mp4: string; webm?: string; poster: string } | null,
  },

  /** Only real numbers. These count up when scrolled into view. */
  stats: [
    { value: 8, label: "Teams" },
    { value: 7, suffix: "-a-side", label: "Players a team" },
    { value: 6, label: "Overs an innings" },
    { value: 1, suffix: "-day", label: "Format" },
  ] satisfies Stat[],

  marquee: [
    "Tennis-ball cricket",
    "7-a-side",
    "6 overs",
    "Play like it's the final",
    "Chennai",
    "Turn up and play",
    "Inter-corporate leagues next",
  ],

  about: {
    heading: "We run the tournament. You play it.",
    /** Each string reveals as its own line. */
    lines: [
      "Qlutch is a sports event company from Chennai.",
      "We book the turf, set the fixtures and keep the score.",
      "We sort the prizes and make the day feel like a final.",
      "Teams just turn up and play.",
    ],
    handles: ["Venue", "Fixtures", "Scoring", "Prizes", "Match-day experience"],
  },

  founder: {
    name: "Aaditya",
    role: "Founder, Qlutch",
    bio: [
      "Aaditya founded Qlutch and runs it with a team of four.",
      "He has played state and TNCA league cricket as a left-arm spinner from Chennai, so he knows what a well-run tournament feels like from the middle.",
    ],
    /** Portrait photo path, e.g. "/images/aaditya.jpg". null shows a placeholder slot. */
    photo: null as string | null,
    /** Aaditya's own words only. null shows a placeholder slot. Never invent one. */
    quote: null as string | null,
  },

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
        "First one played 5 Dec 2026 at OMR Sports Arena",
      ],
    },
    {
      phase: "Next",
      title: "Inter-corporate leagues",
      points: ["Company teams, league format", "The same match-day standard"],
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
    text: "Message us on Instagram to put your team in the next one.",
  },

  /** Past and present sponsors. SiXiT sponsored the first tournament only. */
  sponsors: [{ name: "SiXiT", note: "Sponsor, first tournament · 5 Dec 2026" }] as Sponsor[],
};

export type Site = typeof site;
