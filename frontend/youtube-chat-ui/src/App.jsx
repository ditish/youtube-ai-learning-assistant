
import { useState } from "react";
import "./App.css";

const API = "http://localhost:8000";


// --------------------------------------------------
// 1. GENERATE YOUTUBE TIMESTAMP URL
// --------------------------------------------------

function timestampUrl(videoId, seconds) {

  return `https://www.youtube.com/watch?v=${videoId}&t=${seconds}s`;

}


// --------------------------------------------------
// 2. CONVERT TIMESTAMPS INTO CLICKABLE LINKS
// --------------------------------------------------

function AnswerText({ text, videoId }) {

  // Find timestamps like [02:15]
  const parts = text.split(/(\[\d{2}:\d{2}\])/g);

  return (

    <>
      {parts.map((part, index) => {

        const match = part.match(/^\[(\d{2}):(\d{2})\]$/);

        // If this part is not a timestamp, display normal text
        if (!match) {

          return <span key={index}>{part}</span>;

        }

        // Convert MM:SS into seconds
        const seconds =
          Number(match[1]) * 60 +
          Number(match[2]);


        // Display timestamp as clickable link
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


// --------------------------------------------------
// 3. MAIN REACT COMPONENT
// --------------------------------------------------

export default function App() {

  const [video, setVideo] = useState("");

  const [videoId, setVideoId] = useState(null);

  const [loading, setLoading] = useState(false);

  const [asking, setAsking] = useState(false);

  const [error, setError] = useState("");

  const [question, setQuestion] = useState("");

  const [messages, setMessages] = useState([]);


  // ------------------------------------------------
  // 4. LOAD YOUTUBE VIDEO
  // ------------------------------------------------

  const loadVideo = async () => {

    if (!video.trim()) return;

    setLoading(true);

    setError("");

    setMessages([]);

    setVideoId(null);


    try {

      const res = await fetch(`${API}/load`, {

        method: "POST",

        headers: {
          "Content-Type": "application/json"
        },

        body: JSON.stringify({
          video
        }),

      });


      const data = await res.json();


      if (!res.ok) {

        throw new Error(
          data.detail || "Failed to load video"
        );

      }


      setVideoId(data.video_id);

    }

    catch (e) {

      setError(e.message);

    }

    finally {

      setLoading(false);

    }

  };


  // ------------------------------------------------
  // 5. ASK QUESTION
  // ------------------------------------------------

  const ask = async () => {

    const q = question.trim();

    if (!q || !videoId || asking) return;


    // Display user question
    setMessages((current) => [

      ...current,

      {
        role: "user",
        text: q
      }

    ]);


    setQuestion("");

    setAsking(true);


    try {

      const res = await fetch(`${API}/ask`, {

        method: "POST",

        headers: {
          "Content-Type": "application/json"
        },

        body: JSON.stringify({

          video_id: videoId,

          question: q

        }),

      });


      const data = await res.json();


      if (!res.ok) {

        throw new Error(
          data.detail || "Request failed"
        );

      }


      // Display answer and retrieved sources
      setMessages((current) => [

        ...current,

        {
          role: "bot",

          text: data.answer,

          sources: data.sources || []

        }

      ]);

    }


    catch (e) {

      setMessages((current) => [

        ...current,

        {
          role: "bot",

          text: `Error: ${e.message}`,

          sources: []

        }

      ]);

    }


    finally {

      setAsking(false);

    }

  };


  // ------------------------------------------------
  // 6. FRONTEND UI
  // ------------------------------------------------

  return (

    <div
      style={{
        maxWidth: 760,
        margin: "40px auto",
        fontFamily: "sans-serif",
        padding: 16
      }}
    >

      <h2>YouTube Learning Assistant</h2>


      {/* VIDEO INPUT */}

      <div
        style={{
          display: "flex",
          gap: 8
        }}
      >

        <input

          style={{
            flex: 1,
            padding: 10
          }}

          placeholder="Paste YouTube video ID or URL"

          value={video}

          onChange={(e) => setVideo(e.target.value)}

        />


        <button
          onClick={loadVideo}
          disabled={loading || !video.trim()}
        >

          {loading ? "Processing..." : "Load video"}

        </button>

      </div>


      {/* ERROR MESSAGE */}

      {error && (

        <p style={{ color: "crimson" }}>
          {error}
        </p>

      )}


      {/* VIDEO STATUS */}

      {videoId && (

        <p style={{ color: "green" }}>
          Video ready: {videoId}
        </p>

      )}


      {/* CHAT MESSAGES */}

      <div
        style={{
          margin: "20px 0",
          minHeight: 200
        }}
      >

        {messages.map((message, index) => (

          <div

            key={index}

            style={{

              textAlign:
                message.role === "user"
                  ? "right"
                  : "left",

              margin: "12px 0"

            }}

          >

            {/* MESSAGE TEXT */}

            <div

              style={{

                display: "inline-block",

                maxWidth: "90%",

                padding: "10px 14px",

                borderRadius: 10,

                background:
                  message.role === "user"
                    ? "#dbeafe"
                    : "#f3f4f6",

                color: "#111",

                whiteSpace: "pre-wrap",

                textAlign: "left",

                lineHeight: 1.6

              }}

            >

              {message.role === "bot" ? (

                <AnswerText
                  text={message.text}
                  videoId={videoId}
                />

              ) : (

                message.text

              )}

            </div>


            {/* RETRIEVED SOURCES */}

            {message.role === "bot" &&
              message.sources?.length > 0 && (

                <div
                  style={{
                    marginTop: 8,
                    textAlign: "left",
                    fontSize: 14
                  }}
                >

                  <strong>
                    Sources from this video
                  </strong>


                  {message.sources.map((source, sourceIndex) => (

                    <div

                      key={`${source.seconds}-${sourceIndex}`}

                      style={{

                        marginTop: 6,

                        padding: "8px 10px",

                        background: "#f8fafc",

                        border: "1px solid #e2e8f0",

                        borderRadius: 8

                      }}

                    >

                      {/* CLICKABLE SOURCE TIMESTAMP */}

                      <a

                        href={timestampUrl(
                          videoId,
                          source.seconds
                        )}

                        target="_blank"

                        rel="noreferrer"

                        className="timestamp-link"

                      >

                        {source.timestamp} ↗

                      </a>


                      {/* SOURCE TRANSCRIPT TEXT */}

                      <div
                        style={{
                          marginTop: 4,
                          color: "#475569"
                        }}
                      >

                        {source.text}

                      </div>

                    </div>

                  ))}

                </div>

              )}

          </div>

        ))}


        {/* LOADING INDICATOR */}

        {asking && <p>Thinking...</p>}

      </div>


      {/* QUESTION INPUT */}

      <div
        style={{
          display: "flex",
          gap: 8
        }}
      >

        <input

          style={{
            flex: 1,
            padding: 10
          }}

          placeholder={
            videoId
              ? "Ask a question about the video"
              : "Load a video first"
          }

          value={question}

          disabled={!videoId || asking}

          onChange={(e) => setQuestion(e.target.value)}

          onKeyDown={(e) =>
            e.key === "Enter" && ask()
          }

        />


        <button

          onClick={ask}

          disabled={
            !videoId ||
            asking ||
            !question.trim()
          }

        >

          Ask

        </button>

      </div>

    </div>

  );

}
