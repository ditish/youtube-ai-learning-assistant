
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

  const parts = text.split(/(\[\d{2}:\d{2}\])/g);

  return (

    <>
      {parts.map((part, index) => {

        const match = part.match(/^\[(\d{2}):(\d{2})\]$/);

        if (!match) {

          return <span key={index}>{part}</span>;

        }

        const seconds =
          Number(match[1]) * 60 +
          Number(match[2]);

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

  const [generatingPdf, setGeneratingPdf] = useState(false);
 const [pdfProgress, setPdfProgress] = useState(0);
const [pdfStage, setPdfStage] = useState("");
const [pdfProvider, setPdfProvider] = useState("");
const [pdfEta, setPdfEta] = useState(0);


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



const generatePDF = async () => {
  if (!videoId || generatingPdf) return;

  setGeneratingPdf(true);
  setPdfProgress(0);
  setPdfStage("Starting PDF generation");
  setPdfProvider("Gemini");
  setPdfEta(0);

  let progressInterval;

  try {
    // Poll backend progress every second
    progressInterval = setInterval(async () => {
      try {
        const progressRes = await fetch(
          `${API}/pdf-progress/${videoId}`
        );

        if (progressRes.ok) {
          const progressData = await progressRes.json();

          setPdfProgress(progressData.progress || 0);
          setPdfStage(progressData.stage || "");
          setPdfProvider(progressData.provider || "");
          setPdfEta(
            progressData.estimated_seconds_remaining || 0
          );
        }
      } catch (error) {
        console.error("Progress polling error:", error);
      }
    }, 1000);

    // Request PDF generation
    const res = await fetch(`${API}/generate-pdf`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        video_id: videoId,
      }),
    });

    if (!res.ok) {
      let errorMessage = "PDF generation failed";

      try {
        const data = await res.json();
        errorMessage = data.detail || errorMessage;
      } catch (error) {
        console.error("Could not parse error response:", error);
      }

      throw new Error(errorMessage);
    }

    const provider = res.headers.get("X-PDF-Provider");
    const fallback = res.headers.get("X-Gemini-Fallback");

    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);

    const link = document.createElement("a");
    link.href = url;
    link.download = `youtube_study_notes_${videoId}.pdf`;

    document.body.appendChild(link);
    link.click();
    link.remove();

    window.URL.revokeObjectURL(url);

    setPdfProgress(100);
    setPdfStage("PDF generation completed");

    if (fallback === "quota_exceeded") {
      alert(
        "Gemini free-tier limit exceeded. " +
        "Your PDF was generated using Ollama instead."
      );
    } else {
      alert(
        `Your study notes PDF was generated using ${provider || "AI"}.`
      );
    }

  } catch (error) {
    setPdfStage("PDF generation failed");
    alert(error.message);

  } finally {
    clearInterval(progressInterval);
    setGeneratingPdf(false);
  }
};




  // ------------------------------------------------
  // 5. ASK QUESTION
  // ------------------------------------------------


