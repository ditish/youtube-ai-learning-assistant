export function timestampUrl(videoId, seconds) {
  return `https://www.youtube.com/watch?v=${videoId}&t=${seconds}s`;
}
