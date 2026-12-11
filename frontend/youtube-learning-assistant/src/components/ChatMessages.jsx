
import { timestampUrl } from "../utils/youtube";
import ReactMarkdown from "react-markdown";

// Convert a timestamp such as "35:21" into seconds.
// Supports videos longer than 99 minutes.
function parseTimestamp(timestamp) {
  if (typeof timestamp !== "string") return null;

  const match = timestamp.match(/^(\d+):([0-5]\d)$/);

  if (!match) return null;

  return Number(match[1]) * 60 + Number(match[2]);
}

// Format seconds as MM:SS.
function formatTimestamp(seconds) {
  const total = Math.max(0, Math.floor(seconds));
  const minutes = Math.floor(total / 60);
  const remainingSeconds = total % 60;

  return `${String(minutes).padStart(2, "0")}:${String(
    remainingSeconds
  ).padStart(2, "0")}`;
}

// Get only valid, unique moments supplied by the answer generator.
function getRelevantMoments(moments = []) {
  const seen = new Set();

  return moments
    .map((moment) => {
      const seconds =
        Number.isFinite(moment.seconds) && moment.seconds >= 0
          ? Math.floor(moment.seconds)
          : parseTimestamp(moment.timestamp);

      if (seconds === null || !moment.title?.trim()) {
        return null;
      }

      return {
        title: moment.title.trim(),
        description: moment.description || "",
        seconds,
        timestamp: formatTimestamp(seconds),
      };
    })
    .filter((moment) => {
      if (!moment || seen.has(moment.seconds)) return false;

      seen.add(moment.seconds);
      return true;
    });
}

// Remove inline timestamps from the main answer.
// Relevant moments are displayed separately.
function cleanAnswer(text) {
  return text
    .replace(
      /\s*\[(\d+):([0-5]\d)(?:\s*[–—-]\s*(\d+):([0-5]\d))?\]/g,
      ""
    )
    .replace(/[ \t]+([.,!?;:])/g, "$1")
    .replace(/[ \t]{2,}/g, " ")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

export default function ChatMessages({
  messages,
  videoId,
  asking,
  onFollowUp,
}) {
  return (
    <div style={{ margin: "20px 0", minHeight: 200 }}>
      {messages.map((message, index) => {
        const isBot = message.role === "bot";

        const answer = isBot
          ? cleanAnswer(message.text || "")
          : message.text;

        const relevantMoments = isBot
          ? getRelevantMoments(message.relevantMoments)
          : [];

        return (
          <div
            key={index}
            style={{
              textAlign: message.role === "user" ? "right" : "left",
              margin: "12px 0",
            }}
          >
            {/* Main chat answer */}
            <div
              style={{
                display: "inline-block",
                maxWidth: "90%",
                padding: "10px 14px",
                borderRadius: 10,
                background:
                  message.role === "user" ? "#dbeafe" : "#f3f4f6",
                color: "#111",
                whiteSpace: "pre-wrap",
                textAlign: "left",
                lineHeight: 1.6,
              }}
            >
              <ReactMarkdown>{answer}</ReactMarkdown>
            </div>

            {/* Question-specific relevant moments */}
            {isBot && relevantMoments.length > 0 && (
              <div
                style={{
                  marginTop: 12,
                  textAlign: "left",
                  fontSize: 14,
                }}
              >
                <strong>Relevant moments in this video</strong>

                <div
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    gap: 10,
                    marginTop: 10,
                  }}
                >
                  {relevantMoments.map((moment, i) => (
                    <div
                      key={`${moment.seconds}-${i}`}
                      style={{
                        padding: "10px 12px",
                        background: "#f8fafc",
                        border: "1px solid #e2e8f0",
                        borderRadius: 8,
                      }}
                    >
                      <div style={{ fontWeight: 600, color: "#1e293b" }}>
                        {moment.title}
                      </div>

                      {moment.description && (
                        <div
                          style={{
                            marginTop: 4,
                            color: "#64748b",
                            lineHeight: 1.5,
                          }}
                        >
                          {moment.description}
                        </div>
                      )}

                      <div style={{ marginTop: 7 }}>
                        <a
                          href={timestampUrl(videoId, moment.seconds)}
                          target="_blank"
                          rel="noreferrer"
                          className="timestamp-link"
                          style={{
                            color: "#2563eb",
                            fontWeight: 600,
                            textDecoration: "none",
                          }}
                          title={`Watch from ${moment.timestamp}`}
                        >
                          {moment.timestamp} ↗
                        </a>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Follow-up questions */}
            {isBot && message.followUpQuestions?.length > 0 && (
              <div
                style={{
                  marginTop: 14,
                  textAlign: "left",
                  fontSize: 14,
                }}
              >
                <strong>Suggested follow-up questions</strong>

                <div
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    gap: 8,
                    marginTop: 8,
                  }}
                >
                  {message.followUpQuestions.map((suggestion, i) => (
                    <button
                      key={i}
                      onClick={() => onFollowUp(suggestion)}
                      disabled={asking}
                      style={{
                        padding: "10px 12px",
                        textAlign: "left",
                        background: "#fff",
                        border: "1px solid #d1d5db",
                        borderRadius: 8,
                        cursor: asking ? "not-allowed" : "pointer",
                        color: "#2563eb",
                        fontSize: 14,
                      }}
                    >
                      {suggestion} →
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        );
      })}

      {asking && <p>Thinking...</p>}
    </div>
  );
}
