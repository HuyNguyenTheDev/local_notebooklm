"use client";

import { createContext, useContext, useEffect, useMemo, useState } from "react";

export type Language = "en" | "vi";
export type ThemeMode = "light" | "dark";

type Dict = Record<string, string>;

type UiContextType = {
  language: Language;
  setLanguage: (value: Language) => void;
  theme: ThemeMode;
  setTheme: (value: ThemeMode) => void;
  t: (key: string) => string;
};

const translations: Record<Language, Dict> = {
  en: {
    // App
    appTitle: "KnowledgeLLM",
    aiActive: "AI Active",
    searchPlaceholder: "Search notebook...",
    // Account
    login: "Log in",
    register: "Create account",
    logout: "Log out",
    password: "Password",
    passwordHint: "At least 12 characters. A few random words work well.",
    noAccount: "No account yet?",
    // Usage
    usageTitle: "AI Agent & Token Usage",
    usageSubtitle: "Tokens, real cost and speed of the AI in all your workspaces.",
    usagePeriod: "Period",
    usageLastDays: "days",
    usageExport: "Export report",
    usageTotalTokens: "Total tokens",
    usageInput: "input",
    usageOutput: "output",
    usageCost: "Cost",
    usagePerRun: "per run on average",
    usageCostHint: "Price reported by OpenRouter",
    usageRuns: "AI runs",
    usageSuccess: "success",
    usageAcross: "In",
    usageLatency: "Average answer time",
    usageLatencyHint: "From question to complete answer",
    usageFaster: "faster than the period before",
    usageSlower: "slower than the period before",
    usageOverTime: "Tokens over time",
    usageOverTimeHint: "Input and output tokens per day",
    usageByModel: "By task and model",
    usageByModelHint: "Share of all tokens",
    usageCurrentModel: "Current chat model",
    usageChat: "Answer questions",
    usageSearch: "Search documents",
    usageIngest: "Process documents",
    usageRecent: "Recent runs",
    usageRecentHint: "Answered questions and processed documents",
    usageShowAll: "Show all",
    usageShowLess: "Show less",
    usageEmpty: "Nothing yet in this period.",
    usageTask: "Task",
    usageInputOutput: "Input / output tokens",
    usageDuration: "Duration",
    usageStatus: "Status",
    usageTime: "Time",
    usageCompleted: "Completed",
    usageFailed: "Failed",
    usageDeleted: "(deleted)",
    haveAccount: "Already have an account?",
    wrongCredentials: "Incorrect email or password.",
    emailTaken: "This email is already registered.",
    invalidRegistration: "Please check the email and password.",
    serverUnavailable: "The server is not responding. Please try again.",
    // Workspace
    pickWorkspace: "Your Workspaces",
    createWorkspace: "Create Workspace",
    workspaceName: "Workspace name...",
    workspaceHint: "Each workspace stores its own documents and chat context.",
    enterWorkspace: "Enter",
    noWorkspace: "No workspaces yet. Create one to begin.",
    workspace: "Workspace",
    workspaceCreatedAt: "Created",
    workspaceExistsAlert: "You already have a workspace with this name.",
    deleteWorkspace: "Delete workspace",
    newWorkspace: "New Workspace",
    yourWorkspaces: "Your Workspaces",
    createFirstWorkspace: "Create your first workspace",
    enterNameHint: "Or enter a name to create a new one",
    enterNameFirst: "Enter a name below to get started",
    supportedFormats: "Supported Formats",
    // Home hero
    heroTag: "New Workspace",
    heroTitle1: "Turn your data into",
    heroTitle2: "deep intelligence.",
    heroSubtitle: "Upload sources to create a knowledge base. AI will synthesize insights from your private documents.",
    helpTooltip: "Need help getting started?",
    // Upload
    uploadTitle: "Upload Documents",
    acceptedTypes: "Accepted",
    upTo: "Up to",
    pagesPerPdf: "pages per PDF",
    errorTooLarge: "The file is too large. The limit is",
    noFiles: "No files selected",
    upload: "Upload",
    uploading: "Uploading...",
    statusUploading: "Uploading",
    statusPending: "Waiting",
    statusProcessing: "Processing",
    statusDone: "Indexed",
    statusFailed: "Failed",
    errorUnreadable: "The file is damaged or is not the type its name says.",
    errorEncrypted: "The PDF is protected with a password.",
    errorNoText: "The file contains no text. It may be a scan.",
    errorTooLong: "The document is too long. Please split it into smaller files.",
    errorFileMissing: "The original file is no longer stored. Please upload it again.",
    errorProcessingFailed: "Processing failed several times. Please try again later.",
    retry: "Try again",
    page: "Page",
    selectFiles: "Select Files",
    dragDropHint: "PDF, Text, or Markdown files",
    clearAll: "Clear all",
    uploadFirstSource: "Upload First Source",
    uploadNewSource: "Upload New Source",
    addSource: "Add Source",
    addSourceModalTitle: "Add Source",
    // Knowledge
    knowledgeTitle: "Knowledge Base",
    noDocs: "No documents yet.",
    selectAll: "Select all",
    searchThisDocument: "Search in",
    noDocsHint: "Upload PDFs, text files, or markdown to build your knowledge base.",
    uploadedAt: "Uploaded",
    delete: "Delete",
    rename: "Rename",
    renaming: "Renaming...",
    renamePlaceholder: "Enter new filename...",
    indexed: "Indexed",
    // Chat
    chatTitle: "AI Assistant",
    chatHint: "Ask questions based on your workspace documents.",
    chatPlaceholder: "Ask a question from your documents...",
    send: "Send",
    typing: "Assistant is typing...",
    searchingDocuments: "Searching documents:",
    chatErrorSearch: "Document search is not working right now. Please try again.",
    chatErrorModel: "The AI model is not responding. Please try again.",
    chatErrorInternal: "Something went wrong. Please try again.",
    startQuestion: "Start by asking a question.",
    startQuestionHint: "Ask anything about your uploaded documents. The AI will synthesize answers from your knowledge base.",
    clearChat: "Clear",
    chatInputHint: "Press Enter to send · Shift+Enter for new line",
    suggestedQ1: "Summarize the key points",
    suggestedQ2: "What are the main topics?",
    suggestedQ3: "Explain the key concepts",
    chatSessionsTitle: "Chat Sessions",
    newChat: "New chat",
    loadingChatSessions: "Loading sessions...",
    noChatSessions: "No chats yet",
    renameChat: "Rename chat",
    deleteChat: "Delete chat",
    saveChatName: "Save chat name",
    // Workspace page
    sources: "Sources",
    chat: "Chat",
    allSources: "All Sources",
    filterPDFs: "PDFs",
    filterText: "Text",
    filterMarkdown: "Markdown",
    loadingKnowledge: "Loading knowledge...",
    // Nav
    navUpload: "Upload & Knowledge",
    navChat: "Chat",
    backToWorkspaces: "All workspaces",
    // Settings
    lang: "Language",
    theme: "Theme",
    light: "Light",
    dark: "Dark",
    en: "English",
    vi: "Vietnamese",
    settings: "Settings",
    help: "Help",
    // Footer
    aiSystemsActive: "AI Systems Active",
    privacy: "Privacy",
    documentation: "Documentation",
    // Tips
    tipSeparateWorkspaces: "Each workspace isolates its own documents and chat history. Create multiple for different projects.",
  },
  vi: {
    // App
    appTitle: "KnowledgeLLM",
    aiActive: "AI Đang hoạt động",
    searchPlaceholder: "Tìm kiếm notebook...",
    // Account
    login: "Đăng nhập",
    register: "Tạo tài khoản",
    logout: "Đăng xuất",
    password: "Mật khẩu",
    passwordHint: "Ít nhất 12 ký tự. Ghép vài từ ngẫu nhiên là đủ tốt.",
    noAccount: "Chưa có tài khoản?",
    haveAccount: "Đã có tài khoản?",
    wrongCredentials: "Email hoặc mật khẩu không đúng.",
    emailTaken: "Email này đã được đăng ký.",
    invalidRegistration: "Hãy kiểm tra lại email và mật khẩu.",
    serverUnavailable: "Máy chủ không phản hồi. Hãy thử lại.",
    // Workspace
    pickWorkspace: "Workspace của bạn",
    createWorkspace: "Tạo Workspace",
    workspaceName: "Tên workspace...",
    workspaceHint: "Mỗi workspace lưu bộ tài liệu và ngữ cảnh chat riêng.",
    enterWorkspace: "Vào",
    noWorkspace: "Chưa có workspace. Hãy tạo workspace để bắt đầu.",
    workspace: "Workspace",
    workspaceCreatedAt: "Tạo ngày",
    workspaceExistsAlert: "Bạn đã có workspace với tên này.",
    deleteWorkspace: "Xóa workspace",
    newWorkspace: "Workspace mới",
    yourWorkspaces: "Workspace của bạn",
    createFirstWorkspace: "Tạo workspace đầu tiên",
    enterNameHint: "Hoặc nhập tên để tạo workspace mới",
    enterNameFirst: "Nhập tên bên dưới để bắt đầu",
    supportedFormats: "Định dạng hỗ trợ",
    // Home hero
    heroTag: "Workspace mới",
    heroTitle1: "Biến dữ liệu của bạn thành",
    heroTitle2: "tri thức sâu sắc.",
    heroSubtitle: "Tải tài liệu lên để xây dựng kho tri thức. AI sẽ tổng hợp thông tin từ bộ sưu tập tài liệu riêng của bạn.",
    helpTooltip: "Cần trợ giúp để bắt đầu?",
    // Upload
    uploadTitle: "Tải tài liệu lên",
    acceptedTypes: "Định dạng hỗ trợ",
    upTo: "Tối đa",
    pagesPerPdf: "trang mỗi PDF",
    errorTooLarge: "File quá lớn. Giới hạn là",
    noFiles: "Chưa chọn file",
    upload: "Tải lên",
    uploading: "Đang tải...",
    statusUploading: "Đang tải lên",
    statusPending: "Đang chờ",
    statusProcessing: "Đang xử lý",
    statusDone: "Sẵn sàng",
    statusFailed: "Lỗi",
    errorUnreadable: "File bị hỏng hoặc không đúng loại như tên file.",
    errorEncrypted: "File PDF có mật khẩu bảo vệ.",
    errorNoText: "File không có chữ. Có thể đây là bản scan.",
    errorTooLong: "Tài liệu quá dài. Vui lòng chia thành các file nhỏ hơn.",
    errorFileMissing: "File gốc không còn được lưu. Vui lòng tải lên lại.",
    errorProcessingFailed: "Xử lý bị lỗi nhiều lần. Vui lòng thử lại sau.",
    retry: "Thử lại",
    page: "Trang",
    selectFiles: "Chọn tệp",
    dragDropHint: "PDF, văn bản hoặc Markdown",
    clearAll: "Xóa tất cả",
    uploadFirstSource: "Tải nguồn đầu tiên",
    uploadNewSource: "Tải nguồn mới",
    addSource: "Thêm nguồn",
    addSourceModalTitle: "Thêm nguồn tài liệu",
    // Knowledge
    knowledgeTitle: "Kho tri thức",
    noDocs: "Chưa có tài liệu nào.",
    selectAll: "Chọn tất cả",
    searchThisDocument: "Tìm trong",
    noDocsHint: "Tải lên PDF, văn bản hoặc Markdown để xây dựng kho tri thức.",
    uploadedAt: "Thời gian tải",
    delete: "Xóa",
    rename: "Đổi tên",
    renaming: "Đang đổi tên...",
    renamePlaceholder: "Nhập tên file mới...",
    indexed: "Đã lập chỉ mục",
    // Chat
    chatTitle: "Trợ lý AI",
    chatHint: "Đặt câu hỏi dựa trên tài liệu của workspace này.",
    chatPlaceholder: "Nhập câu hỏi từ tài liệu...",
    send: "Gửi",
    typing: "Trợ lý đang trả lời...",
    searchingDocuments: "Đang tìm trong tài liệu:",
    chatErrorSearch: "Hiện chưa tìm được trong tài liệu. Vui lòng thử lại.",
    chatErrorModel: "Mô hình AI chưa phản hồi. Vui lòng thử lại.",
    chatErrorInternal: "Đã có lỗi xảy ra. Vui lòng thử lại.",
    startQuestion: "Hãy bắt đầu bằng một câu hỏi.",
    startQuestionHint: "Đặt bất kỳ câu hỏi nào về tài liệu đã tải lên. AI sẽ tổng hợp câu trả lời từ kho tri thức.",
    clearChat: "Xóa",
    chatInputHint: "Nhấn Enter để gửi · Shift+Enter để xuống dòng",
    suggestedQ1: "Tóm tắt các điểm chính",
    suggestedQ2: "Các chủ đề chính là gì?",
    suggestedQ3: "Giải thích các khái niệm quan trọng",
    chatSessionsTitle: "Phiên chat",
    newChat: "Chat mới",
    loadingChatSessions: "Đang tải phiên chat...",
    noChatSessions: "Chưa có phiên chat",
    renameChat: "Đổi tên phiên chat",
    deleteChat: "Xóa phiên chat",
    saveChatName: "Lưu tên phiên chat",
    // Workspace page
    sources: "Nguồn tài liệu",
    chat: "Hỏi đáp",
    allSources: "Tất cả nguồn",
    filterPDFs: "PDFs",
    filterText: "Văn bản",
    filterMarkdown: "Markdown",
    loadingKnowledge: "Đang tải kho tri thức...",
    // Nav
    navUpload: "Tài liệu & Kho tri thức",
    navChat: "Hỏi đáp",
    backToWorkspaces: "Tất cả workspace",
    // Settings
    lang: "Ngôn ngữ",
    theme: "Giao diện",
    light: "Sáng",
    dark: "Tối",
    en: "Tiếng Anh",
    vi: "Tiếng Việt",
    settings: "Cài đặt",
    help: "Trợ giúp",
    // Usage
    usageTitle: "Token và chi phí AI",
    usageSubtitle: "Số token, chi phí thật và tốc độ của AI trong tất cả workspace của bạn.",
    usagePeriod: "Khoảng thời gian",
    usageLastDays: "ngày gần đây",
    usageExport: "Xuất báo cáo",
    usageTotalTokens: "Tổng số token",
    usageInput: "đầu vào",
    usageOutput: "đầu ra",
    usageCost: "Chi phí",
    usagePerRun: "trung bình mỗi lượt",
    usageCostHint: "Giá do OpenRouter báo về",
    usageRuns: "Lượt chạy AI",
    usageSuccess: "thành công",
    usageAcross: "Trong",
    usageLatency: "Thời gian trả lời trung bình",
    usageLatencyHint: "Từ lúc hỏi tới khi trả lời xong",
    usageFaster: "nhanh hơn kỳ trước",
    usageSlower: "chậm hơn kỳ trước",
    usageOverTime: "Token theo thời gian",
    usageOverTimeHint: "Token đầu vào và đầu ra mỗi ngày",
    usageByModel: "Theo công việc và model",
    usageByModelHint: "Tỷ lệ trên tổng số token",
    usageCurrentModel: "Model chat đang dùng",
    usageChat: "Trả lời câu hỏi",
    usageSearch: "Tìm trong tài liệu",
    usageIngest: "Xử lý tài liệu",
    usageRecent: "Các lượt chạy gần đây",
    usageRecentHint: "Câu hỏi đã trả lời và tài liệu đã xử lý",
    usageShowAll: "Xem tất cả",
    usageShowLess: "Thu gọn",
    usageEmpty: "Chưa có dữ liệu trong khoảng này.",
    usageTask: "Công việc",
    usageInputOutput: "Token vào / ra",
    usageDuration: "Thời gian chạy",
    usageStatus: "Trạng thái",
    usageTime: "Thời điểm",
    usageCompleted: "Hoàn thành",
    usageFailed: "Lỗi",
    usageDeleted: "(đã xóa)",
    // Footer
    aiSystemsActive: "AI Đang hoạt động",
    privacy: "Quyền riêng tư",
    documentation: "Tài liệu",
    // Tips
    tipSeparateWorkspaces: "Mỗi workspace lưu tài liệu và lịch sử chat riêng biệt. Tạo nhiều workspace cho các dự án khác nhau.",
  },
};

