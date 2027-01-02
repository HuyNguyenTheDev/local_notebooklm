export type User = {
  id: string;
  email: string;
};

export type ParseStatus = "uploading" | "pending" | "processing" | "done" | "failed";

export type IngestErrorCode =
  | "unreadable"
  | "encrypted"
  | "no_text"
  | "too_long"
  | "file_missing"
  | "processing_failed";

export type DocumentPreview = {
  id: string;
  filename: string;
  file_type: string;
  parse_status: ParseStatus;
  error_code: IngestErrorCode | null;
  created_at: string;
};

export type DocumentContent = DocumentPreview & {
  raw_text: string | null;
};

export type DocumentChunk = {
  id: string;
  chunk_index: number;
  content: string;
  /** The headings above it in the document. */
  heading: string | null;
  page_start: number | null;
  page_end: number | null;
  token_count?: number | null;
  embed_model?: string | null;
};

/** A chunk that the AI was given for an answer. */
export type Source = {
  number: number;
  filename: string;
  chunk_index: number;
  page_start: number | null;
  page_end: number | null;
  content: string;
};

/** One thing that the AI did before it answered. */
export type Step = {
  kind: "recalling" | "thinking" | "searching" | "listing" | "reading" | "creating" | "checking";
  /** The thought, the search query or the file names */
  text: string;
  /** Passages, or documents or mind maps in a list. Null while the step is running, and for thoughts. */
  count: number | null;
  filenames: string[];
  start: number | null;
  total: number | null;
  /** What the user asked the AI to create. Null if it was not possible. */
  artifact_id: string | null;
  /** False if that already existed. */
  is_new: boolean;
};

export type ChatMessage = {
  id?: string;
  session_id?: string;
  role: "user" | "assistant";
  content: string;
  sources?: Source[];
  steps?: Step[];
  /** Questions to ask next */
  suggestions?: string[];
  search_mode?: ChatSearchMode;
  created_at?: string;
};

export type ChatSession = {
  id: string;
  title: string;
  created_at: string;
};

export type ChatErrorCode = "search_unavailable" | "model_unavailable" | "internal";

/** What the server sends while it answers a question, in this order. */
export type ChatEvent =
  | { type: "session"; session_id: string }
  // All the steps so far. Text received before this is not part of the answer.
  | { type: "steps"; steps: Step[] }
  | { type: "token"; text: string }
  | { type: "sources"; sources: Source[] }
  | { type: "suggestions"; suggestions: string[] }
  | { type: "done" }
  | { type: "error"; code: ChatErrorCode };

export type ChatSearchMode = "vector" | "bm25" | "hybrid";

export type WorkspacePreview = {
  id: string;
  name: string;
  created_at: string;
};

export type WorkspaceSummary = WorkspacePreview & { document_count: number };

type UsageTotals = {
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
  runs: number;
  failed_runs: number;
  workspaces: number;
  chat_latency_ms: number | null;
};

export type DailyUsage = { day: string; input_tokens: number; output_tokens: number };

type UsageFeature = "chat" | "search" | "ingest" | "study";

export type UsageReport = {
  chat_model: string;
  /** For the last 24 hours. Null if there is no limit. */
  budget: { limit_usd: number; spent_usd: number } | null;
  totals: UsageTotals;
  previous: UsageTotals;
  daily: DailyUsage[];
  by_model: { feature: UsageFeature; model: string; tokens: number; cost_usd: number }[];
};

export type UsageRun = {
  id: string;
  feature: UsageFeature;
  title: string | null;
  model: string;
  status: "completed" | "failed";
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
  latency_ms: number;
  created_at: string;
};

/** Null means every document. */
export type StudyInput = { language: "en" | "vi"; document_ids: string[] | null };

export type QuizOptions = { question_count: 5 | 10 | 20; difficulty: "easy" | "medium" | "hard" };

export type StudyRequest =
  | { kind: "mindmap"; input: StudyInput }
  | { kind: "quiz"; input: StudyInput & QuizOptions };

/** Something to study with that was created from the documents. */
export type Artifact = {
  id: string;
  kind: "mindmap" | "quiz";
  title: string;
  /** What the user has chosen. The last two are only for a quiz. */
  input: StudyInput & Partial<QuizOptions>;
  status: "pending" | "processing" | "done" | "failed";
  /** Null until the worker has divided the documents, and when it has finished. */
  progress: { step: "reading" | "arranging" | "writing" | "checking"; done: number; total: number } | null;
  error_code: string | null;
  created_at: string;
};

export type MindmapNode = { title: string; passage_ids: string[]; children: MindmapNode[] };

export type MindmapContent = {
  title: string;
  branches: MindmapNode[];
  passage_count: number;
  idea_count: number;
  /** Ideas that were left out because another one says the same. */
  repeated_count: number;
};

export type SourcePassage = Omit<Source, "number">;

/** A quiz without its answers. A question and an option are known by their place in the list. */
export type QuizContent = {
  questions: { question: string; options: string[] }[];
  /** The AI can find fewer questions than the user wanted. */
  wanted_count: number;
  read_count: number;
  passage_count: number;
};

