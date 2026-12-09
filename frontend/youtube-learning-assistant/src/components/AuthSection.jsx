export default function AuthSection({ user, loading, onLogin, onLogout }) {
  return (
    <div style={{ marginBottom: 20 }}>
      {loading ? (
        <p>Checking Puter login...</p>
      ) : user ? (
        <div>
          <span>Signed in as: {user.username || "Puter user"}</span>
          <button onClick={onLogout} style={{ marginLeft: 12 }}>
            Sign out
          </button>
        </div>
      ) : (
        <button onClick={onLogin}>Sign in with Puter</button>
      )}
    </div>
  );
}
