export function summarizeMessage(msg: string) {
  if (!msg) return "";

  const firstSentence = msg.split(". ")[0];

  return firstSentence.length > 120
    ? firstSentence.slice(0, 120) + "..."
    : firstSentence;
}
