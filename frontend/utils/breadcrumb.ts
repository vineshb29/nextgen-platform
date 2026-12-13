export function getBreadcrumbTitle(message: string) {
  if (!message) return null;

  const line = message.split("\n")[0];

  return line.length < 80 ? line : null;
}
