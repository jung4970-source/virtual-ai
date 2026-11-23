import { useEffect, useState } from "react";
import type { CSSProperties } from "react";

interface MemoryItem {
  id: number;
  session_id: string;
  content: string;
  importance: number;
  category: string;
  is_protected: boolean;
  created_at: string;
  updated_at: string;
}

interface MemoryResponse {
  items: MemoryItem[];
  total: number;
  limit: number;
  offset: number;
}

const PAGE_SIZE = 10;

export default function AdminMemory() {
  const [data, setData] = useState<MemoryResponse | null>(null);
  const [offset, setOffset] = useState(0);
  const [reload, setReload] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();

    async function loadMemories() {
      setLoading(true);
      setError("");

      try {
        const params = new URLSearchParams({
          limit: String(PAGE_SIZE),
          offset: String(offset),
        });

        const response = await fetch(
          `/api/admin/memories?${params.toString()}`,
          {
            method: "GET",
            credentials: "same-origin",
            cache: "no-store",
            signal: controller.signal,
          }
        );

        if (!response.ok) {
          if (response.status === 401) {
            throw new Error("관리자 세션이 만료되었습니다.");
          }

          throw new Error(
            `기억 목록 조회 실패 (HTTP ${response.status})`
          );
        }

        const result: MemoryResponse = await response.json();

        if (
          !result ||
          !Array.isArray(result.items) ||
          typeof result.total !== "number" ||
          typeof result.limit !== "number" ||
          typeof result.offset !== "number"
        ) {
          throw new Error("기억 목록 응답 형식이 올바르지 않습니다.");
        }

        if (!controller.signal.aborted) {
          setData(result);
        }
      } catch (cause) {
        if (!controller.signal.aborted) {
          setError(
            cause instanceof Error
              ? cause.message
              : "기억 목록 조회 중 오류가 발생했습니다."
          );
        }
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }

    void loadMemories();

    return () => controller.abort();
  }, [offset, reload]);

  const totalPages = data
    ? Math.ceil(data.total / PAGE_SIZE)
    : 0;

  const currentPage = Math.floor(offset / PAGE_SIZE) + 1;

  function formatDate(value: string) {
    const date = new Date(value);

    return Number.isNaN(date.getTime())
      ? "-"
      : date.toLocaleString("ko-KR");
  }

  return (
    <section style={styles.container}>
      <div style={styles.toolbar}>
        <div>
          <strong>장기 기억 목록</strong>
          <p style={styles.muted}>
            저장된 AI 기억 데이터를 조회합니다.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setReload((value) => value + 1)}
          disabled={loading}
          style={styles.button}
        >
          {loading ? "조회 중..." : "새로고침"}
        </button>
      </div>

      {data && (
        <div style={styles.summary}>
          전체 기억 {data.total}개
        </div>
      )}

      {error && (
        <p role="alert" style={styles.error}>
          {error}
        </p>
      )}

      {loading && !data && (
        <p style={styles.muted}>기억 목록을 불러오는 중...</p>
      )}

      {!loading && data && data.items.length === 0 && (
        <p style={styles.muted}>등록된 기억이 없습니다.</p>
      )}

      {data && data.items.length > 0 && (
        <div style={styles.list}>
          {data.items.map((memory) => (
            <article key={memory.id} style={styles.item}>
              <div style={styles.itemHeader}>
                <strong>기억 #{memory.id}</strong>

                <div style={styles.tags}>
                  <span style={styles.tag}>
                    {memory.category}
                  </span>

                  <span style={styles.tag}>
                    중요도 {memory.importance}
                  </span>

                  {memory.is_protected && (
                    <span style={styles.protected}>
                      보호됨
                    </span>
                  )}
                </div>
              </div>

              <p style={styles.content}>
                {memory.content}
              </p>

              <div style={styles.metadata}>
                <span>생성: {formatDate(memory.created_at)}</span>
                <span>수정: {formatDate(memory.updated_at)}</span>
              </div>
            </article>
          ))}
        </div>
      )}

      <div style={styles.pagination}>
        <button
          type="button"
          style={styles.button}
          disabled={loading || offset === 0}
          onClick={() => setOffset((value) =>
            Math.max(0, value - PAGE_SIZE)
          )}
        >
          이전
        </button>

        <span style={styles.muted}>
          {totalPages === 0 ? 0 : currentPage} / {totalPages}
        </span>

        <button
          type="button"
          style={styles.button}
          disabled={
            loading ||
            !data ||
            offset + PAGE_SIZE >= data.total
          }
          onClick={() => setOffset((value) =>
            value + PAGE_SIZE
          )}
        >
          다음
        </button>
      </div>
    </section>
  );
}

const styles: Record<string, CSSProperties> = {
  container: {
    display: "flex",
    flexDirection: "column",
    gap: "18px",
  },
  toolbar: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    gap: "12px",
    flexWrap: "wrap",
  },
  summary: {
    color: "#93c5fd",
    fontSize: "14px",
  },
  list: {
    display: "flex",
    flexDirection: "column",
    gap: "12px",
  },
  item: {
    background: "#1e293b",
    border: "1px solid #334155",
    borderRadius: "10px",
    padding: "16px",
  },
  itemHeader: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    flexWrap: "wrap",
    gap: "10px",
  },
  tags: {
    display: "flex",
    gap: "7px",
    flexWrap: "wrap",
  },
  tag: {
    background: "#334155",
    color: "#cbd5e1",
    padding: "4px 8px",
    borderRadius: "6px",
    fontSize: "12px",
  },
  protected: {
    background: "#713f12",
    color: "#fde68a",
    padding: "4px 8px",
    borderRadius: "6px",
    fontSize: "12px",
  },
  content: {
    color: "#f1f5f9",
    lineHeight: 1.7,
    overflowWrap: "anywhere",
    margin: "14px 0",
  },
  metadata: {
    display: "flex",
    flexWrap: "wrap",
    gap: "12px",
    color: "#94a3b8",
    fontSize: "12px",
  },
  muted: {
    color: "#94a3b8",
    fontSize: "13px",
  },
  error: {
    color: "#fca5a5",
    background: "#451a1a",
    padding: "12px",
    borderRadius: "8px",
  },
  button: {
    background: "#1e3a5f",
    color: "#ffffff",
    border: "1px solid #3b82f6",
    borderRadius: "8px",
    padding: "9px 15px",
    cursor: "pointer",
  },
  pagination: {
    display: "flex",
    justifyContent: "center",
    alignItems: "center",
    gap: "20px",
    marginTop: "8px",
  },
};