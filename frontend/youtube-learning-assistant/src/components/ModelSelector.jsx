export default function ModelSelector({
  user, models, selectedModel, onModelChange, loading, error, asking,
}) {
  if (!user) return null;

  return (
    <div style={{ marginBottom: 20 }}>
      <label
        htmlFor="model-select"
        style={{ display: "block", marginBottom: 8, fontWeight: 600 }}
      >
        Choose AI Model
      </label>

      {loading ? (
        <p>Loading available AI models...</p>
      ) : error ? (
        <p style={{ color: "crimson" }}>{error}</p>
      ) : (
        <select
          id="model-select"
          value={selectedModel}
          onChange={(e) => onModelChange(e.target.value)}
          disabled={models.length === 0 || asking}
          style={{
            width: "100%", padding: 10, borderRadius: 8,
            border: "1px solid #d1d5db", fontSize: 14,
          }}
        >
          {models.map((model) => {
            const value = model.puterId || model.id;
            return (
              <option key={value} value={value}>
                {model.name || model.id} ({model.provider})
              </option>
            );
          })}
        </select>
      )}
    </div>
  );
}
