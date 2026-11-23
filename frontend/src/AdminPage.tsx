import { useEffect, useState } from "react";
import AdminMemory from "./AdminMemory";
import AdminMemoryRequests from "./AdminMemoryRequests";
import AdminMemoryHistory from "./AdminMemoryHistory";
import type { CSSProperties } from "react";
import AdminChat from "./AdminChat";

type AdminSection = "overview" | "memory" | "chat" | "access";

interface Section {
  id: AdminSection;
  title: string;
  description: string;
}

const sections: Section[] = [
  {
    id: "overview",
    title: "시스템 상태",
    description: "Backend, TTS, Live2D 서비스 관리",
  },
  {
    id: "memory",
    title: "기억 관리",
    description: "기억 변경 요청 및 승인 관리",
  },
  {
    id: "chat",
    title: "채팅 관리",
    description: "대화 운영 및 관리 기능",
  },
  {
    id: "access",
    title: "외부 접속",
    description: "접근 권한 및 연결 상태 관리",
  },
];

interface AdminPageProps {
  onLoggedOut: () => void;
}

export default function AdminPage({ onLoggedOut }: AdminPageProps) {
  const [loggingOut, setLoggingOut] = useState(false);
  const [logoutError, setLogoutError] = useState("");
  const [systemStatus, setSystemStatus] = useState<{
    services: Record<string, string>;
    database: string;
  } | null>(null);
  const [statusLoading, setStatusLoading] = useState(true);
  const [statusError, setStatusError] = useState("");

  async function loadSystemStatus(signal?: AbortSignal) {
    setStatusLoading(true);
    setStatusError("");

    try {
      const response = await fetch("/api/admin/system/status", {
        method: "GET",
        credentials: "same-origin",
        cache: "no-store",
        signal,
      });

      if (!response.ok) {
        throw new Error(
          response.status === 401
            ? "관리자 로그인 세션이 만료되었습니다. 다시 로그인해주세요."
            : "시스템 상태를 조회하지 못했습니다."
        );
      }

      const data = await response.json();

      if (
        !data ||
        typeof data !== "object" ||
        !data.services ||
        typeof data.services !== "object" ||
        typeof data.database !== "string" ||
        !["backend", "tts", "live2d"].every(
          (name) => typeof data.services[name] === "string"
        )
      ) {
        throw new Error("시스템 상태 응답 형식이 올바르지 않습니다.");
      }

      if (!signal?.aborted) {
        setSystemStatus(data);
      }
    } catch (error) {
      if (signal?.aborted) return;

      setSystemStatus(null);
      setStatusError(
        error instanceof Error
          ? error.message
          : "시스템 상태 조회 중 오류가 발생했습니다."
      );
    } finally {
      if (!signal?.aborted) {
        setStatusLoading(false);
      }
    }
  }

  useEffect(() => {
    const controller = new AbortController();
    void loadSystemStatus(controller.signal);
    return () => controller.abort();
  }, []);

  async function handleLogout() {
    if (loggingOut) return;

    setLoggingOut(true);
    setLogoutError("");

    try {
      const response = await fetch("/api/admin/session/logout", {
        method: "POST",
        credentials: "same-origin",
        cache: "no-store",
      });

      if (!response.ok) {
        throw new Error("로그아웃 요청에 실패했습니다.");
      }

      onLoggedOut();
    } catch {
      setLogoutError("로그아웃에 실패했습니다. 다시 시도하세요.");
    } finally {
      setLoggingOut(false);
    }
  }
  const [activeSection, setActiveSection] =
    useState<AdminSection>("overview");

  const active = sections.find(
    (section) => section.id === activeSection
  )!;

  return (
    <div style={styles.page}>
      <header style={styles.header}>
        <div>
          <h1 style={styles.title}>Virtual AI 관리자</h1>
          <p style={styles.subtitle}>시스템 및 AI 운영 관리</p>
        </div>

        <div style={styles.headerActions}>
          <span style={styles.status}>관리자 UI 개발 중</span>
          <button
            type="button"
            onClick={() => void handleLogout()}
            disabled={loggingOut}
            style={styles.logoutButton}
          >
            {loggingOut ? "로그아웃 중..." : "로그아웃"}
          </button>
        </div>
      </header>

      {logoutError && (
        <p role="alert" style={styles.logoutError}>
          {logoutError}
        </p>
      )}

      <div style={styles.layout}>
        <nav style={styles.sidebar} aria-label="관리자 메뉴">
          {sections.map((section) => (
            <button
              key={section.id}
              type="button"
              onClick={() => setActiveSection(section.id)}
              aria-current={
                activeSection === section.id ? "page" : undefined
              }
              style={{
                ...styles.menuButton,
                ...(activeSection === section.id
                  ? styles.activeButton
                  : {}),
              }}
            >
              {section.title}
            </button>
          ))}
        </nav>

        <main style={styles.main}>
          <h2 style={styles.sectionTitle}>{active.title}</h2>
          <p style={styles.description}>{active.description}</p>

          {activeSection === "overview" && (
            <>
              <div style={{ marginBottom: 16 }}>
                <button
                  type="button"
                  onClick={() => void loadSystemStatus()}
                  disabled={statusLoading}
                >
                  {statusLoading ? "조회 중..." : "상태 새로고침"}
                </button>
              </div>

              {statusError && (
                <p role="alert" style={{ color: "#dc2626" }}>
                  {statusError}
                </p>
              )}

              <div style={styles.cards}>
                {["Backend", "TTS", "Live2D", "Database"].map(
                  (service) => {
                    const key = service.toLowerCase();
                    const value =
                      service === "Database"
                        ? systemStatus?.database
                        : systemStatus?.services[key];

                    const label = statusLoading
                      ? "조회 중"
                      : !value
                        ? "확인 불가"
                        : value === "online"
                          ? "정상"
                          : value === "offline"
                            ? "오프라인"
                            : value === "not_checked"
                              ? "미확인"
                              : "알 수 없음";

                    return (
                      <div key={service} style={styles.card}>
                        <strong>{service}</strong>
                        <span style={styles.pending}>{label}</span>
                      </div>
                    );
                  }
                )}
              </div>
            </>
          )}

          {activeSection === "memory" && (
            <AdminMemoryPanel />
          )}

          {activeSection === "chat" && (
            <AdminChat />
          )}

          {activeSection === "access" && (
            <div style={styles.card}>
              <strong>외부 접속 관리</strong>
              <p>외부 인증 및 접근 제한 기능을 연결할 예정입니다.</p>
              <p style={styles.pending}>
                이 화면에서는 외부 접속을 시작하지 않습니다.
              </p>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}

const styles: Record<string, CSSProperties> = {
  page: {
    minHeight: "100vh",
    background: "#0b1020",
    color: "#f1f5f9",
    fontFamily: "Arial, sans-serif",
    padding: "24px",
    boxSizing: "border-box",
  },
  header: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    gap: "16px",
    marginBottom: "24px",
    flexWrap: "wrap",
  },
  title: {
    fontSize: "26px",
    margin: 0,
  },
  subtitle: {
    color: "#94a3b8",
    marginTop: "8px",
  },
  status: {
    color: "#fbbf24",
    fontSize: "13px",
  },
  headerActions: {
    display: "flex",
    alignItems: "center",
    gap: "14px",
    flexWrap: "wrap",
  },
  logoutButton: {
    background: "#1e293b",
    color: "#f1f5f9",
    border: "1px solid #475569",
    borderRadius: "9px",
    padding: "10px 16px",
    cursor: "pointer",
    fontSize: "14px",
  },
  logoutError: {
    color: "#fca5a5",
    fontSize: "13px",
    marginBottom: "16px",
  },
  layout: {
    display: "flex",
    gap: "20px",
    flexWrap: "wrap",
  },
  sidebar: {
    display: "flex",
    flexDirection: "column",
    gap: "8px",
    width: "210px",
    maxWidth: "100%",
  },
  menuButton: {
    padding: "13px 16px",
    background: "#151d30",
    border: "1px solid #29344d",
    borderRadius: "10px",
    color: "#cbd5e1",
    cursor: "pointer",
    textAlign: "left",
    fontSize: "14px",
  },
  activeButton: {
    background: "#1e3a5f",
    borderColor: "#3b82f6",
    color: "#ffffff",
  },
  main: {
    flex: "1 1 400px",
    minWidth: 0,
    background: "#111827",
    border: "1px solid #29344d",
    borderRadius: "16px",
    padding: "24px",
  },
  sectionTitle: {
    fontSize: "22px",
    marginTop: 0,
  },
  description: {
    color: "#94a3b8",
    marginBottom: "24px",
  },
  cards: {
    display: "grid",
    gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))",
    gap: "12px",
  },
  card: {
    display: "flex",
    flexDirection: "column",
    gap: "12px",
    background: "#1e293b",
    border: "1px solid #334155",
    borderRadius: "12px",
    padding: "20px",
  },
  pending: {
    color: "#94a3b8",
    fontSize: "13px",
  },
};


