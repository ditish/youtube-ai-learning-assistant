export default function VideoLoader({ video, setVideo, onLoad, loading }) {
  return (
    <div style={{ display: "flex", gap: 8 }}>
      <input
        style={{ flex: 1, padding: 10 }}
        placeholder="Paste YouTube video ID or URL"
        value={video}
        onChange={(e) => setVideo(e.target.value)}
      />
      <button onClick={onLoad} disabled={loading || !video.trim()}>
        {loading ? "Processing..." : "Load video"}
      </button>
    </div>
  );
}