export type QuizAnswer = { choice: number; correct: number; explanation: string; sources: SourcePassage[] };

/** One time that the user takes a quiz, or only some of its questions. */
export type QuizAttempt = { id: string; questions: number[]; answers: Record<number, QuizAnswer> };

export type ArtifactDetail = Artifact & {
  /** By passage ID. Passages of deleted documents are missing. */
  sources: Record<string, SourcePassage>;
} & ({ kind: "mindmap"; content: MindmapContent | null } | { kind: "quiz"; content: QuizContent | null });

// Use "localhost", not "127.0.0.1": browsers treat them as different sites and would not
// send the login cookies from http://localhost:3000.
const API_BASE_URL = process.env.NEXT_PUBLIC_BACKEND_URL ?? "http://localhost:8000";

/** Fired on `window` with the new workspace, because the top bar also shows its name. */
export const WORKSPACE_RENAMED_EVENT = "workspace-renamed";

/** Fired on `window` when the login has ended and the user must log in again. */
export const LOGGED_OUT_EVENT = "logged-out";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

function send(path: string, init?: RequestInit): Promise<Response> {
  return fetch(`${API_BASE_URL}${path}`, { cache: "no-store", credentials: "include", ...init });
}

async function parse<T>(response: Response): Promise<T> {
  const data = response.status === 204 ? undefined : await response.json().catch(() => undefined);
  if (!response.ok) {
    const detail = typeof data?.detail === "string" ? data.detail : `Request failed (${response.status})`;
    throw new ApiError(response.status, detail);
  }
  return data as T;
}

/** Call the API. If the access token has expired, renew it once and try again. */
async function request<T = void>(path: string, init?: RequestInit): Promise<T> {
  return parse<T>(await sendLoggedIn(path, init));
}

async function sendLoggedIn(path: string, init?: RequestInit): Promise<Response> {
  let response = await send(path, init);
  if (response.status === 401) {
    if (await refreshLogin()) {
      response = await send(path, init);
    } else {
      window.dispatchEvent(new Event(LOGGED_OUT_EVENT));
    }
  }
  return response;
}

