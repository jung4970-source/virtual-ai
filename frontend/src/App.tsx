import { useEffect, useRef, useState } from "react";
import type { KeyboardEvent } from "react";

type ChatRole = "system" | "user" | "assistant";

interface ChatMessage {
  id: string;
  role: ChatRole;
  content: string;
  time: string;
  nickname?: string;
}

interface ChatResponse {
  reply: string;
}

function currentTime(): string {
  return new Date().toLocaleTimeString("ko-KR", {
    hour: "2-digit",
    minute: "2-digit",
  });
}

function makeMessage(
  role: ChatRole,
  content: string,
  nickname?: string
): ChatMessage {
  return {
    nickname,
    id: crypto.randomUUID(),
    role,
    content,
    time: currentTime(),
  };
}

export default function App() {
  const [messages, setMessages] = useState<ChatMessage[]>([
    makeMessage(
      "system",
      "Virtual AI 채팅에 오신 것을 환영합니다."
    ),
  ]);

  const [input, setInput] = useState("");

  const [viewerNickname, setViewerNickname] = useState(() => {
    try {
      return localStorage.getItem("virtual-ai-viewer-nickname") ?? "";
    } catch {
      return "";
    }
  });

  useEffect(() => {
    try {
      const nickname = viewerNickname.trim();

      if (nickname) {
        localStorage.setItem("virtual-ai-viewer-nickname", nickname);
      } else {
        localStorage.removeItem("virtual-ai-viewer-nickname");
      }
    } catch {
      // Storage unavailable.
    }
  }, [viewerNickname]);
  const [isSending, setIsSending] = useState(false);
  const [realAiEnabled, setRealAiEnabled] = useState(true);

  const [sessionId] = useState(() => {
    const storageKey = "virtual-ai-viewer-session-id";

    try {
      const existing = localStorage.getItem(storageKey);

      if (existing && /^web-[0-9a-f-]{36}$/i.test(existing)) {
        return existing;
      }

      const created = `web-${crypto.randomUUID()}`;
      localStorage.setItem(storageKey, created);
      return created;
    } catch {
      return `web-${crypto.randomUUID()}`;
    }
  });

  const [ttsMessageId, setTtsMessageId] = useState<string | null>(null);
  const [ttsLoadingId, setTtsLoadingId] = useState<string | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const audioUrlRef = useRef<string | null>(null);
  const ttsRequestRef = useRef<AbortController | null>(null);
  const ttsGenerationRef = useRef(0);
  const lipSyncFrameRef = useRef<HTMLIFrameElement | null>(null);
  const lipSyncContextRef = useRef<AudioContext | null>(null);
  const lipSyncAnimationRef = useRef<number | null>(null);

  function sendLipSync(action: "amplitude" | "stop", value?: number) {
    const target = lipSyncFrameRef.current?.contentWindow;
    if (!target) return;

    target.postMessage(
      {
        type: "VIRTUAL_AI_TTS_LIPSYNC",
        action,
        ...(action === "amplitude" ? { value: value ?? 0 } : {}),
      },
      window.location.origin
    );
  }

  function stopLipSync() {
    if (lipSyncAnimationRef.current !== null) {
      cancelAnimationFrame(lipSyncAnimationRef.current);
      lipSyncAnimationRef.current = null;
    }

    sendLipSync("stop");

    if (lipSyncContextRef.current) {
      const context = lipSyncContextRef.current;
      lipSyncContextRef.current = null;
      void context.close().catch(() => {});
    }
  }

  function startLipSync(audio: HTMLAudioElement, generation: number) {
    const context = new AudioContext();
    const source = context.createMediaElementSource(audio);
    const analyser = context.createAnalyser();

    analyser.fftSize = 1024;

    source.connect(analyser);
    analyser.connect(context.destination);

    lipSyncContextRef.current = context;

    const samples = new Float32Array(analyser.fftSize);

    function tick() {
      if (
        generation !== ttsGenerationRef.current ||
        audioRef.current !== audio ||
        lipSyncContextRef.current !== context
      ) {
        return;
      }

      analyser.getFloatTimeDomainData(samples);

      let sum = 0;

      for (const sample of samples) {
        sum += sample * sample;
      }

      const rms = Math.sqrt(sum / samples.length);
      const amplitude = Math.min(1, Math.max(0, rms * 5));

      sendLipSync("amplitude", amplitude);

      lipSyncAnimationRef.current = requestAnimationFrame(tick);
    }

    tick();

    return context;
  }

  function stopTts() {
    stopLipSync();
    ttsGenerationRef.current += 1;
    ttsRequestRef.current?.abort();
    ttsRequestRef.current = null;

    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.src = "";
      audioRef.current = null;
    }

    if (audioUrlRef.current) {
      URL.revokeObjectURL(audioUrlRef.current);
      audioUrlRef.current = null;
    }

    setTtsMessageId(null);
    setTtsLoadingId(null);
  }

  function cleanTextForTts(text: string): string {
    return text
      .replace(
        /[\p{Extended_Pictographic}\p{Emoji_Presentation}\p{Regional_Indicator}]/gu,
        ""
      )
      .replace(/[\u200D\uFE0E\uFE0F\u20E3]/g, "")
      .replace(/[ \t]{2,}/g, " ")
      .replace(/\n{3,}/g, "\n\n")
      .trim();
  }
  async function playTts(message: ChatMessage) {
    if (
      ttsMessageId === message.id ||
      ttsLoadingId === message.id
    ) {
      stopTts();
      return;
    }

    stopTts();

    const generation = ttsGenerationRef.current;
    const controller = new AbortController();
    ttsRequestRef.current = controller;
    setTtsLoadingId(message.id);

    try {
      const response = await fetch("/api/tts/synthesize", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: cleanTextForTts(message.content) }),
        signal: controller.signal,
      });

      if (!response.ok) {
        throw new Error(`TTS HTTP ${response.status}`);
      }

      const blob = await response.blob();

      if (!blob.type.startsWith("audio/") || blob.size === 0) {
        throw new Error("Invalid TTS audio response");
      }

      if (generation !== ttsGenerationRef.current) {
        return;
      }

      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);

      audioUrlRef.current = url;
      audioRef.current = audio;

      audio.onended = () => {
        if (generation === ttsGenerationRef.current) {
          stopTts();
        }
      };

      audio.onerror = () => {
        if (generation === ttsGenerationRef.current) {
          stopTts();
        }
      };

      const lipSyncContext = startLipSync(audio, generation);
      await lipSyncContext.resume();

      if (generation !== ttsGenerationRef.current) {
        return;
      }

      await audio.play();

      if (generation !== ttsGenerationRef.current) {
        audio.pause();
        return;
      }

      setTtsLoadingId(null);
      setTtsMessageId(message.id);
    } catch (error) {
      if (generation !== ttsGenerationRef.current) {
        return;
      }

      const aborted =
        error instanceof DOMException &&
        error.name === "AbortError";

      stopTts();

      if (!aborted) {
        const detail =
          error instanceof Error ? error.message : "Unknown error";

        setMessages((previous) => [
          ...previous,
          makeMessage("system", `음성 재생에 실패했습니다: ${detail}`),
        ]);
      }
    } finally {
      if (generation === ttsGenerationRef.current) {
        ttsRequestRef.current = null;
      }
    }
  }

  useEffect(() => {
    return () => {
      ttsGenerationRef.current += 1;
      ttsRequestRef.current?.abort();
      if (lipSyncAnimationRef.current !== null) {
        cancelAnimationFrame(lipSyncAnimationRef.current);
        lipSyncAnimationRef.current = null;
      }

      sendLipSync("stop");

      if (lipSyncContextRef.current) {
        void lipSyncContextRef.current.close().catch(() => {});
        lipSyncContextRef.current = null;
      }

      audioRef.current?.pause();

      if (audioUrlRef.current) {
        URL.revokeObjectURL(audioUrlRef.current);
      }
    };
  }, []);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({
      behavior: "smooth",
      block: "end",
    });
  }, [messages]);

  async function sendMessage() {
    const content = input.trim();

    if (!content || isSending) {
      return;
    }

    setIsSending(true);
    setInput("");

    setMessages((previous) => [
      ...previous,
      makeMessage("user", content, viewerNickname.trim() || "YOU"),
    ]);

    if (!realAiEnabled) {
      const testMessage = makeMessage(
        "assistant",
        "현재는 로컬 테스트 모드입니다. " +
          "실제 AI 연결을 활성화하면 Ollama 기반 AI와 대화할 수 있습니다."
      );

      setMessages((previous) => [
        ...previous,
        testMessage,
      ]);

      void playTts(testMessage);

      setIsSending(false);
      return;
    }

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          message: content,
          session_id: sessionId,
          nickname: viewerNickname.trim(),
        }),
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }

      const data: ChatResponse = await response.json();

      if (
        typeof data.reply !== "string" ||
        !data.reply.trim()
      ) {
        throw new Error("Invalid AI response");
      }

      const assistantMessage = makeMessage("assistant", data.reply);

      setMessages((previous) => [
        ...previous,
        assistantMessage,
      ]);

      void playTts(assistantMessage);
    } catch (error) {
      const detail =
        error instanceof Error ? error.message : "Unknown error";

      setMessages((previous) => [
        ...previous,
        makeMessage(
          "system",
          `AI 요청에 실패했습니다: ${detail}`
        ),
      ]);
    } finally {
      setIsSending(false);
    }
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();

      if (!event.nativeEvent.isComposing) {
        void sendMessage();
      }
    }
  }

  return (
    <main className="app">
      <header className="header">
        <span className="live-dot" />
        <span>VIRTUAL AI</span>
        <span className="status">LOCAL PREVIEW</span>
      </header>

      <section className="stage">
        <div
          className="live2d-preview"
          style={{
            width: "100%",
            height: "100%",
            minHeight: 0,
            position: "relative",
            overflow: "hidden",
          }}
        >
          <iframe
            ref={lipSyncFrameRef}
            title="Live2D Character"
            src="/live2d/"
            style={{
              width: "100%",
              height: "100%",
              minHeight: 0,
              border: "none",
              display: "block",
            }}
            allow="autoplay"
          />
        </div>
      </section>

      <section className="chat">
        <div className="chat-title">
          <span>LIVE CHAT</span>
          <span className="chat-count">
            {messages.length} messages
          </span>
        </div>

        <label
          style={{
            display: "flex",
            alignItems: "center",
            gap: 8,
            fontSize: 12,
            color: "#c3b4ff",
          }}
        >
          <input
            type="checkbox"
            checked={realAiEnabled}
            disabled={isSending}
            onChange={(event) =>
              setRealAiEnabled(event.target.checked)
            }
          />
          실제 AI 연결
          <span>
            {realAiEnabled ? "ON" : "OFF (테스트 모드)"}
          </span>
        </label>

        <div
          className="viewer-profile"
          style={{
            display: "flex",
            alignItems: "center",
            gap: "12px",
            padding: "12px",
            flexWrap: "wrap"
          }}
        >
          <label htmlFor="viewer-nickname">
            시청자 닉네임
          </label>
          <input
            id="viewer-nickname"
            type="text"
            value={viewerNickname}
            onChange={(event) =>
              setViewerNickname(event.target.value)
            }
            placeholder="닉네임을 입력하세요"
            maxLength={24}
            disabled={isSending}
            autoComplete="nickname"
            style={{
              flex: "1 1 180px",
              minWidth: "120px",
              padding: "8px"
            }}
          />
        </div>

        <div className="chat-messages" aria-live="polite">
          {messages.map((message) => (
            <div
              className={`message message-${message.role}`}
              key={message.id}
            >
              <div className="message-meta">
                <span className="message-author">
                  {message.role === "user"
                    ? message.nickname || "YOU" : message.role === "assistant"
                      ? "VIRTUAL AI"
                      : "SYSTEM"}
                </span>

                <time>{message.time}</time>
              </div>

              <div className="message-content">
                {message.content}
              </div>
              {message.role === "assistant" && (
                <button
                  type="button"
                  onClick={() => void playTts(message)}
                  style={{
                    marginTop: 8,
                    padding: "6px 10px",
                    cursor: "pointer",
                    borderRadius: 6,
                  }}
                >
                  {ttsLoadingId === message.id
                    ? "음성 생성 중... (취소)"
                    : ttsMessageId === message.id
                      ? "■ 음성 정지"
                      : "🔊 음성 재생"}
                </button>
              )}
            </div>
          ))}

          <div ref={bottomRef} />
        </div>

        <div className="chat-composer">
          <textarea
            value={input}
            onChange={(event) => setInput(event.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="AI에게 메시지를 보내세요..."
            rows={2}
            maxLength={2000}
            disabled={isSending}
            aria-label="채팅 메시지"
          />

          <div className="composer-bottom">
            <span>
              {isSending
                ? "AI 응답 대기 중..."
                : "Enter 전송 · Shift+Enter 줄바꿈"}
            </span>

            <button
              type="button"
              onClick={() => void sendMessage()}
              disabled={!input.trim() || isSending}
            >
              {isSending ? "대기 중" : "보내기"}
            </button>
          </div>
        </div>
      </section>
    </main>
  );
}
