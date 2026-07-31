const MARKDOWN_LINK_RE = /\[([^\]]+)\]\(([^)]+)\)/g;
const BOLD_ITALIC_RE = /[*_]{1,3}/g;
const HEADING_RE = /^#{1,6}\s+/gm;

export function cleanDiscordText(value: string): string {
  return value
    .replace(MARKDOWN_LINK_RE, "$1 ($2)")
    .replace(HEADING_RE, "")
    .replace(BOLD_ITALIC_RE, "")
    .replace(/[ \t]+\n/g, "\n")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

export function compactScope(scope: {
  course?: string;
  category?: string;
  forum_channel_name?: string;
  class_name?: string;
}): string {
  const parts = [scope.course, scope.category, scope.forum_channel_name, scope.class_name]
    .map((item) => (item ?? "").trim())
    .filter((item) => item && item !== "-" && item.toLowerCase() !== "all");
  return parts.length ? parts.join(" / ") : "Discord source";
}
