import React, { useEffect, useState } from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import AdminPage from "./AdminPage";
import AdminLogin from "./AdminLogin";
import "./style.css";

type AdminAuthState = "checking" | "authenticated" | "unauthenticated";

function AdminRoute() {
  const [authState, setAuthState] =
    useState<AdminAuthState>("checking");

  useEffect(() => {
    const controller = new AbortController();

    async function checkSession() {
      try {
        const response = await fetch("/api/admin/session/status", {
          method: "GET",
          credentials: "same-origin",
          cache: "no-store",
          signal: controller.signal,
        });

        if (!response.ok) {
          throw new Error("Session check failed");
        }

        const result: { authenticated?: boolean } =
          await response.json();

        if (!controller.signal.aborted) {
          setAuthState(
            result.authenticated === true
              ? "authenticated"
              : "unauthenticated"
          );
        }
      } catch {
        if (!controller.signal.aborted) {
          setAuthState("unauthenticated");
        }
      }
    }

    void checkSession();

    return () => controller.abort();
  }, []);

  if (authState === "checking") {
    return (
      <div
        role="status"
        style={{
          minHeight: "100vh",
          background: "#0b1020",
          color: "#f1f5f9",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          fontFamily: "Arial, sans-serif",
        }}
      >
        관리자 인증 상태 확인 중...
      </div>
    );
  }

  if (authState === "unauthenticated") {
    return (
      <AdminLogin
        onAuthenticated={() => setAuthState("authenticated")}
      />
    );
  }

  return (
    <AdminPage
      onLoggedOut={() => setAuthState("unauthenticated")}
    />
  );
}

const pathname = window.location.pathname;
const isAdminPage = pathname === "/admin" || pathname === "/admin/";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    {isAdminPage ? <AdminRoute /> : <App />}
  </React.StrictMode>
);