function AdminMemoryPanel() {
  const [activeTab, setActiveTab] = useState<"list" | "requests" | "history">("list");

  const tabStyle = (selected: boolean): CSSProperties => ({
    padding: "10px 16px",
    borderRadius: 8,
    border: "1px solid #64748b",
    background: selected ? "#334155" : "transparent",
    color: selected ? "#ffffff" : "inherit",
    cursor: "pointer",
  });

  return (
    <section style={{ display: "grid", gap: 20 }}>
      <nav
        aria-label="기억 관리 탭"
        style={{ display: "flex", gap: 10, flexWrap: "wrap" }}
      >
        <button
          type="button"
          style={tabStyle(activeTab === "list")}
          aria-pressed={activeTab === "list"}
          onClick={() => setActiveTab("list")}
        >
          기억 목록
        </button>

        <button
          type="button"
          style={tabStyle(activeTab === "requests")}
          aria-pressed={activeTab === "requests"}
          onClick={() => setActiveTab("requests")}
        >
          변경 요청
        </button>

        <button
          type="button"
          style={tabStyle(activeTab === "history")}
          aria-pressed={activeTab === "history"}
          onClick={() => setActiveTab("history")}
        >
          변경 이력
        </button>
      </nav>

      {activeTab === "list" && <AdminMemory />}
      {activeTab === "requests" && <AdminMemoryRequests />}
      {activeTab === "history" && <AdminMemoryHistory />}
    </section>
  );
}


