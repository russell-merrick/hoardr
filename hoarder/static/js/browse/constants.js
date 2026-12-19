/* Browse workspace constants, role/genre groups, and hoard tier metadata. */

export const PAGE = 1000;
export const LEN_MAX = 1000;
export const SEC_HI = 120;
export const BPM_MIN = 40;
export const BPM_MAX = 250;

export const ROLE_GROUPS = [
  [
    ["kick", "Kick"],
    ["hat", "Hat"],
    ["snare", "Snare"],
    ["clap", "Clap"],
    ["shaker", "Shaker"],
    ["tom", "Tom"],
    ["cymbal", "Cymbal"],
    ["perc", "Perc"],
  ],
  [
    ["bass", "Bass"],
    ["808", "808"],
    ["lead", "Lead"],
    ["pluck", "Pluck"],
    ["pad", "Pad"],
    ["stab", "Stab"],
    ["arp", "Arp"],
    ["synth", "Synth"],
    ["keys", "Keys"],
    ["guitar", "Guitar"],
  ],
  [
    ["vocals", "Vocals"],
    ["chops", "Chops"],
  ],
  [
    ["fx", "FX"],
    ["riser", "Riser"],
    ["build", "Build"],
    ["noise", "White noise"],
  ],
  [["loop", "Loop"]],
];

export const ROLE_LABEL = Object.fromEntries(ROLE_GROUPS.flat());

export const GENRE_GROUPS = [
  [
    ["techno", "Techno"],
    ["trance", "Trance"],
    ["house", "House"],
    ["dnb", "Drum & Bass"],
    ["dubstep", "Dubstep"],
    ["phonk", "Phonk"],
    ["eurodance", "Eurodance"],
    ["hardstyle", "Hardstyle"],
    ["garage", "Garage"],
  ],
  [
    ["trap", "Trap"],
    ["pop", "Pop"],
    ["hiphop", "Hip hop"],
    ["ambient", "Ambient"],
    ["disco", "Disco"],
  ],
];

export const GENRE_LABEL = Object.fromEntries(GENRE_GROUPS.flat());

export function hoardTierForCount(totalSamples) {
  const n = Number(totalSamples) || 0;
  if (n >= 50000) return { label: "Full Hoard House", src: "/static/pixel/tier-house.jpg" };
  if (n >= 10000) return { label: "Messy Studio", src: "/static/pixel/tier-studio.jpg" };
  if (n >= 1000) return { label: "Overflowing Crate", src: "/static/pixel/tier-crate.jpg" };
  return { label: "Starter Box", src: "/static/pixel/tier-box.jpg" };
}
