import { timestampUrl } from "../utils/youtube";

function AnswerText({ text, videoId }) {
  const parts = text.split(/(\[\d{2}:\d{2}\])/g);

  return (
    <>
      {parts.map((part, index) => {
        const match = part.match(/^\[(\d{2}):(\d{2})\]$/);
        if (!match) return <span key={index}>{part}</span>;

        const seconds = Number(match[1]) * 60 + Number(match[2]);
        return (
          <a
            key={index}
            href={timestampUrl(videoId, seconds)}
            target="_blank"
            rel="noreferrer"
            className="timestamp-link"
            title={`Open video at ${part.slice(1, -1)}`}
          >
            {part}
          </a>
        );
      })}
    </>
  );
}

export default function ChatMessages({
  messages, videoId, asking, onFollowUp,
}) {
  return (
    <div style={{ margin: "20px 0", minHeight: 200 }}>
      {messages.map((message, index) => (
        <div
          key={index}
          style={{
            textAlign: message.role === "user" ? "right" : "left",
            margin: "12px 0",
          }}
        >
          <div style={{
            display: "inline-block", maxWidth: "90%",
            padding: "10px 14px", borderRadius: 10,
            background: message.role === "user" ? "#dbeafe" : "#f3f4f6",
            color: "#111", whiteSpace: "pre-wrap",
            textAlign: "left", lineHeight: 1.6,
          }}>
            {message.role === "bot"
              ? <AnswerText text={message.text} videoId={videoId} />
              : message.text}
          </div>

          {message.role === "bot" &&
            message.timestampMode &&
            message.sources?.length > 0 && (
              <div style={{ marginTop: 8, textAlign: "left", fontSize: 14 }}>
                <strong>Relevant moments in this video</strong>
                {message.sources.map((source, i) => (
                  <div key={`${source.seconds}-${i}`} style={{ marginTop: 6 }}>
                    <a
                      href={timestampUrl(videoId, source.seconds)}
                      target="_blank"
                      rel="noreferrer"
                      className="timestamp-link"
                    >
                      {source.timestamp} ↗
                    </a>
                  </div>
                ))}
              </div>
            )}

          {message.role === "bot" && message.citations?.length > 0 && (
            <div style={{ marginTop: 12, textAlign: "left", fontSize: 14 }}>
              <strong>Sources supporting this answer</strong>
              {message.citations.map((citation, i) => (
                <div key={`${citation.seconds}-${i}`} style={{
                  marginTop: 8, padding: "10px 12px",
                  background: "#f8fafc", border: "1px solid #e2e8f0",
                  borderRadius: 8,
                }}>
                  <div style={{ fontWeight: 600, marginBottom: 5 }}>
                    Source {i + 1}
                  </div>
                  <div style={{ color: "#475569", lineHeight: 1.5 }}>
                    {citation.text}
                  </div>
                  <div style={{ marginTop: 8 }}>
                    <a
                      href={timestampUrl(videoId, citation.seconds)}
                      target="_blank"
                      rel="noreferrer"
                      className="timestamp-link"
                    >
                      {citation.timestamp} ↗
                    </a>
                  </div>
                </div>
              ))}
            </div>
          )}

          {message.role === "bot" &&
            message.followUpQuestions?.length > 0 && (
              <div style={{ marginTop: 14, textAlign: "left", fontSize: 14 }}>
                <strong>Suggested follow-up questions</strong>
                <div style={{
                  display: "flex", flexDirection: "column",
                  gap: 8, marginTop: 8,
                }}>
                  {message.followUpQuestions.map((suggestion, i) => (
                    <button
                      key={i}
                      onClick={() => onFollowUp(suggestion)}
                      disabled={asking}
                      style={{
                        padding: "10px 12px", textAlign: "left",
                        background: "#fff", border: "1px solid #d1d5db",
                        borderRadius: 8, cursor: asking ? "not-allowed" : "pointer",
                        color: "#2563eb", fontSize: 14,
                      }}
                    >
                      {suggestion} →
                    </button>
                  ))}
                </div>
              </div>
            )}
        </div>
      ))}

      {asking && <p>Thinking...</p>}
    </div>
  );
}
