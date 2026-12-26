/** Qlutch's look, from ../DESIGN.md ("The Pit Wall"). The web tokens live in assets/css/source.css. */
export const color = {
  carbon: "#060606", // page
  panel: "#0f1011", // raised panels
  panel2: "#17181a", // keys, rows
  panel3: "#222427", // pressed, selected
  steel: "#ecedef", // text
  steel70: "rgba(236,237,239,0.7)",
  steel55: "rgba(236,237,239,0.55)",
  line: "rgba(236,237,239,0.1)",
  papaya: "#ff6a13", // live, the leader, the primary action
  papayaInk: "#160700", // text on papaya
  leather: "#ef3e36", // wickets and errors only
} as const;

export const font = {
  display: "SairaCondensed_800ExtraBold",
  body: "Saira_400Regular",
  strong: "Saira_600SemiBold",
} as const;

export const radius = { machined: 3, key: 6 } as const;
