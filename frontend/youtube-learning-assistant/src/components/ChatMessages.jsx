
import { timestampUrl } from "../utils/youtube";
import ReactMarkdown from "react-markdown";

// Extract timestamps and their ranges from the answer.
function extractTimestamps(text) {
  const regex =
    /\[(\d{1,2}):(\d{2})(?:\s*[–—-]\s*(\d{1,2}):(\d{2}))?\]/g;

  const timestamps = [];
  let match;

  while ((match = regex.exec(text)) !== null) {
    const startSeconds =
      Number(match[1]) * 60 + Number(match[2]);

    const endSeconds = match[3]
      ? Number(match[3]) * 60 + Number(match[4])
      : null;

    const label = match[3]
      ? `${match[1]}:${match[2]}–${match[3]}:${match[4]}`
      : `${match[1]}:${match[2]}`;

    timestamps.push({
      label,
      seconds: startSeconds,
      endSeconds,
    });
  }

  // Remove duplicate timestamps.
  return timestamps.filter(
    (item, index, array) =>
      array.findIndex(
        (other) => other.seconds === item.seconds
      ) === index
  );
}

// Remove timestamps from the main answer.
function cleanAnswer(text) {
  return text
    .replace(
      /\s*\[(\d{1,2}):(\d{2})(?:\s*[–—-]\s*(\d{1,2}):(\d{2}))?\]/g,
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

        const timestamps = isBot
          ? extractTimestamps(message.text || "")
          : [];

        const answer = isBot
          ? cleanAnswer(message.text || "")
          : message.text;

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

            {/* Extracted timestamps */}
            {isBot && timestamps.length > 0 && (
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
                    flexWrap: "wrap",
                    gap: 8,
                    marginTop: 8,
                  }}
                >
                  {timestamps.map((timestamp, i) => (
                    <a
                      key={`${timestamp.seconds}-${i}`}
                      href={timestampUrl(videoId, timestamp.seconds)}
                      target="_blank"
                      rel="noreferrer"
                      className="timestamp-link"
                      style={{
                        display: "inline-block",
                        padding: "7px 12px",
                        background: "#eff6ff",
                        border: "1px solid #bfdbfe",
                        borderRadius: 8,
                        textDecoration: "none",
                        color: "#2563eb",
                        fontWeight: 600,
                      }}
                      title={`Watch from ${timestamp.label}`}
                    >
                      {timestamp.label} ↗
                    </a>
                  ))}
                </div>
              </div>
            )}

            {/* Existing source information */}
            {isBot && message.citations?.length > 0 && (
              <div
                style={{
                  marginTop: 12,
                  textAlign: "left",
                  fontSize: 14,
                }}
              >
                <strong>Sources supporting this answer</strong>

                {message.citations.map((citation, i) => (
                  <div
                    key={`${citation.seconds}-${i}`}
                    style={{
                      marginTop: 8,
                      padding: "10px 12px",
                      background: "#f8fafc",
                      border: "1px solid #e2e8f0",
                      borderRadius: 8,
                    }}
                  >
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
