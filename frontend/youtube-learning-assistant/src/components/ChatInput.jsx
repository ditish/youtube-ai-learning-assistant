export default function ChatInput({
  videoId, question, setQuestion, onAsk, asking,
}) {
  return (
    <div style={{ display: "flex", gap: 8 }}>
      <input
        style={{ flex: 1, padding: 10 }}
        placeholder={videoId ? "Ask a question about the video" : "Load a video first"}
        value={question}
        disabled={!videoId || asking}
        onChange={(e) => setQuestion(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter") onAsk();
        }}
      />
      <button
        onClick={onAsk}
        disabled={!videoId || asking || !question.trim()}
      >
        Ask
      </button>
    </div>
  );
}
