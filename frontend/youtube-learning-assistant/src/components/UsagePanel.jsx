export default function UsagePanel({
  user, usage, loading, error, onRefresh,
}) {
  if (!user) return null;

  const allowance = Number(usage?.allowanceInfo?.monthUsageAllowance || 0);
  const remaining = Number(usage?.allowanceInfo?.remaining || 0);
  const used = Number(usage?.usage?.total || 0);
  const usedPercentage = allowance > 0
    ? Math.min(100, Math.max(0, (used / allowance) * 100))
    : 0;

  return (
    <div style={{
      marginTop: 16, marginBottom: 20, padding: 16,
      border: "1px solid #e5e7eb", borderRadius: 10,
      background: "#f9fafb",
    }}>
      <div style={{
        display: "flex", justifyContent: "space-between",
        alignItems: "center",
      }}>
        <strong>AI Account Usage</strong>
        <button onClick={onRefresh} disabled={loading}>
          {loading ? "Refreshing..." : "Refresh"}
        </button>
      </div>

      {error && <p style={{ color: "crimson" }}>{error}</p>}

      {usage && (
        <div style={{ marginTop: 16 }}>
          <div style={{
            display: "flex", justifyContent: "space-between",
            marginBottom: 8,
          }}>
            <span>Remaining credits</span>
            <strong>{remaining.toFixed(2)}</strong>
          </div>

          <div style={{
            width: "100%", height: 12, background: "#e5e7eb",
            borderRadius: 10, overflow: "hidden",
          }}>
            <div style={{
              width: `${100 - usedPercentage}%`, height: "100%",
              background: "#16a34a", transition: "width 0.3s",
            }} />
          </div>

          <div style={{
            display: "flex", justifyContent: "space-between",
            marginTop: 10, fontSize: 13, color: "#64748b",
          }}>
            <span>Used: {used.toFixed(2)} credits</span>
            <span>Allowance: {allowance.toFixed(2)} credits</span>
          </div>
        </div>
      )}

      {!usage && !loading && !error && (
        <p>Usage information is not available.</p>
      )}
    </div>
  );
}
