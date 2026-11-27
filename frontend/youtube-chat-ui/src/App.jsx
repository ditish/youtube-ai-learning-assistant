import { useState } from "react";

const API = "http://localhost:8000";

export default function App() {
  const [video, setVideo] = useState("");
  const [videoId, setVideoId] = useState(null);
  const [loading, setLoading] = useState(false);
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState("");
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);

  const loadVideo = async () => {
    if (!video.trim()) return;
    setLoading(true);
    setError("");
    setMessages([]);
    try {
      const res = await fetch(`${API}/load`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ video }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Failed to load video");
      setVideoId(data.video_id);
    } catch (e) {
      setVideoId(null);
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const ask = async () => {
    const q = question.trim();
    if (!q || !videoId) return;
    setMessages((m) => [...m, { role: "user", text: q }]);
    setQuestion("");
    setAsking(true);
    try {
      const res = await fetch(`${API}/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ video_id: videoId, question: q }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Request failed");
      setMessages((m) => [...m, { role: "bot", text: data.answer }]);
    } catch (e) {
      setMessages((m) => [...m, { role: "bot", text: `Error: ${e.message}` }]);
    } finally {
      setAsking(false);
    }
  };

  return (
    <div style={{ maxWidth: 700, margin: "40px auto", fontFamily: "sans-serif", padding: 16 }}>
      <h2>YouTube Chatbot</h2>

      <div style={{ display: "flex", gap: 8 }}>
        <input
          style={{ flex: 1, padding: 8 }}
          placeholder="Paste YouTube video ID or URL"
          value={video}
          onChange={(e) => setVideo(e.target.value)}
        />
        <button onClick={loadVideo} disabled={loading}>
          {loading ? "Processing..." : "Load video"}
        </button>
      </div>
      {error && <p style={{ color: "crimson" }}>{error}</p>}
      {videoId && <p style={{ color: "green" }}>Ready: {videoId}</p>}

      <div style={{ margin: "20px 0", minHeight: 200 }}>
        {messages.map((m, i) => (
          <div key={i} style={{ textAlign: m.role === "user" ? "right" : "left", margin: "8px 0" }}>
            <span
              style={{
                display: "inline-block",
                padding: "8px 12px",
                borderRadius: 8,
                background: m.role === "user" ? "#dbeafe" : "#f3f4f6",
                color: "#111",
                whiteSpace: "pre-wrap",
              }}
            >
              {m.text}
            </span>
          </div>
        ))}
        {asking && <p>Thinking...</p>}
      </div>

      <div style={{ display: "flex", gap: 8 }}>
        <input
          style={{ flex: 1, padding: 8 }}
          placeholder={videoId ? "Ask a question about the video" : "Load a video first"}
          value={question}
          disabled={!videoId}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && ask()}
        />
        <button onClick={ask} disabled={!videoId || asking}>Ask</button>
      </div>
    </div>
  );
}