const ask = async (suggestedQuestion) => {

    // Use the suggested question only if it is a string.
    // Otherwise, use the input field.
    const q = (
      typeof suggestedQuestion === "string"
        ? suggestedQuestion
        : question
    ).trim();

    if (!q || !videoId || asking) return;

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

      setMessages((current) => [
        ...current,
        {
          role: "bot",
          text: data.answer,
          sources: data.sources || [],
          citations: data.citations || [],
          timestampMode: data.timestamp_mode || false,
          followUpQuestions: data.follow_up_questions || []
        }
      ]);

    } catch (e) {

      setMessages((current) => [
        ...current,
        {
          role: "bot",
          text: `Error: ${e.message}`,
          sources: [],
          citations: [],
          timestampMode: false,
          followUpQuestions: []
        }
      ]);

    } finally {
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
  <div>
    <p style={{ color: "green" }}>
      Video ready: {videoId}
    </p>

    <button
      onClick={generatePDF}
      disabled={!videoId || generatingPdf}
      style={{
        padding: "10px 16px",
        marginTop: "12px",
        background: generatingPdf ? "#9ca3af" : "#2563eb",
        color: "white",
        border: "none",
        borderRadius: "8px",
        cursor: generatingPdf ? "not-allowed" : "pointer",
        fontSize: "14px",
        fontWeight: "600",
      }}
    >
      {generatingPdf
        ? "Generating Study Notes PDF..."
              : "Generate Study Notes PDF"}
            {generatingPdf && (
  <div style={{ marginTop: "15px", width: "100%" }}>

    <div
      style={{
        display: "flex",
        justifyContent: "space-between",
        marginBottom: "6px",
        fontSize: "13px",
      }}
    >
      <span>{pdfStage}</span>
      <strong>{pdfProgress}%</strong>
    </div>

    <div
      style={{
        width: "100%",
        height: "10px",
        background: "#e5e7eb",
        borderRadius: "10px",
        overflow: "hidden",
      }}
    >
      <div
        style={{
          width: `${pdfProgress}%`,
          height: "100%",
          background: "#2563eb",
          borderRadius: "10px",
          transition: "width 0.5s ease",
        }}
      />
    </div>

    <div
      style={{
        display: "flex",
        justifyContent: "space-between",
        marginTop: "7px",
        fontSize: "12px",
        color: "#6b7280",
      }}
    >
      <span>Provider: {pdfProvider}</span>
      <span>
        {pdfEta > 0
          ? `Approx. ${pdfEta}s remaining`
          : "Calculating time..."}
      </span>
    </div>

  </div>
)}
    </button>
  </div>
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


            {/* SHOW SOURCES ONLY FOR TIMESTAMP QUESTIONS */}

            {message.role === "bot" &&
              message.timestampMode &&
              message.sources?.length > 0 && (

                <div
                  style={{
                    marginTop: 8,
                    textAlign: "left",
                    fontSize: 14
                  }}
                >

                  <strong>
                    Relevant moments in this video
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

                    </div>

                  ))}

                </div>

              )}
            

{/* SHOW TRANSCRIPT CITATIONS SUPPORTING THE ANSWER */}

{message.role === "bot" &&
  message.citations?.length > 0 && (

    <div
      style={{
        marginTop: 12,
        textAlign: "left",
        fontSize: 14
      }}
    >

      <strong>
        Sources supporting this answer
      </strong>

      {message.citations.map((citation, citationIndex) => (

        <div
          key={`${citation.seconds}-${citationIndex}`}
          style={{
            marginTop: 8,
            padding: "10px 12px",
            background: "#f8fafc",
            border: "1px solid #e2e8f0",
            borderRadius: 8
          }}
        >

          <div
            style={{
              fontWeight: 600,
              marginBottom: 5
            }}
          >
            Source {citationIndex + 1}
          </div>

          <div
            style={{
              color: "#475569",
              lineHeight: 1.5
            }}
          >
            {citation.text}
          </div>

          <div style={{ marginTop: 8 }}>

            <a
              href={timestampUrl(
                videoId,
                citation.seconds
              )}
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
            
{/* SHOW FOLLOW-UP QUESTIONS */}

{message.role === "bot" &&
  message.followUpQuestions?.length > 0 && (

    <div
      style={{
        marginTop: 14,
        textAlign: "left",
        fontSize: 14
      }}
    >

      <strong>Suggested follow-up questions</strong>

      <div
        style={{
          display: "flex",
          flexDirection: "column",
          gap: 8,
          marginTop: 8
        }}
      >

        {message.followUpQuestions.map((suggestion, suggestionIndex) => (

          <button
            key={suggestionIndex}
            onClick={() => ask(suggestion)}
            style={{
              padding: "10px 12px",
              textAlign: "left",
              background: "#fff",
              border: "1px solid #d1d5db",
              borderRadius: 8,
              cursor: "pointer",
              color: "#2563eb",
              fontSize: 14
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
