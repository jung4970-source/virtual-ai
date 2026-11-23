import { useEffect, useState } from "react";

type MemoryHistoryItem = {
  id: number;
  memory_id: number | null;
  request_id: number | null;
  session_id: string | null;
  action: string;
  previous_content: string | null;
  previous_importance: number | null;
  previous_category: string | null;
  previous_is_protected: boolean | null;
  changed_at: string | null;
};

type MemoryHistoryResponse = {
  items: MemoryHistoryItem[];
  total: number;
  limit: number;
  offset: number;
};

const PAGE_SIZE = 10;

function formatDate(value: string | null): string {
  if (!value) return "-";

  const date = new Date(value);

  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleString("ko-KR");
}

export default function AdminMemoryHistory() {
  const [items, setItems] = useState<MemoryHistoryItem[]>([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [refreshKey, setRefreshKey] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();

    async function load() {
      setLoading(true);
      setError("");

      try {
        const response = await fetch(
          `/api/admin/memories/history?limit=${PAGE_SIZE}&offset=${offset}`,
          {
            method: "GET",
            credentials: "same-origin",
            cache: "no-store",
            signal: controller.signal,
          }
        );

        if (!response.ok) {
          throw new Error(`HTTP ${response.status}`);
        }

        const data: MemoryHistoryResponse = await response.json();

        if (controller.signal.aborted) return;

        setItems(data.items);
        setTotal(data.total);
      } catch (err) {
        if (controller.signal.aborted) return;

        setError(
          err instanceof Error
            ? err.message
            : "변경 이력 조회에 실패했습니다."
        );

        setItems([]);
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }
    }

    void load();

    return () => controller.abort();
  }, [offset, refreshKey]);

  const buttonStyle = {
    padding: "8px 12px",
    border: "1px solid #64748b",
    borderRadius: 6,
    cursor: "pointer",
  };

  return (
    <section style={{ display: "grid", gap: 16 }}>
      <header>
        <h2>기억 변경 이력</h2>
        <p>기억 변경 기록을 조회합니다. 이 화면에서는 데이터를 수정하지 않습니다.</p>
      </header>

      <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
        <strong>전체 {total}건</strong>

        <button
          type="button"
          style={buttonStyle}
          onClick={() => setRefreshKey((value) => value + 1)}
        >
          새로고침
        </button>
      </div>

      {loading && <p>변경 이력을 불러오는 중...</p>}

      {error && (
        <p role="alert" style={{ color: "#dc2626" }}>
          변경 이력 조회 실패: {error}
        </p>
      )}

      {!loading && !error && items.length === 0 && (
        <p>표시할 변경 이력이 없습니다.</p>
      )}

      {!loading && !error && items.map((item) => (
        <article
          key={item.id}
          style={{
            border: "1px solid #64748b",
            borderRadius: 8,
            padding: 16,
            overflowWrap: "anywhere",
          }}
        >
          <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
            <strong>이력 #{item.id}</strong>
            <span>변경 유형: {item.action}</span>
          </div>

          <p>기억 ID: {item.memory_id ?? "-"}</p>
          <p>요청 ID: {item.request_id ?? "-"}</p>

          <p style={{ whiteSpace: "pre-wrap" }}>
            변경 전 내용: {item.previous_content ?? "-"}
          </p>

          <p>변경 전 중요도: {item.previous_importance ?? "-"}</p>
          <p>변경 전 카테고리: {item.previous_category ?? "-"}</p>
          <p>
            변경 전 보호 여부:{" "}
            {item.previous_is_protected === null
              ? "-"
              : item.previous_is_protected
                ? "보호"
                : "일반"}
          </p>

          <p>변경 일시: {formatDate(item.changed_at)}</p>
        </article>
      ))}

      <nav style={{ display: "flex", gap: 12, alignItems: "center" }}>
        <button
          type="button"
          style={buttonStyle}
          disabled={loading || offset === 0}
          onClick={() =>
            setOffset((value) => Math.max(0, value - PAGE_SIZE))
          }
        >
          이전
        </button>

        <span>
          {total === 0 ? 0 : offset + 1}–
          {Math.min(offset + PAGE_SIZE, total)} / {total}
        </span>

        <button
          type="button"
          style={buttonStyle}
          disabled={loading || offset + PAGE_SIZE >= total}
          onClick={() => setOffset((value) => value + PAGE_SIZE)}
        >
          다음
        </button>
      </nav>
    </section>
  );
}