const UiContext = createContext<UiContextType | null>(null);

export function UiProvider({ children }: { children: React.ReactNode }) {
  const [language, setLanguage] = useState<Language>("vi");
  const [theme, setTheme] = useState<ThemeMode>("light");

  useEffect(() => {
    const savedLanguage = window.localStorage.getItem("ui-language") as Language | null;
    const savedTheme = window.localStorage.getItem("ui-theme") as ThemeMode | null;

    if (savedLanguage === "en" || savedLanguage === "vi") setLanguage(savedLanguage);
    if (savedTheme === "light" || savedTheme === "dark") setTheme(savedTheme);
  }, []);

  useEffect(() => {
    window.localStorage.setItem("ui-language", language);
  }, [language]);

  useEffect(() => {
    window.localStorage.setItem("ui-theme", theme);
    document.documentElement.classList.toggle("dark", theme === "dark");
  }, [theme]);

  const value = useMemo<UiContextType>(
    () => ({
      language,
      setLanguage,
      theme,
      setTheme,
      t: (key: string) => translations[language][key] ?? key,
    }),
    [language, theme],
  );

  return <UiContext.Provider value={value}>{children}</UiContext.Provider>;
}

export function useUi() {
  const context = useContext(UiContext);
  if (!context) throw new Error("useUi must be used inside UiProvider");
  return context;
}