function json(method: string, body: unknown): RequestInit {
  return { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
}

let refreshing: Promise<boolean> | null = null;

/** Requests that fail at the same time share one refresh. */
function refreshLogin(): Promise<boolean> {
  refreshing ??= send("/auth/refresh", { method: "POST" })
    .then((response) => response.ok)
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

// Auth. Login and register skip `request`, because their 401 does not mean "token expired".

export async function login(email: string, password: string): Promise<User> {
  return parse(await send("/auth/login", json("POST", { email, password })));
}

export async function register(email: string, password: string): Promise<User> {
  return parse(await send("/auth/register", json("POST", { email, password })));
}

export async function logout(): Promise<void> {
  return parse(await send("/auth/logout", { method: "POST" }));
}

export function getCurrentUser(): Promise<User> {
  return request("/auth/me");
}

// Workspaces

export function getWorkspaces(query = ""): Promise<WorkspaceSummary[]> {
  return request(`/workspaces?${new URLSearchParams({ q: query })}`);
}

export function getWorkspace(workspaceId: string): Promise<WorkspacePreview> {
  return request(`/workspaces/${workspaceId}`);
}

export function createWorkspace(name: string): Promise<WorkspacePreview> {
  return request("/workspaces", json("POST", { name }));
}

export async function renameWorkspace(workspaceId: string, name: string): Promise<WorkspacePreview> {
  const workspace = await request<WorkspacePreview>(`/workspaces/${workspaceId}`, json("PATCH", { name }));
  window.dispatchEvent(new CustomEvent(WORKSPACE_RENAMED_EVENT, { detail: workspace }));
  return workspace;
}

export function deleteWorkspace(workspaceId: string): Promise<void> {
  return request(`/workspaces/${workspaceId}`, { method: "DELETE" });
}

// Documents

type UploadTicket = { document: DocumentPreview; upload_url: string; content_type: string };

/** Send a file straight to storage with a temporary URL, then let the server process it. */
export async function uploadFile(file: File, workspaceId: string): Promise<void> {
  const ticket = await request<UploadTicket>(
    `/workspaces/${workspaceId}/documents`,
    json("POST", { filename: file.name, size_bytes: file.size }),
  );
  const id = ticket.document.id;
  try {
    // This goes to another server, so it must not carry our login cookies.
    const response = await fetch(ticket.upload_url, {
      method: "PUT",
      headers: { "Content-Type": ticket.content_type },
      body: file,
    });
    if (!response.ok) throw new Error(`Upload failed (${response.status})`);
    await request(`/workspaces/${workspaceId}/documents/${id}/complete`, { method: "POST" });
  } catch (err) {
    // Remove the empty entry. If this fails too, the server cleans it up later.
    await deleteDocument(id, workspaceId).catch(() => undefined);
    throw err;
  }
}

export function getDocuments(workspaceId: string): Promise<DocumentPreview[]> {
  return request(`/workspaces/${workspaceId}/documents`);
}

export function getDocumentContent(id: string, workspaceId: string): Promise<DocumentContent> {
  return request(`/workspaces/${workspaceId}/documents/${id}`);
}

export function getDocumentChunks(id: string, workspaceId: string): Promise<DocumentChunk[]> {
  return request(`/workspaces/${workspaceId}/documents/${id}/chunks`);
}

/** Process the original file again. */
export function retryDocument(id: string, workspaceId: string): Promise<void> {
  return request(`/workspaces/${workspaceId}/documents/${id}/retry`, { method: "POST" });
}

export function renameDocument(id: string, filename: string, workspaceId: string): Promise<DocumentPreview> {
  return request(`/workspaces/${workspaceId}/documents/${id}`, json("PATCH", { filename }));
}

export function deleteDocument(id: string, workspaceId: string): Promise<void> {
  return request(`/workspaces/${workspaceId}/documents/${id}`, { method: "DELETE" });
}

// Study

export function getArtifacts(workspaceId: string): Promise<Artifact[]> {
  return request(`/workspaces/${workspaceId}/artifacts`);
}

export function getArtifact(id: string, workspaceId: string): Promise<ArtifactDetail> {
  return request(`/workspaces/${workspaceId}/artifacts/${id}`);
}

/** Start creating something. It is ready later. */
export function createArtifact(workspaceId: string, study: StudyRequest): Promise<Artifact> {
  return request(`/workspaces/${workspaceId}/artifacts`, json("POST", study));
}

export function retryArtifact(id: string, workspaceId: string): Promise<void> {
  return request(`/workspaces/${workspaceId}/artifacts/${id}/retry`, { method: "POST" });
}

export function deleteArtifact(id: string, workspaceId: string): Promise<void> {
  return request(`/workspaces/${workspaceId}/artifacts/${id}`, { method: "DELETE" });
}

/** Null if the user has never answered a question of this quiz. */
export function getLatestAttempt(quizId: string, workspaceId: string): Promise<QuizAttempt | null> {
  return request(`/workspaces/${workspaceId}/artifacts/${quizId}/attempts/latest`);
}

/** Begin again. No questions means the whole quiz. */
export function startAttempt(quizId: string, workspaceId: string, questions: number[] | null): Promise<QuizAttempt> {
  return request(`/workspaces/${workspaceId}/artifacts/${quizId}/attempts`, json("POST", { questions }));
}

/** The first choice counts. Another one only returns the answer again. */
export function answerQuestion(
  quizId: string,
  workspaceId: string,
  attemptId: string,
  question: number,
  choice: number,
): Promise<QuizAnswer> {
  const path = `/workspaces/${workspaceId}/artifacts/${quizId}/attempts/${attemptId}/answers`;
  return request(path, json("POST", { question, choice }));
}

// Chat

export function getChatSessions(workspaceId: string): Promise<ChatSession[]> {
  return request(`/workspaces/${workspaceId}/chat/sessions`);
}

export function getChatMessages(sessionId: string, workspaceId: string): Promise<ChatMessage[]> {
  return request(`/workspaces/${workspaceId}/chat/sessions/${sessionId}/messages`);
}

export function renameChatSession(sessionId: string, workspaceId: string, title: string): Promise<ChatSession> {
  return request(`/workspaces/${workspaceId}/chat/sessions/${sessionId}`, json("PATCH", { title }));
}

export function deleteChatSession(sessionId: string, workspaceId: string): Promise<void> {
  return request(`/workspaces/${workspaceId}/chat/sessions/${sessionId}`, { method: "DELETE" });
}

/** Ask a question and receive the answer piece by piece. Aborting the signal stops the model. */
export async function* streamChat(
  question: string,
  workspaceId: string,
  sessionId: string | null,
  searchMode: ChatSearchMode,
  /** Search only these documents. `undefined` means all of them, an empty list means none. */
  documentIds: string[] | undefined,
  signal: AbortSignal,
): AsyncGenerator<ChatEvent> {
  const response = await sendLoggedIn(`/workspaces/${workspaceId}/chat`, {
    ...json("POST", {
      question,
      session_id: sessionId,
      search_mode: searchMode,
      document_ids: documentIds,
    }),
    signal,
  });
  if (!response.ok || !response.body) return parse<never>(response);

  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) return;
    // One network packet can hold several events, or only part of one.
    const events = (buffer + value).split("\n\n");
    buffer = events.pop() ?? "";
    for (const event of events) yield JSON.parse(event.slice("data: ".length)) as ChatEvent;
  }
}

// Usage

/** The server groups by calendar day, so it needs to know when the user's day starts. */
function usagePeriod(days: number): Record<string, string> {
  return { days: String(days), utc_offset: String(-new Date().getTimezoneOffset()) };
}

export function getUsage(days: number): Promise<UsageReport> {
  return request(`/usage?${new URLSearchParams(usagePeriod(days))}`);
}

export function getUsageRuns(days: number, limit: number): Promise<UsageRun[]> {
  return request(`/usage/runs?${new URLSearchParams({ ...usagePeriod(days), limit: String(limit) })}`);
}
