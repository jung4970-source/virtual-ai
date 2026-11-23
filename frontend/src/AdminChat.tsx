import { useEffect, useState } from "react";

type ChatSession = {
  session_id: string;
  nickname?: string;
  message_count: number;
  last_message_at: string | null;
};

type ChatMessage = {
  id: number;
  session_id: string;
  role: string;
  content: string;
  created_at: string;
};

const PAGE_SIZE = 50;
const MESSAGE_PAGE_SIZE = 100;

function formatDate(value: string | null): string {
  if (!value) return "-";

  const date = new Date(value);

  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleString("ko-KR");
}

async function fetchJson<T>(url: string): Promise<T> {
  const response = await fetch(url, {
    credentials: "same-origin",
    headers: { Accept: "application/json" },
  });

  if (!response.ok) {
    throw new Error(
      response.status === 401
        ? "관리자 인증이 만료되었습니다. 다시 로그인하세요."
        : `조회 실패 (HTTP ${response.status})`
    );
  }

  return (await response.json()) as T;
}

export default function AdminChat() {
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [sessionOffset, setSessionOffset] = useState(0);
  const [messageOffset, setMessageOffset] = useState(0);
  const [hasMoreSessions, setHasMoreSessions] = useState(false);
  const [hasMoreMessages, setHasMoreMessages] = useState(false);
  const [loadingSessions, setLoadingSessions] = useState(false);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [error, setError] = useState("");

  async function loadSessions(offset = 0) {
    setLoadingSessions(true);
    setError("");

    try {
      const data = await fetchJson<{ sessions: ChatSession[] }>(
        `/api/admin/chats/sessions?limit=${PAGE_SIZE}&offset=${offset}`
      );

      setSessions((previous) =>
        offset === 0 ? data.sessions : [...previous, ...data.sessions]
      );
      setSessionOffset(offset + data.sessions.length);
      setHasMoreSessions(data.sessions.length === PAGE_SIZE);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "세션 조회 실패");
    } finally {
      setLoadingSessions(false);
    }
  }

  async function loadMessages(sessionId: string, offset = 0) {
    setLoadingMessages(true);
    setError("");

    try {
      const data = await fetchJson<{ messages: ChatMessage[] }>(
        `/api/admin/chats/sessions/${encodeURIComponent(sessionId)}/messages` +
          `?limit=${MESSAGE_PAGE_SIZE}&offset=${offset}`
      );

      setMessages((previous) =>
        offset === 0 ? data.messages : [...data.messages, ...previous]
      );
      setMessageOffset(offset + data.messages.length);
      setHasMoreMessages(data.messages.length === MESSAGE_PAGE_SIZE);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "대화 조회 실패");
    } finally {
      setLoadingMessages(false);
    }
  }

  useEffect(() => {
    void loadSessions();
  }, []);

  function selectSession(sessionId: string) {
    setSelected(sessionId);
    setMessages([]);
    setMessageOffset(0);
    setHasMoreMessages(false);
    void loadMessages(sessionId);
  }

  const filteredSessions = sessions.filter((item) =>
    (item.session_id.toLowerCase().includes(search.trim().toLowerCase()) || (item.nickname ?? "").toLowerCase().includes(search.trim().toLowerCase()))
  );

  const panelStyle = {
    border: "1px solid #475569",
    borderRadius: 12,
    padding: 16,
    minWidth: 0,
  };

  return (
    <section>
      <h2>채팅 관리</h2>
      <p>사용자 세션별 대화 기록을 조회합니다. 읽기 전용 화면입니다.</p>

      {error && (
        <p role="alert" style={{ color: "#ef4444" }}>
          {error}
        </p>
      )}

      <div
        style={{
          display: "grid",
          gridTemplateColumns: "minmax(220px, 1fr) minmax(0, 2fr)",
          gap: 16,
          alignItems: "start",
        }}
      >
        <div style={panelStyle}>
          <h3>사용자 세션</h3>

          <input
            aria-label="닉네임 또는 세션 ID 검색"
            placeholder="닉네임 또는 세션 ID 검색"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            style={{ width: "100%", boxSizing: "border-box", padding: 10 }}
          />

          <button
            type="button"
            onClick={() => void loadSessions(0)}
            disabled={loadingSessions}
            style={{ marginTop: 12 }}
          >
            새로고침
          </button>

          {filteredSessions.length === 0 && (
            <p>표시할 세션이 없습니다.</p>
          )}

          {filteredSessions.map((item) => (
            <button
              type="button"
              key={item.session_id}
              onClick={() => selectSession(item.session_id)}
              style={{
                display: "block",
                width: "100%",
                textAlign: "left",
                marginTop: 10,
                padding: 12,
                borderRadius: 8,
                border: "1px solid #64748b",
                background:
                  selected === item.session_id ? "#334155" : "transparent",
                color: "inherit",
                overflowWrap: "anywhere",
                cursor: "pointer",
              }}
            >
              <strong>{item.nickname?.trim() || item.session_id}</strong>
              {item.nickname?.trim() && (
                <div>
                  <small>세션 ID: {item.session_id}</small>
                </div>
              )}
              <div>메시지 {item.message_count}개</div>
              <small>최근 대화: {formatDate(item.last_message_at)}</small>
            </button>
          ))}

          {hasMoreSessions && (
            <button
              type="button"
              disabled={loadingSessions}
              onClick={() => void loadSessions(sessionOffset)}
              style={{ marginTop: 12 }}
            >
              세션 더 보기
            </button>
          )}
        </div>

        <div style={panelStyle}>
          <h3>대화 이력</h3>

          {!selected ? (
            <p>왼쪽에서 사용자 세션을 선택하세요.</p>
          ) : (
            <>
              <p style={{ overflowWrap: "anywhere" }}>
                세션 ID: <strong>{selected}</strong>
              </p>

              {hasMoreMessages && (
                <button
                  type="button"
                  disabled={loadingMessages}
                  onClick={() => void loadMessages(selected, messageOffset)}
                >
                  이전 메시지 더 보기
                </button>
              )}

              {loadingMessages && <p>메시지를 불러오는 중...</p>}

              {!loadingMessages && messages.length === 0 && (
                <p>표시할 메시지가 없습니다.</p>
              )}

              {messages.map((message) => {
                const isUser = message.role === "user";

                return (
                  <div
                    key={message.id}
                    style={{
                      marginTop: 12,
                      padding: 12,
                      border: "1px solid #64748b",
                      borderRadius: 10,
                      background: isUser ? "#1e3a5f" : "#334155",
                      color: "#ffffff",
                      overflowWrap: "anywhere",
                    }}
                  >
                    <strong>
                      {isUser
                        ? "사용자"
                        : message.role === "assistant"
                          ? "AI"
                          : message.role}
                    </strong>

                    <small style={{ display: "block", opacity: 0.8 }}>
                      {formatDate(message.created_at)}
                    </small>

                    <p style={{ whiteSpace: "pre-wrap", marginBottom: 0 }}>
                      {message.content}
                    </p>
                  </div>
                );
              })}
            </>
          )}
        </div>
      </div>
    </section>
  );
}
