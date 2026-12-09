export function extractAnswer(response) {
  const content =
    typeof response === "string"
      ? response
      : Array.isArray(response)
        ? response[0]?.message?.content
        : response?.message?.content;

  if (typeof content !== "string" || !content.trim()) {
    throw new Error("The AI model returned an empty or unexpected response.");
  }

  return content.trim();
}
