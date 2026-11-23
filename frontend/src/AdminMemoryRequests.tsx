import { useEffect, useState } from "react";

type ChangeRequest = {
  id: number;
  memory_id: number | null;
  session_id: string | null;
  action: string;
  proposed_content: string | null;
  approved_content: string | null;
  status: string;
  reason: string | null;
  created_at: string | null;
  reviewed_at: string | null;
  applied_at: string | null;
  conflict_detected_at: string | null;
};

type ChangeRequestResponse = {
  items: ChangeRequest[];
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

export default function AdminMemoryRequests() {
  const [items, setItems] = useState<ChangeRequest[]>([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [refreshKey, setRefreshKey] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reviewingId, setReviewingId] = useState<number | null>(null);
  const [reviewError, setReviewError] = useState("");

  useEffect(() => {
    const controller = new AbortController();

    async function load() {
      setLoading(true);
      setError("");

      try {
        const response = await fetch(
          `/api/admin/memories/change-requests?limit=${PAGE_SIZE}&offset=${offset}`,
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

        const data: ChangeRequestResponse = await response.json();

        if (controller.signal.aborted) return;

        setItems(data.items);
        setTotal(data.total);
      } catch (err) {
        if (controller.signal.aborted) return;

        setError(
          err instanceof Error ? err.message : "조회에 실패했습니다."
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

  async function reviewRequest(
    item: ChangeRequest,
    decision: "approved" | "rejected"
  ) {
    if (reviewingId !== null) return;

    if (item.status !== "pending" || !item.session_id) {
      setReviewError("처리할 수 없는 요청입니다.");
      return;
    }

    const label = decision === "approved" ? "승인" : "거절";

    if (!window.confirm(
      `변경 요청 #${item.id}을(를) ${label}하시겠습니까?\n\n` +
      "승인하더라도 실제 기억에는 아직 적용되지 않습니다."
    )) {
      return;
    }

    setReviewingId(item.id);
    setReviewError("");

    try {
      const response = await fetch(
        `/api/admin/memories/change-requests/${item.id}/review`,
        {
          method: "POST",
          credentials: "same-origin",
          cache: "no-store",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            session_id: item.session_id,
            decision,
          }),
        }
      );

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }

      setRefreshKey((value) => value + 1);
    } catch (err) {
      setReviewError(
        err instanceof Error ? err.message : "요청 처리에 실패했습니다."
      );
    } finally {
      setReviewingId(null);
    }
  }
  const buttonStyle = {
    padding: "8px 12px",
    border: "1px solid #64748b",
    borderRadius: 6,
    cursor: "pointer",
  };

  return (
    <section style={{ display: "grid", gap: 16 }}>
      <header>
        <h2>기억 변경 요청</h2>
        <p>변경 요청을 조회합니다. 승인 및 적용 기능은 아직 비활성화되어 있습니다.</p>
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

      {reviewError && (
        <p role="alert" style={{ color: "#dc2626" }}>
          승인·거절 처리 실패: {reviewError}
        </p>
      )}

      {loading && <p>변경 요청을 불러오는 중...</p>}

      {error && (
        <p role="alert" style={{ color: "#dc2626" }}>
          변경 요청 조회 실패: {error}
        </p>
      )}

      {!loading && !error && items.length === 0 && (
        <p>표시할 변경 요청이 없습니다.</p>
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
            <strong>요청 #{item.id}</strong>
            <span>유형: {item.action}</span>
            <span>상태: {item.status}</span>
          </div>

          <p>기억 ID: {item.memory_id ?? "-"}</p>
          <p>요청 사유: {item.reason || "-"}</p>
          <p style={{ whiteSpace: "pre-wrap" }}>
            제안 내용: {item.proposed_content || "-"}
          </p>
          <p>생성일: {formatDate(item.created_at)}</p>
          <p>검토일: {formatDate(item.reviewed_at)}</p>
          <p>적용일: {formatDate(item.applied_at)}</p>

          {item.status === "pending" && (
            <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
              <button
                type="button"
                style={buttonStyle}
                disabled={reviewingId !== null || !item.session_id}
                onClick={() => void reviewRequest(item, "approved")}
              >
                {reviewingId === item.id ? "처리 중..." : "승인"}
              </button>

              <button
                type="button"
                style={buttonStyle}
                disabled={reviewingId !== null || !item.session_id}
                onClick={() => void reviewRequest(item, "rejected")}
              >
                거절
              </button>
            </div>
          )}
        </article>
      ))}

      <nav style={{ display: "flex", gap: 12, alignItems: "center" }}>
        <button
          type="button"
          style={buttonStyle}
          disabled={loading || offset === 0}
          onClick={() => setOffset((value) => Math.max(0, value - PAGE_SIZE))}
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