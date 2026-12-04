import { MutationCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { App } from "./app/App";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { ApiError } from "./lib/api";
import { AuthProvider } from "./lib/auth";
import "./index.css";

const NO_RETRY_STATUSES = new Set([0, 400, 401, 403, 404, 409, 422, 429, 500, 502, 503, 504, 508]);

const queryClient: QueryClient = new QueryClient({
  // After ANY successful action (assign, submit, review, comment ...) re-read the notification count, because the action
  // may have created or cleared notices; this replaces the old WebSocket push.
  mutationCache: new MutationCache({ onSuccess: () => { void queryClient.invalidateQueries({ queryKey: ["notifications"] }); } }),
  defaultOptions: {
    queries: {
      retry: (failureCount, err) => !(err instanceof ApiError && NO_RETRY_STATUSES.has(err.status)) && failureCount < 1,
      refetchOnWindowFocus: false,
      staleTime: 20_000,
    },
  },
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <AuthProvider>
            <App />
          </AuthProvider>
        </BrowserRouter>
      </QueryClientProvider>
    </ErrorBoundary>
  </StrictMode>,
);
