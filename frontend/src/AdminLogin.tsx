import { useState } from "react";
import type { CSSProperties, FormEvent } from "react";

interface AdminLoginProps {
  onAuthenticated: () => void;
}

export default function AdminLogin({
  onAuthenticated,
}: AdminLoginProps) {
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (loading || !password) {
      return;
    }

    setLoading(true);
    setError("");

    try {
      const response = await fetch("/api/admin/session/login", {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ password }),
      });

      if (!response.ok) {
        if (response.status === 401) {
          throw new Error("비밀번호가 올바르지 않습니다.");
        }

        if (response.status === 429) {
          throw new Error(
            "로그인 시도가 너무 많습니다. 잠시 후 다시 시도하세요."
          );
        }

        if (response.status === 503) {
          throw new Error("관리자 로그인이 아직 설정되지 않았습니다.");
        }

        throw new Error(
          "로그인할 수 없습니다. 관리자 서버 연결을 확인하세요."
        );
      }

      const result: { authenticated?: boolean } =
        await response.json();

      if (result.authenticated !== true) {
        throw new Error("관리자 인증을 확인할 수 없습니다.");
      }

      setPassword("");
      onAuthenticated();
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : "로그인 중 오류가 발생했습니다."
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={styles.page}>
      <main style={styles.card}>
        <div style={styles.brand}>Virtual AI</div>

        <h1 style={styles.title}>관리자 로그인</h1>

        <p style={styles.description}>
          관리자 계정 인증 후 관리 기능을 사용할 수 있습니다.
        </p>

        <form onSubmit={handleSubmit} style={styles.form}>
          <label htmlFor="admin-password" style={styles.label}>
            관리자 비밀번호
          </label>

          <input
            id="admin-password"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            disabled={loading}
            maxLength={1024}
            required
            style={styles.input}
          />

          {error && (
            <p role="alert" style={styles.error}>
              {error}
            </p>
          )}

          <button
            type="submit"
            disabled={loading || !password}
            style={{
              ...styles.button,
              opacity: loading || !password ? 0.6 : 1,
            }}
          >
            {loading ? "인증 확인 중..." : "로그인"}
          </button>
        </form>

        <p style={styles.notice}>
          관리자 비밀번호는 브라우저에 저장되지 않습니다.
        </p>
      </main>
    </div>
  );
}

const styles: Record<string, CSSProperties> = {
  page: {
    minHeight: "100vh",
    background: "#0b1020",
    color: "#f1f5f9",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    padding: "24px",
    boxSizing: "border-box",
    fontFamily: "Arial, sans-serif",
  },
  card: {
    width: "100%",
    maxWidth: "420px",
    padding: "36px",
    background: "#111827",
    border: "1px solid #29344d",
    borderRadius: "18px",
    boxSizing: "border-box",
  },
  brand: {
    color: "#60a5fa",
    fontSize: "14px",
    fontWeight: 700,
    marginBottom: "18px",
  },
  title: {
    fontSize: "26px",
    margin: "0 0 12px",
  },
  description: {
    color: "#94a3b8",
    fontSize: "14px",
    lineHeight: 1.7,
    marginBottom: "28px",
  },
  form: {
    display: "flex",
    flexDirection: "column",
    gap: "12px",
  },
  label: {
    fontSize: "14px",
  },
  input: {
    background: "#1e293b",
    color: "#ffffff",
    border: "1px solid #475569",
    borderRadius: "9px",
    padding: "13px",
    fontSize: "15px",
  },
  button: {
    background: "#2563eb",
    color: "#ffffff",
    border: "none",
    borderRadius: "9px",
    padding: "14px",
    fontSize: "15px",
    fontWeight: 700,
    cursor: "pointer",
    marginTop: "8px",
  },
  error: {
    color: "#fca5a5",
    fontSize: "13px",
    lineHeight: 1.6,
  },
  notice: {
    color: "#64748b",
    fontSize: "12px",
    marginTop: "24px",
    textAlign: "center",
  },
};