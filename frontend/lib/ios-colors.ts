// iOS system colours. Each section of the app wears one (in the dock and the
// guided tour), so places are easy to tell apart. Same values as the
// --color-ios-* tokens in app/globals.css.
export const IOS = {
  blue: "#007AFF",
  green: "#34C759",
  indigo: "#5856D6",
  orange: "#FF9500",
  red: "#FF3B30",
  purple: "#AF52DE",
  teal: "#30B0C7",
  pink: "#FF2D55",
} as const;

export type IosColor = keyof typeof IOS;
