export default function PdfGenerator({
  videoId, generating, progress, stage, provider, onGenerate,
}) {
  if (!videoId) return null;

  return (
    <div>
      <p style={{ color: "green" }}>Video ready: {videoId}</p>

      <button
        onClick={onGenerate}
        disabled={generating}
        style={{
          padding: "10px 16px", marginTop: 12,
          background: generating ? "#9ca3af" : "#2563eb",
          color: "white", border: "none", borderRadius: 8,
          cursor: generating ? "not-allowed" : "pointer",
          fontSize: 14, fontWeight: 600,
        }}
      >
        {generating ? "Generating Study Notes PDF..." : "Generate Study Notes PDF"}
      </button>

      {generating && (
        <div style={{ marginTop: 15, width: "100%" }}>
          <div style={{
            display: "flex", justifyContent: "space-between",
            marginBottom: 6, fontSize: 13,
          }}>
            <span>{stage}</span>
            <strong>{progress}%</strong>
          </div>

          <div style={{
            width: "100%", height: 10, background: "#e5e7eb",
            borderRadius: 10, overflow: "hidden",
          }}>
            <div style={{
              width: `${progress}%`, height: "100%",
              background: "#2563eb", transition: "width 0.5s ease",
            }} />
          </div>

          <p style={{ fontSize: 12, color: "#6b7280" }}>
            AI Provider: {provider}
          </p>
        </div>
      )}
    </div>
  );
}
