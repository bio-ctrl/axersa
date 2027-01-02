import { useCallback, useEffect, useMemo, useState, type FormEvent, type ReactNode } from "react";
import {
  Activity, ArrowUpRight, BrainCircuit, ChevronRight, FileText,
  Compass, LayoutDashboard, Link2, LogOut, Sparkles, Target, Waves
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Separator } from "@/components/ui/separator";
import { Textarea } from "@/components/ui/textarea";
import { Tabs, TabsContent } from "@/components/ui/tabs";
import { Alert } from "@/components/ui/alert";
import { ChartContainer } from "@/components/ui/chart";
import {
  Area, CartesianGrid, Line, LineChart, Tooltip as RechartsTooltip, XAxis, YAxis
} from "recharts";

type Subject = {
  subject_id: string;
  observed_state?: string;
  updated_at?: string;
  glucose?: {
    latest_mg_dl?: number | null;
    source?: string | null;
    samples_2h?: number | null;
    slope_mg_dl_min?: number | null;
    variability_cv_percent?: number | null;
  };
  wearable?: {
    hrv_ms?: number | null;
    source?: string | null;
    heart_rate_bpm?: number | null;
    sleep_minutes?: number | null;
    strain_score?: number | null;
  };
};
type TimelinePoint = { timestamp: string; value: number; source?: string };
type Timeline = { glucose: TimelinePoint[]; hrv: TimelinePoint[]; projection?: { glucose_mg_dl: number }[] };
type Provider = { id: string; name: string; type: string; configured: boolean; connected: boolean; access_note: string };
type AmbientEvent = { event_id: string; category?: string; summary?: string; raw_text?: string; timestamp: string; needs_review?: boolean };
type Score = { overall_score?: number; status_label?: string; status_color?: string; components?: Record<string, number>; score_basis?: string };
type CompanionRuntime = { connected: boolean; model?: string | null; runtime?: string; detail?: string };
type Section = "overview" | "mission" | "signals" | "axi" | "connections" | "journal";

const navItems: { value: Section; label: string; icon: typeof LayoutDashboard }[] = [
  { value: "overview", label: "Overview", icon: LayoutDashboard },
  { value: "mission", label: "Our mission", icon: Compass },
  { value: "signals", label: "Signal history", icon: Waves },
  { value: "axi", label: "Axi", icon: BrainCircuit },
  { value: "connections", label: "Connections", icon: Link2 },
  { value: "journal", label: "Journal", icon: FileText }
];

function cookieValue(name: string) {
  const row = document.cookie.split("; ").find((part) => part.startsWith(name + "="));
  return row ? decodeURIComponent(row.slice(name.length + 1)) : null;
}
async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers || {});
  const method = String(init.method || "GET").toUpperCase();
  if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
    const csrf = cookieValue("axersa_csrf");
    if (csrf) headers.set("X-CSRF-Token", csrf);
  }
  const response = await fetch(path, { ...init, headers, credentials: "same-origin" });
  if (!response.ok) {
    let message = response.statusText || "Request failed";
    try {
      const body = await response.json() as { detail?: string | { msg?: string }[] };
      if (typeof body.detail === "string") message = body.detail;
      else if (Array.isArray(body.detail)) message = body.detail.map((item) => item.msg || "Invalid input").join("; ");
    } catch { /* Preserve the HTTP status text. */ }
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}
function fmt(value: unknown, digits = 0) {
  if (value === null || value === undefined || value === "" || !Number.isFinite(Number(value))) return "—";
  return Number(value).toFixed(digits);
}
function when(value?: string) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString([], { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
}
function ageLabel(value?: string) {
  if (!value) return "TIME NOT AVAILABLE";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "TIME NOT AVAILABLE";
  const minutes = Math.max(0, Math.floor((Date.now() - date.getTime()) / 60000));
  if (minutes < 1) return "JUST NOW";
  if (minutes < 60) return `${minutes}M AGO`;
  if (minutes < 1440) return `${Math.floor(minutes / 60)}H AGO`;
  return `${Math.floor(minutes / 1440)}D AGO`;
}
function sourceLabel(value?: string | null) {
  return value ? value.replaceAll("_", " ").toUpperCase() : "SOURCE UNAVAILABLE";
}
function displayState(value?: string) {
  return (value || "AWAITING INPUT").replaceAll("_", " ").toLowerCase().replace(/\b\w/g, (letter: string) => letter.toUpperCase());
}
function cx(...values: (string | undefined | false)[]) {
  return values.filter(Boolean).join(" ");
}

function SignalTooltip({ active, payload, unit, digits = 0 }: {
  active?: boolean;
  payload?: Array<{ value?: unknown; payload?: { timestamp?: string; source?: string } }>;
  unit: string;
  digits?: number;
}) {
  if (!active || !payload?.length) return null;
  const point = payload[0].payload;
  return (
    <div className="ax-chart-tooltip">
      <span className="ax-chart-tooltip-time">{when(point?.timestamp)}</span>
      <strong className="tabular-nums">{fmt(payload[0].value, digits)} {unit}</strong>
      <span className="ax-chart-tooltip-source">{sourceLabel(point?.source)}</span>
    </div>
  );
}

function PageTitle({ eyebrow, title, description, action }: { eyebrow: string; title: ReactNode; description: string; action?: ReactNode }) {
  return (
    <div className="ax-page-title">
      <div className="min-w-0">
        <p className="mb-2 text-[10px] font-semibold uppercase tracking-[0.16em] text-primary">{eyebrow}</p>
        <h1 className="font-display text-3xl font-semibold tracking-tight text-foreground sm:text-[2.15rem]">{title}</h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-muted-foreground">{description}</p>
      </div>
      {action}
    </div>
  );
}
function TrendChart({ timeline }: { timeline: Timeline }) {
  const chartData = useMemo(() => (timeline.glucose || []).map((point) => ({
    timeMs: new Date(point.timestamp).getTime(),
    timestamp: point.timestamp,
    glucose: Number(point.value),
    source: point.source || "unknown"
  })).filter((point) => Number.isFinite(point.glucose) && Number.isFinite(point.timeMs)), [timeline.glucose]);

  return (
    <div className="ax-chart-frame">
      {chartData.length ? (
        <ChartContainer
          id="glucose-history"
          config={{ glucose: { label: "Glucose", color: "hsl(var(--chart-1))" } }}
          className="h-64 w-full !aspect-auto"
        >
          <LineChart data={chartData} margin={{ top: 12, right: 14, left: -16, bottom: 0 }} accessibilityLayer>
            <defs>
              <linearGradient id="glucose-area-fill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="hsl(var(--chart-1))" stopOpacity={0.22} />
                <stop offset="95%" stopColor="hsl(var(--chart-1))" stopOpacity={0.01} />
              </linearGradient>
            </defs>
            <CartesianGrid vertical={false} strokeDasharray="4 6" />
            <XAxis
              dataKey="timeMs"
              type="number"
              scale="time"
              domain={["dataMin", "dataMax"]}
              tickFormatter={(value: number) => new Date(value).toLocaleString([], { month: "short", day: "numeric", hour: "numeric" })}
              tickLine={false}
              axisLine={false}
              tickMargin={12}
              minTickGap={42}
            />
            <YAxis tickLine={false} axisLine={false} tickMargin={10} width={46} domain={["auto", "auto"]} />
            <RechartsTooltip
              cursor={{ stroke: "hsl(var(--border))", strokeDasharray: "4 4" }}
              content={<SignalTooltip unit="mg/dL" />}
            />
            <Area dataKey="glucose" type="linear" stroke="none" fill="url(#glucose-area-fill)" connectNulls={false} />
            <Line dataKey="glucose" type="linear" stroke="var(--color-glucose)" strokeWidth={2.6} dot={false} connectNulls={false} activeDot={{ r: 5, strokeWidth: 2, stroke: "hsl(var(--background))" }} />
          </LineChart>
        </ChartContainer>
      ) : (
        <div className="ax-chart-empty">
          <Activity className="size-5 text-muted-foreground/70" />
          <p className="text-sm font-medium text-foreground">No historical samples yet</p>
          <p className="max-w-xs text-xs text-muted-foreground">Connect an authorized source or start the labeled demo stream to populate this chart.</p>
        </div>
      )}
    </div>
  );
}

function WearableTrendChart({ timeline }: { timeline: Timeline }) {
  const chartData = useMemo(() => (timeline.hrv || []).map((point) => ({
    timeMs: new Date(point.timestamp).getTime(),
    timestamp: point.timestamp,
    hrv: Number(point.value),
    source: point.source || "unknown"
  })).filter((point) => Number.isFinite(point.hrv) && Number.isFinite(point.timeMs)), [timeline.hrv]);

  return chartData.length ? (
    <ChartContainer id="hrv-history" config={{ hrv: { label: "HRV", color: "hsl(var(--chart-4))" } }} className="h-56 w-full !aspect-auto">
      <LineChart data={chartData} margin={{ top: 12, right: 14, left: -16, bottom: 0 }} accessibilityLayer>
        <CartesianGrid vertical={false} strokeDasharray="4 6" />
        <XAxis
          dataKey="timeMs"
          type="number"
          scale="time"
          domain={["dataMin", "dataMax"]}
          tickFormatter={(value: number) => new Date(value).toLocaleString([], { month: "short", day: "numeric", hour: "numeric" })}
          tickLine={false}
          axisLine={false}
          tickMargin={12}
          minTickGap={42}
        />
        <YAxis tickLine={false} axisLine={false} tickMargin={10} width={46} domain={["auto", "auto"]} />
        <RechartsTooltip cursor={{ stroke: "hsl(var(--border))", strokeDasharray: "4 4" }} content={<SignalTooltip unit="ms" digits={1} />} />
        <Line dataKey="hrv" type="linear" stroke="var(--color-hrv)" strokeWidth={2.4} dot={false} connectNulls={false} activeDot={{ r: 5, strokeWidth: 2, stroke: "hsl(var(--background))" }} />
      </LineChart>
    </ChartContainer>
  ) : (
    <div className="ax-chart-empty ax-chart-empty-short">
      <Waves className="size-5 text-muted-foreground/70" />
      <p className="text-sm font-medium text-foreground">No HRV history available</p>
      <p className="max-w-xs text-xs text-muted-foreground">This panel appears when timestamped wearable observations are present.</p>
    </div>
  );
}

export function App() {
  const [section, setSection] = useState<Section>("overview");
  const [snapshot, setSnapshot] = useState<{ subjects: Subject[] }>({ subjects: [] });
  const [selected, setSelected] = useState<string | null>(null);
  const [subjectDraft, setSubjectDraft] = useState("");
  const [timeline, setTimeline] = useState<Timeline>({ glucose: [], hrv: [] });
  const [providers, setProviders] = useState<Provider[]>([]);
  const [ambientEvents, setAmbientEvents] = useState<AmbientEvent[]>([]);
  const [score, setScore] = useState<Score | null>(null);
  const [explanation, setExplanation] = useState<{ drivers?: string[]; trajectory?: { note?: string; method?: string } } | null>(null);
  const [runtime, setRuntime] = useState<CompanionRuntime>({ connected: false, detail: "Checking local model status." });
  const [authEnabled, setAuthEnabled] = useState(false);
  const [loginOpen, setLoginOpen] = useState(false);
  const [loginPassword, setLoginPassword] = useState("");
  const [loginError, setLoginError] = useState("");
  const [revision, setRevision] = useState(0);
  const [busy, setBusy] = useState("");
  const [notice, setNotice] = useState("");
  const [chatInput, setChatInput] = useState("");
  const [chatBusy, setChatBusy] = useState(false);
  const [chatMessages, setChatMessages] = useState<{ role: "assistant" | "user"; content: string }[]>([
    { role: "assistant", content: "I can help you review the sources, timestamps, units, and descriptive summaries in this record. I do not make clinical or treatment decisions." }
  ]);
  const [journalNote, setJournalNote] = useState("");
  const [journalConsent, setJournalConsent] = useState(false);
  const [externalConsent, setExternalConsent] = useState(false);

  const refreshAll = useCallback(async () => {
    const nextSnapshot = await api<{ subjects: Subject[] }>("/api/state");
    setSnapshot(nextSnapshot);
    setSelected((current) => current && nextSnapshot.subjects?.some((item) => item.subject_id === current)
      ? current : (nextSnapshot.subjects?.[0]?.subject_id || current));
    setRevision((value) => value + 1);
  }, []);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const connectedProvider = params.get("provider_connected");
    const callbackSubject = params.get("subject_id");
    const providerError = params.get("provider_error");

    if (connectedProvider && callbackSubject) {
      setSelected(callbackSubject);
      setSubjectDraft(callbackSubject);
      const providerName = connectedProvider === "dexcom" ? "Dexcom" : connectedProvider === "oura" ? "Oura" : "Provider";
      setNotice(`${providerName} authorization completed. Review the connection status, then choose Sync recent data to import observations.`);
    } else if (providerError === "authorization_denied") {
      setNotice("Provider authorization was not completed. No new connection was added.");
    }

    if (connectedProvider || callbackSubject || providerError) {
      window.history.replaceState({}, document.title, window.location.pathname);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    async function start() {
      try {
        const auth = await api<{ auth_enabled: boolean }>("/api/auth/status");
        if (cancelled) return;
        setAuthEnabled(auth.auth_enabled);
        if (auth.auth_enabled) {
          const response = await fetch("/api/auth/me", { credentials: "same-origin" });
          if (!response.ok) {
            setLoginOpen(true);
            return;
          }
        }
        const localRuntime = await api<CompanionRuntime>("/api/companion/status");
        if (cancelled) return;
        setRuntime(localRuntime);
        await refreshAll();
      } catch (error) {
        if (!cancelled) {
          setNotice(error instanceof Error ? error.message : "Axersa could not load its initial state.");
        }
      }
    }
    void start();
    return () => { cancelled = true; };
  }, [refreshAll]);

  useEffect(() => {
    if (!selected) {
      setTimeline({ glucose: [], hrv: [] });
      setProviders([]);
      setAmbientEvents([]);
      setScore(null);
      setExplanation(null);
      return;
    }
    let active = true;
    const query = "?subject_id=" + encodeURIComponent(selected);
    void Promise.all([
      api<Timeline>("/api/timeline" + query),
      api<{ providers: Provider[] }>("/api/providers/config" + query),
      api<{ events: AmbientEvent[] }>("/api/ambient/events" + query + "&limit=12"),
      api<Score>("/api/metabolic/score" + query),
      api<{ drivers?: string[]; trajectory?: { note?: string; method?: string } }>("/api/metabolic/explanation" + query)
    ]).then(([nextTimeline, nextProviders, nextEvents, nextScore, nextExplanation]) => {
      if (!active) return;
      setTimeline(nextTimeline);
      setProviders(nextProviders.providers || []);
      setAmbientEvents(nextEvents.events || []);
      setScore(nextScore);
      setExplanation(nextExplanation);
    }).catch((error) => {
      if (active) setNotice(error instanceof Error ? error.message : "Some subject details could not be loaded.");
    });
    return () => { active = false; };
  }, [selected, revision]);

  useEffect(() => {
    let socket: WebSocket | null = null;
    let retryTimer = 0;
    let attempts = 0;
    let closed = false;
    const connect = () => {
      if (closed) return;
      const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
      socket = new WebSocket(`${protocol}//${window.location.host}/ws/live`);
      socket.onopen = () => { attempts = 0; };
      socket.onmessage = () => { void refreshAll().catch(() => undefined); };
      socket.onclose = () => {
        if (closed) return;
        const delay = Math.min(8000, 1200 * (2 ** attempts));
        attempts += 1;
        retryTimer = window.setTimeout(connect, delay);
      };
      socket.onerror = () => socket?.close();
    };
    connect();
    return () => {
      closed = true;
      window.clearTimeout(retryTimer);
      socket?.close();
    };
  }, [refreshAll]);

  const current = useMemo(
    () => snapshot.subjects?.find((item) => item.subject_id === selected) || null,
    [snapshot.subjects, selected]
  );
  const glucose = current?.glucose || {};
  const wearable = current?.wearable || {};
  const latestGlucosePoint = timeline.glucose[timeline.glucose.length - 1];
  const latestHrvPoint = timeline.hrv[timeline.hrv.length - 1];

  async function login() {
    setLoginError("");
    setBusy("login");
    try {
      await api("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ password: loginPassword })
      });
      setLoginOpen(false);
      setLoginPassword("");
      const localRuntime = await api<CompanionRuntime>("/api/companion/status");
      setRuntime(localRuntime);
      await refreshAll();
    } catch (error) {
      setLoginError(error instanceof Error ? error.message : "Sign-in failed.");
    } finally { setBusy(""); }
  }
  async function logout() {
    setBusy("logout");
    try {
      await api("/api/auth/logout", { method: "POST" });
      setLoginPassword("");
      setLoginError("");
      setLoginOpen(true);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Sign out failed.");
    } finally { setBusy(""); }
  }
  async function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const message = chatInput.trim();
    if (!message || !selected || !runtime.connected || chatBusy) return;
    setChatInput("");
    setChatMessages((items) => [...items, { role: "user", content: message }]);
    setChatBusy(true);
    try {
      const response = await api<{ answer: string; runtime?: string }>("/api/companion/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ subject_id: selected, message })
      });
      setChatMessages((items) => [...items, { role: "assistant", content: response.answer }]);
    } catch (error) {
      const messageText = error instanceof Error ? error.message : "Axi could not complete that request.";
      setChatMessages((items) => [...items, { role: "assistant", content: messageText + " No hosted-model fallback is used; the local model must be connected to enable inference." }]);
    } finally { setChatBusy(false); }
  }
  async function saveJournal(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected || !journalNote.trim() || !journalConsent) return;
    setBusy("journal");
    setNotice("");
    try {
      await api("/api/ambient/events", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          event_id: crypto.randomUUID(),
          subject_id: selected,
          timestamp: new Date().toISOString(),
          raw_text: journalNote.trim(),
          consent_confirmed: journalConsent,
          allow_external_processing: externalConsent
        })
      });
      setJournalNote("");
      setJournalConsent(false);
      setExternalConsent(false);
      await refreshAll();
      setNotice("Note saved to this Axersa instance.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "The note could not be saved.");
    } finally { setBusy(""); }
  }
  async function syncProvider(provider: Provider) {
    if (!selected) return;
    setBusy(provider.id);
    setNotice("");
    const end = new Date();
    const start = new Date(end.getTime() - 6 * 86400000);
    const date = (value: Date) => value.toISOString().slice(0, 10);
    try {
      const result = await api<{
        accepted?: number;
        skipped?: number;
        accepted_daily_summaries?: number;
        availability_note?: string;
      }>(`/api/providers/${encodeURIComponent(provider.id)}/sync?subject_id=${encodeURIComponent(selected)}&start_date=${date(start)}&end_date=${date(end)}`, { method: "POST" });
      await refreshAll();
      const accepted = result.accepted ?? result.accepted_daily_summaries;
      const skipped = result.skipped;
      const counts = accepted === undefined
        ? "sync completed"
        : `${accepted} accepted${skipped === undefined ? "" : `, ${skipped} skipped`}`;
      const freshness = result.availability_note ? ` ${result.availability_note}` : "";
      setNotice(`${provider.name}: ${counts}.${freshness}`);
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Provider sync failed.");
    } finally { setBusy(""); }
  }
  async function disconnectProvider(provider: Provider) {
    if (!selected || !window.confirm(`Remove Axersa's stored ${provider.name} connection tokens for this subject?`)) return;
    setBusy(provider.id);
    try {
      await api(`/api/providers/${encodeURIComponent(provider.id)}?subject_id=${encodeURIComponent(selected)}`, { method: "DELETE" });
      await refreshAll();
      setNotice(provider.name + " was disconnected from this Axersa subject.");
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Disconnect failed.");
    } finally { setBusy(""); }
  }
  function useSubject() {
    const value = subjectDraft.trim();
    if (value.length >= 2) {
      setSelected(value);
      setSnapshot((data) => data.subjects.some((item) => item.subject_id === value) ? data : { subjects: [...data.subjects, { subject_id: value }] });
    }
  }

  return (
    <div className="min-h-screen bg-background text-foreground">
      <div className="ax-app-shell">
        <aside className="ax-sidebar">
          <button type="button" className="ax-brand" onClick={() => setSection("overview")} aria-label="Axersa overview">
            <span className="ax-brand-mark">A<span>.</span></span>
            <span className="ax-brand-copy"><strong>AXERSA</strong><small>DIABETES SIGNAL INTELLIGENCE</small></span>
          </button>

          <div className="ax-sidebar-divider" />
          <div className="ax-sidebar-section">
            <p className="ax-sidebar-label">WORKSPACE</p>
            <nav className="ax-nav" aria-label="Main navigation">
              {navItems.map(({ value, label, icon: Icon }) => (
                <button
                  key={value}
                  type="button"
                  className={cx("ax-nav-item", section === value && "is-active")}
                  aria-current={section === value ? "page" : undefined}
                  onClick={() => setSection(value)}
                >
                  <Icon aria-hidden="true" />
                  <span>{value === "mission" ? "Product vision" : value === "signals" ? "Signal history" : value === "connections" ? "Data sources" : value === "journal" ? "Personal context" : label}</span>
                  {section === value && <span className="ax-nav-indicator" aria-hidden="true" />}
                </button>
              ))}
            </nav>
          </div>

          <div className="ax-sidebar-spacer" />
          <div className="ax-sidebar-runtime">
            <div className="ax-sidebar-runtime-head">
              <span className={cx("ax-runtime-dot", runtime.connected && "is-online")} />
              <span>{runtime.connected ? "LOCAL MODEL READY" : "LOCAL MODEL OFFLINE"}</span>
            </div>
            <p>{runtime.connected ? (runtime.model || runtime.runtime || "Loopback inference connected") : "Waiting for a supported loopback inference runtime."}</p>
            <small>NO HOSTED FALLBACK</small>
          </div>
          <div className="ax-sidebar-footnote">
            <span>AXERSA / 01</span>
            <span>INFORMATIONAL PROTOTYPE</span>
          </div>
        </aside>

        <section className="ax-workspace">
          <header className="ax-topbar">
            <div className="ax-topbar-leading">
              <span className="ax-topbar-kicker">PERSONAL SIGNAL WORKSPACE</span>
              <span className="ax-topbar-current">{navItems.find((item) => item.value === section)?.label || "Overview"}</span>
            </div>
            <div className="ax-topbar-actions">
              <div className={cx("ax-topbar-status", runtime.connected && "is-connected")}>
                <span className={cx("ax-runtime-dot", runtime.connected && "is-online")} />
                <span>{runtime.connected ? (runtime.model || "LOCAL MODEL CONNECTED") : "LOCAL MODEL OFFLINE"}</span>
              </div>
              <div className="ax-topbar-pill">
                <Link2 aria-hidden="true" />
                <span>{providers.filter((provider) => provider.connected).length} SOURCES CONNECTED</span>
              </div>
              {authEnabled && <Button size="sm" variant="ghost" className="ax-topbar-signout" onClick={() => void logout()} disabled={busy !== ""}><LogOut className="size-3.5" /> Sign out</Button>}
            </div>
          </header>
          <main className="ax-main">
            <Tabs value={section} onValueChange={(value) => setSection(value as Section)} className="w-full">
              <TabsContent value="overview">
                <div className="ax-overview-layout">
                  <div className="ax-data-canvas">
                    <PageTitle
                      eyebrow="AXERSA / PERSONAL SIGNAL RECORD"
                      title={<>Your data,<br /><span className="font-normal">connected.</span></>}
                      description="A clearer view across the signals and personal context you choose to bring together."
                      action={<span className="quiet-meta">{providers.filter((provider) => provider.connected).length} connected sources</span>}
                    />
                    {notice && <Alert variant="info" className="mb-5">{notice}</Alert>}
                    {!current && (
                      <div className="record-empty">
                        <p className="record-empty-title">No subject selected</p>
                        <p className="record-empty-copy">Choose a subject in Data sources to view its observations. No sample measurements are shown here.</p>
                        <Button variant="outline" size="sm" onClick={() => setSection("connections")}>Open data sources <ChevronRight className="size-3.5" /></Button>
                      </div>
                    )}
                    {current && (
                      <div className="signal-record">
                        <section className="signal-primary" aria-labelledby="primary-signal-title">
                          <div className="signal-primary-header">
                            <div>
                              <p className="signal-eyebrow">PRIMARY STREAM / CONTINUOUS</p>
                              <h2 id="primary-signal-title" className="signal-primary-name">Glucose</h2>
                            </div>
                            <div className="provenance-tag">
                              <span>{sourceLabel(latestGlucosePoint?.source || glucose.source)}</span>
                              <span aria-hidden="true">·</span>
                              <span>{ageLabel(latestGlucosePoint?.timestamp)}</span>
                            </div>
                          </div>
                          <div className="signal-reading-row">
                            <div className="signal-reading">
                              <span className="signal-reading-value tabular-nums">{fmt(glucose.latest_mg_dl)}</span>
                              <span className="signal-reading-unit">mg/dL</span>
                            </div>
                            <div className="signal-reading-time">
                              <span className="signal-eyebrow">LATEST OBSERVATION</span>
                              <time className="tabular-nums">{latestGlucosePoint ? when(latestGlucosePoint.timestamp) : "Timestamp unavailable"}</time>
                            </div>
                          </div>
                          <div className="ax-chart-meta">
                            <span>{timeline.glucose.length.toLocaleString()} recorded samples</span>
                            <span>Timestamp-aligned · source-attributed</span>
                          </div>
                          <TrendChart timeline={timeline} />
                          <p className="signal-footnote">Recorded observations only. No target band, diagnosis, or treatment interpretation is applied to this chart.</p>
                        </section>

                        <section className="signal-support" aria-label="Other recorded signals">
                          <div className="signal-support-heading">
                            <p className="signal-eyebrow">ADDITIONAL STREAMS</p>
                            <p className="quiet-meta">Snapshot updated {when(current.updated_at)}</p>
                          </div>
                          <div className="signal-support-row">
                            <div className="signal-support-item">
                              <span className="signal-support-label">Heart rate variability</span>
                              <span className="signal-support-value tabular-nums">{fmt(wearable.hrv_ms, 1)} <small>ms</small></span>
                              <span className="signal-support-source">{sourceLabel(latestHrvPoint?.source || wearable.source)} · {ageLabel(latestHrvPoint?.timestamp)}</span>
                            </div>
                            <div className="signal-support-item">
                              <span className="signal-support-label">Heart rate</span>
                              <span className="signal-support-value tabular-nums">{fmt(wearable.heart_rate_bpm)} <small>bpm</small></span>
                              <span className="signal-support-source">{sourceLabel(wearable.source)} · SNAPSHOT {ageLabel(current.updated_at)}</span>
                            </div>
                            <div className="signal-support-item">
                              <span className="signal-support-label">Sleep duration</span>
                              <span className="signal-support-value tabular-nums">{fmt(wearable.sleep_minutes)} <small>min</small></span>
                              <span className="signal-support-source">{sourceLabel(wearable.source)} · SNAPSHOT {ageLabel(current.updated_at)}</span>
                            </div>
                          </div>
                        </section>

                        <section className="axi-inline-context" aria-labelledby="axi-context-title">
                          <div className="axi-inline-header">
                            <div>
                              <p className="signal-eyebrow">DETERMINISTIC EXPLANATION</p>
                              <h2 id="axi-context-title">Record details</h2>
                            </div>
                            <span className="runtime-status">RULE-BASED · NOT CLINICAL</span>
                          </div>
                          {(explanation?.drivers || []).length
                            ? <ul className="axi-driver-list">{explanation?.drivers?.slice(0, 3).map((driver, index) => <li key={index}>{driver}</li>)}</ul>
                            : <p className="axi-inline-summary">No rule-based explanatory details are available for this record yet.</p>}
                          {explanation?.trajectory?.note && <p className="signal-footnote">{explanation.trajectory.note}</p>}
                        </section>

                        <section className="context-timeline">
                          <div className="context-timeline-heading">
                            <div><p className="signal-eyebrow">PERSONAL CONTEXT</p><h2>Recent notes</h2></div>
                            <Button variant="ghost" size="sm" onClick={() => setSection("journal")}>Open context <ArrowUpRight className="size-3.5" /></Button>
                          </div>
                          {ambientEvents.slice(0, 3).length ? (
                            <ol className="context-list">
                              {ambientEvents.slice(0, 3).map((event) => (
                                <li key={event.event_id} className="context-list-item">
                                  <time className="context-list-time tabular-nums">{when(event.timestamp)}</time>
                                  <div className="context-list-body">
                                    <span className="context-list-category">{event.category || "Context"}</span>
                                    <p>{event.summary || event.raw_text}</p>
                                    {event.needs_review && <span className="context-review">Review requested</span>}
                                  </div>
                                </li>
                              ))}
                            </ol>
                          ) : <p className="quiet-meta py-4">No context notes are recorded for this subject.</p>}
                        </section>

                        <div className="record-integrity-line">
                          <span>DATA COVERAGE</span>
                          <strong className="tabular-nums">{score?.overall_score == null ? "—" : `${score.overall_score}/100`}</strong>
                          <span>Completeness index only · not a health score</span>
                          <span className="record-integrity-separator">·</span>
                          <span>Record updated {when(current.updated_at)}</span>
                        </div>
                      </div>
                    )}
                  </div>

                  <aside className="ax-axi-rail" aria-label="Axi record companion">
                    <div className="ax-axi-rail-head">
                      <div className="ax-axi-identity">
                        <span className="ax-axi-avatar">A<span>.</span></span>
                        <div>
                          <span className="ax-axi-kicker">AXERSA COMPANION</span>
                          <h2>Axi</h2>
                        </div>
                      </div>
                      <span className={cx("ax-axi-state", runtime.connected && "is-connected")}>
                        <span className="ax-runtime-dot" />
                        {runtime.connected ? "LOCAL" : "OFFLINE"}
                      </span>
                    </div>
                    <div className="ax-axi-runtime">
                      <span className="ax-axi-runtime-label">INFERENCE ROUTE</span>
                      <strong>{runtime.connected ? (runtime.model || runtime.runtime || "LOCAL MODEL CONNECTED") : "No local model detected"}</strong>
                      <small>{runtime.connected ? "Loopback runtime · no hosted fallback" : "A supported loopback model is required to start a session."}</small>
                    </div>
                    <div className="ax-axi-record-context">
                      <span className="ax-axi-runtime-label">CURRENT RECORD</span>
                      <strong className="tabular-nums">{selected || "No subject selected"}</strong>
                      <div className="ax-axi-source-list">
                        <span className="ax-source-chip"><i /> GLUCOSE · {sourceLabel(latestGlucosePoint?.source || glucose.source)}</span>
                        <span className="ax-source-chip"><i /> HRV · {sourceLabel(latestHrvPoint?.source || wearable.source)}</span>
                      </div>
                    </div>
                    <div className="ax-axi-transcript" aria-live="polite">
                      <span className="ax-axi-runtime-label">SESSION / NOT STORED</span>
                      {chatMessages.map((item, index) => (
                        <div key={index} className={cx("ax-axi-message", item.role === "user" && "is-user")}>
                          <span>{item.role === "assistant" ? "AXI" : "YOU"}</span>
                          <p>{item.content}</p>
                        </div>
                      ))}
                      {chatBusy && <div className="ax-axi-thinking"><span /> Axi is preparing a response</div>}
                    </div>
                    <div className="ax-axi-suggestions">
                      <span className="ax-axi-runtime-label">EXPLORE THIS RECORD</span>
                      <button type="button" disabled={!runtime.connected || !selected || chatBusy} onClick={() => setChatInput("Summarize the sources and timestamps in this record.")}>Summarize sources <ArrowUpRight /></button>
                      <button type="button" disabled={!runtime.connected || !selected || chatBusy} onClick={() => setChatInput("Which fields are missing or incomplete in this record?")}>Find missing fields <ArrowUpRight /></button>
                    </div>
                    <form onSubmit={(event) => void sendMessage(event)} className="ax-axi-compose">
                      <Input value={chatInput} onChange={(event) => setChatInput(event.target.value)} maxLength={2000} placeholder={runtime.connected ? "Ask Axi about this record…" : "Local model offline"} disabled={!selected || !runtime.connected || chatBusy} />
                      <Button type="submit" variant="default" disabled={!selected || !runtime.connected || !chatInput.trim() || chatBusy}>Send</Button>
                    </form>
                    <p className="ax-axi-disclaimer">Axi organizes record information. It does not provide diagnosis or treatment decisions.</p>
                  </aside>
                </div>
              </TabsContent>

              <TabsContent value="mission">
                <PageTitle
                  eyebrow="WHY AXERSA EXISTS"
                  title={<>More context.<br /><span className="text-primary">Less fragmentation.</span></>}
                  description="Our mission, the product thesis behind it, and the evidence we must earn before making bigger promises."
                />
                <div className="grid gap-4 xl:grid-cols-[minmax(0,1.25fr)_minmax(300px,0.75fr)]">
                  <Card>
                    <CardHeader>
                      <CardTitle className="flex items-center gap-2"><Target className="size-5 text-primary" /> Our mission</CardTitle>
                      <CardDescription>What Axersa exists to do</CardDescription>
                    </CardHeader>
                    <CardContent className="space-y-4">
                      <p className="text-lg font-medium leading-8 tracking-tight">
                        Make fragmented metabolic-health data easier to understand by bringing a person's authorized glucose observations, wearable signals, and self-chosen daily context into one coherent, source-attributed picture.
                      </p>
                      <Separator />
                      <div>
                        <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">Our long-term vision</p>
                        <p className="mt-2 text-sm leading-6 text-muted-foreground">
                          Become a trusted, hardware-agnostic context layer that gives people control of their information, makes every observation traceable, and helps them share better-organized context with the care teams they choose.
                        </p>
                      </div>
                    </CardContent>
                  </Card>
                  <Card>
                    <CardHeader>
                      <CardTitle className="flex items-center gap-2"><Sparkles className="size-5 text-primary" /> Why this could work</CardTitle>
                      <CardDescription>Our strategic thesis—not a proven outcome</CardDescription>
                    </CardHeader>
                    <CardContent>
                      <div className="space-y-4">
                        <div>
                          <p className="text-sm font-medium">Build on devices people already use</p>
                          <p className="mt-1 text-xs leading-5 text-muted-foreground">Axersa does not need to invent another sensor. It can connect authorized sources and make their observations work together.</p>
                        </div>
                        <div>
                          <p className="text-sm font-medium">Put context beside measurements</p>
                          <p className="mt-1 text-xs leading-5 text-muted-foreground">Glucose, sleep, activity, and a person's own notes are more useful to review together than across disconnected apps—if users find the combined view clear and relevant.</p>
                        </div>
                        <div>
                          <p className="text-sm font-medium">Make trust part of the product</p>
                          <p className="mt-1 text-xs leading-5 text-muted-foreground">Source attribution, consent, explainable calculations, privacy controls, and auditability can distinguish a useful platform from another opaque score.</p>
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                </div>

                <div className="mt-4 grid gap-4 lg:grid-cols-2">
                  <Card>
                    <CardHeader><CardTitle>How Axersa works</CardTitle><CardDescription>The product loop we are building</CardDescription></CardHeader>
                    <CardContent className="space-y-3">
                      {[
                        ["01", "Connect", "A person chooses and authorizes a supported data source."],
                        ["02", "Organize", "Axersa normalizes measurements, timestamps, units, and source provenance."],
                        ["03", "Add context", "A person can add optional notes and decide whether external processing is allowed."],
                        ["04", "Explain", "Transparent summaries show what was recorded, what is missing, and which inputs support an observation."],
                        ["05", "Share with control", "The person can use organized information in conversations with the care team they choose."]
                      ].map(([number, title, detail]) => (
                        <div key={number} className="flex gap-3">
                          <span className="grid size-8 shrink-0 place-items-center rounded-lg bg-muted font-mono text-[11px] text-muted-foreground">{number}</span>
                          <div><p className="text-sm font-medium">{title}</p><p className="mt-0.5 text-xs leading-5 text-muted-foreground">{detail}</p></div>
                        </div>
                      ))}
                    </CardContent>
                  </Card>
                  <Card>
                    <CardHeader><CardTitle>Our goals</CardTitle><CardDescription>Ambitious direction, measurable execution</CardDescription></CardHeader>
                    <CardContent className="space-y-4">
                      <div>
                        <Badge variant="success">Now</Badge>
                        <p className="mt-2 text-sm font-medium">Make the core experience dependable</p>
                        <p className="mt-1 text-xs leading-5 text-muted-foreground">Verify ingestion, data freshness, source attribution, consent, error handling, and the complete dashboard workflow using authorized test connections and clearly labeled synthetic data.</p>
                      </div>
                      <div>
                        <Badge variant="outline">Next</Badge>
                        <p className="mt-2 text-sm font-medium">Prove that people value it</p>
                        <p className="mt-1 text-xs leading-5 text-muted-foreground">Run responsible usability research, validate live provider connections, learn which summaries people understand and return to, and close privacy and security gaps.</p>
                      </div>
                      <div>
                        <Badge variant="outline">Long term</Badge>
                        <p className="mt-2 text-sm font-medium">Build the trusted signal layer</p>
                        <p className="mt-1 text-xs leading-5 text-muted-foreground">Expand integrations and developer or institutional capabilities only when reliability, user demand, privacy safeguards, and evidence justify the next step.</p>
                      </div>
                    </CardContent>
                  </Card>
                </div>

                <Card className="mt-4">
                  <CardHeader><CardTitle>How we will know we are succeeding</CardTitle><CardDescription>Signals of product quality—not vanity metrics</CardDescription></CardHeader>
                  <CardContent className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                    <div><p className="text-sm font-medium">Reliability</p><p className="mt-1 text-xs leading-5 text-muted-foreground">Connections succeed, syncs recover cleanly, and errors are visible rather than hidden.</p></div>
                    <div><p className="text-sm font-medium">Data integrity</p><p className="mt-1 text-xs leading-5 text-muted-foreground">Every observation keeps its source, timestamp, units, and traceable history.</p></div>
                    <div><p className="text-sm font-medium">User value</p><p className="mt-1 text-xs leading-5 text-muted-foreground">People understand the summaries, choose to return, and find the workflow worth using.</p></div>
                    <div><p className="text-sm font-medium">Trust and safety</p><p className="mt-1 text-xs leading-5 text-muted-foreground">Consent, privacy, security, accessibility, and clear product limits hold up under review.</p></div>
                  </CardContent>
                </Card>

                <Alert variant="info" className="mt-4">
                  Today, Axersa is an engineering prototype. Provider workflows still need live account verification; the product has not established clinical validity or production security certification. It does not diagnose, recommend treatment or medication, or perform emergency triage. Big ambition is the direction; independently verified evidence decides what we can claim.
                </Alert>
              </TabsContent>

              <TabsContent value="signals">
                <PageTitle eyebrow="SIGNAL HISTORY / PROVENANCE" title="Recorded observations" description="Measurements are shown in their original sequence with the source and timestamp available to Axersa." />
                <div className="signal-history-stack">
                  <section className="signal-history-panel">
                    <div className="signal-history-panel-heading">
                      <div><p className="signal-eyebrow">01 / PRIMARY SIGNAL</p><h2>Glucose</h2><p>{timeline.glucose.length} recorded observations</p></div>
                      <span className="provenance-tag">{sourceLabel(latestGlucosePoint?.source || glucose.source)} · {ageLabel(latestGlucosePoint?.timestamp)}</span>
                    </div>
                    <TrendChart timeline={timeline} />
                    <p className="signal-footnote">Historical observations only. This chart does not assign clinical ranges or forecast values.</p>
                  </section>
                  <section className="signal-history-panel">
                    <div className="signal-history-panel-heading">
                      <div><p className="signal-eyebrow">02 / WEARABLE SIGNAL</p><h2>Heart rate variability</h2><p>{timeline.hrv.length} recorded observations</p></div>
                      <span className="provenance-tag">{sourceLabel(latestHrvPoint?.source || wearable.source)} · {ageLabel(latestHrvPoint?.timestamp)}</span>
                    </div>
                    <WearableTrendChart timeline={timeline} />
                    <p className="signal-footnote">Wearable observations as received. No readiness or recovery rating is inferred.</p>
                  </section>
                  <section className="signal-history-details">
                    <div><span>Glucose source</span><strong>{sourceLabel(glucose.source)}</strong></div>
                    <div><span>HRV source</span><strong>{sourceLabel(wearable.source)}</strong></div>
                    <div><span>Glucose variability CV</span><strong className="tabular-nums">{glucose.variability_cv_percent == null ? "—" : `${fmt(glucose.variability_cv_percent, 1)}%`}</strong></div>
                    <div><span>Observed software state</span><strong>{displayState(current?.observed_state)}</strong></div>
                    <div><span>Record timestamp</span><strong className="tabular-nums">{when(current?.updated_at)}</strong></div>
                  </section>
                </div>
                <section className="axi-inline-context mt-7">
                  <div className="axi-inline-header">
                    <div><p className="signal-eyebrow">AXI / RULE EXPLANATION</p><h2>Why this descriptive label appears</h2></div>
                    <span className="quiet-meta">Deterministic output</span>
                  </div>
                  {(explanation?.drivers || []).length
                    ? <ul className="axi-driver-list">{explanation?.drivers?.map((driver, index) => <li key={index}>{driver}</li>)}</ul>
                    : <p className="axi-inline-summary">No explanatory drivers are available for this record.</p>}
                  {explanation?.trajectory?.note && <p className="signal-footnote">{explanation.trajectory.note}</p>}
                </section>
                <p className="page-boundary-note">Axersa organizes source observations. It does not determine whether a measurement is safe, make a diagnosis, or recommend treatment.</p>
              </TabsContent>

              <TabsContent value="axi">
                <PageTitle
                  eyebrow="AXI / LOCAL COMPANION"
                  title="Axi"
                  description="Explore the information in this record. Axi works from the selected source data and does not replace clinical care."
                  action={<span className={cx("runtime-status", runtime.connected && "runtime-status-connected")}>{runtime.connected ? "LOCAL MODEL AVAILABLE" : "LOCAL MODEL OFFLINE"}</span>}
                />
                <section className="axi-workspace">
                  <div className="axi-workspace-intro">
                    <span className="axi-wordmark">A<span>.</span></span>
                    <div><h2>Record exploration</h2><p>Session-only conversation · not saved to the audit ledger</p></div>
                  </div>
                  <div className="axi-conversation" aria-live="polite">
                    {chatMessages.map((item, index) => (
                      <div key={index} className={cx("axi-message", item.role === "user" && "axi-message-user")}>
                        <span className="axi-message-role">{item.role === "assistant" ? "AXI" : "YOU"}</span>
                        <p>{item.content}</p>
                      </div>
                    ))}
                    {chatBusy && <p className="quiet-meta">Preparing response…</p>}
                  </div>
                  <div className="axi-prompts">
                    <span className="signal-eyebrow">SUGGESTED QUESTIONS</span>
                    <div className="axi-prompt-list">
                      {[
                        "Summarize the sources and timestamps in this record.",
                        "Which fields are missing or incomplete?",
                        "Explain the descriptive labels shown here."
                      ].map((prompt) => (
                        <Button key={prompt} size="sm" variant="outline" disabled={!runtime.connected || !selected || chatBusy} onClick={() => setChatInput(prompt)}>{prompt}</Button>
                      ))}
                    </div>
                  </div>
                  <form onSubmit={(event) => void sendMessage(event)} className="axi-compose">
                    <Input value={chatInput} onChange={(event) => setChatInput(event.target.value)} maxLength={2000} placeholder={runtime.connected ? "Ask about this record…" : "Local model is not connected"} disabled={!selected || !runtime.connected || chatBusy} />
                    <Button type="submit" variant="default" disabled={!selected || !runtime.connected || !chatInput.trim() || chatBusy}>Send</Button>
                  </form>
                  {!runtime.connected && <p className="page-boundary-note">Axi's language model is unavailable in this environment. Conversation stays disabled until a supported loopback model runtime is connected. No hosted fallback is used.</p>}
                </section>
                <div className="axi-scope-note">
                  <p><strong>Scope.</strong> Axi can organize source names, timestamps, units, data coverage, and deterministic descriptive explanations. It does not diagnose, classify measurements as safe or unsafe, recommend food, exercise, medication or insulin changes, or perform emergency triage.</p>
                </div>
              </TabsContent>

              <TabsContent value="connections">
                <PageTitle eyebrow="CONNECTED SOURCES" title="Your data connections" description="Connect only sources for which the appropriate provider access and user authorization are in place." action={<Badge variant="outline">{providers.filter((provider) => provider.connected).length} connected</Badge>} />
                <div className="mb-4 flex flex-col gap-2 rounded-lg border bg-muted/40 p-3 sm:flex-row sm:items-center">
                  <div className="min-w-0 flex-1"><p className="text-xs font-semibold">Selected subject</p><p className="mt-0.5 truncate font-mono text-xs text-muted-foreground">{selected || "No subject selected"}</p></div>
                  <Input className="sm:max-w-xs" value={subjectDraft} onChange={(event) => setSubjectDraft(event.target.value)} placeholder="Enter subject ID" maxLength={80} />
                  <Button size="sm" variant="outline" onClick={useSubject}>Use ID</Button>
                </div>
                <div className="grid gap-3 lg:grid-cols-2">
                  {providers.map((provider) => (
                    <Card key={provider.id}>
                      <CardHeader className="pb-3"><div className="flex items-start justify-between gap-3"><div><CardTitle className="text-base">{provider.name}</CardTitle><CardDescription className="mt-1">{provider.type === "official_oauth" ? "Official server-side OAuth connection" : provider.type === "native_ios_bridge" ? "Apple HealthKit · native iOS app required" : "Authorized partner ingress"}</CardDescription></div><Badge variant={provider.connected ? "success" : provider.type === "native_ios_bridge" ? "secondary" : provider.configured ? "outline" : "secondary"}>{provider.connected ? "Connected" : provider.type === "native_ios_bridge" ? "iOS app required" : provider.configured ? "Configured" : "Not configured"}</Badge></div></CardHeader>
                      <CardContent><p className="min-h-12 text-xs leading-5 text-muted-foreground">{provider.access_note}</p>
                        {provider.type === "native_ios_bridge" && <p className="mt-2 rounded-md border bg-muted/40 p-3 text-xs leading-5 text-muted-foreground">This card is not connectable from a browser. Axersa still needs a signed iOS app target, HealthKit entitlement and permission flow, secure device pairing, authenticated upload, and on-device verification.</p>}
                        <div className="mt-4 flex flex-wrap gap-2">
                          {provider.type === "official_oauth" && !provider.connected && <Button size="sm" disabled={!provider.configured || !selected} onClick={() => window.location.assign(`/api/providers/${encodeURIComponent(provider.id)}/connect?subject_id=${encodeURIComponent(selected || "")}`)}>Connect {provider.name} <Link2 className="size-3.5" /></Button>}
                          {provider.connected && <><Button size="sm" variant="outline" onClick={() => void syncProvider(provider)} disabled={busy === provider.id}>{busy === provider.id ? "Syncing…" : "Sync recent data"}</Button><Button size="sm" variant="ghost" onClick={() => void disconnectProvider(provider)}>Disconnect</Button></>}
                          {provider.type === "authorized_partner_ingress" && <span className="self-center text-[11px] text-muted-foreground">Approved partner relay required</span>}
                        </div>
                      </CardContent>
                    </Card>
                  ))}
                  {!providers.length && <Card className="lg:col-span-2"><CardContent className="p-8 text-center text-sm text-muted-foreground">Choose or enter a subject ID to inspect available source connections.</CardContent></Card>}
                </div>
                <Alert variant="info" className="mt-4">A provider name or configured relay is not proof of a live connection. Axersa only treats an account as connected after the provider authorization flow succeeds.</Alert>
              </TabsContent>

              <TabsContent value="journal">
                <PageTitle eyebrow="PERSONAL CONTEXT" title="Journal & context" description="Add a note to the selected Axersa record. You control whether the note is stored and whether it may be sent to an external parser." />
                <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(280px,0.8fr)]">
                  <Card><CardHeader><CardTitle>New context note</CardTitle><CardDescription>Text entry · explicit consent required</CardDescription></CardHeader>
                    <CardContent><form onSubmit={(event) => void saveJournal(event)} className="space-y-4">
                      <Textarea value={journalNote} onChange={(event) => setJournalNote(event.target.value)} maxLength={2000} placeholder="Add context you want to associate with this record…" />
                      <label className="flex items-start gap-2 text-xs leading-5 text-muted-foreground"><input type="checkbox" className="mt-1 accent-primary" checked={journalConsent} onChange={(event) => setJournalConsent(event.target.checked)} /> I consent to storing this note in this local Axersa instance.</label>
                      <label className="flex items-start gap-2 text-xs leading-5 text-muted-foreground"><input type="checkbox" className="mt-1 accent-primary" checked={externalConsent} onChange={(event) => setExternalConsent(event.target.checked)} /> Also send this note to the configured external AI parser for structured extraction. This is separate from local storage consent.</label>
                      <Button type="submit" disabled={!selected || !journalNote.trim() || !journalConsent || busy === "journal"}>{busy === "journal" ? "Saving…" : "Save context note"} <ChevronRight className="size-4" /></Button>
                      {!selected && <p className="text-xs text-muted-foreground">Select a subject record before saving a note.</p>}
                    </form></CardContent>
                  </Card>
                  <Card><CardHeader><CardTitle>Recent notes</CardTitle><CardDescription>Stored notes for the selected subject</CardDescription></CardHeader><CardContent className="space-y-4">
                    {ambientEvents.length ? ambientEvents.map((event) => <div key={event.event_id} className="border-b pb-3 last:border-0 last:pb-0"><div className="flex items-center justify-between gap-3"><Badge variant="secondary" className="capitalize">{event.category || "context"}</Badge><span className="text-[10px] text-muted-foreground">{when(event.timestamp)}</span></div><p className="mt-2 text-xs leading-5 text-muted-foreground">{event.summary || event.raw_text}</p>{event.needs_review && <p className="mt-1 text-[10px] text-amber-700">Needs review</p>}</div>) : <p className="py-8 text-center text-xs text-muted-foreground">No context notes for this subject.</p>}
                  </CardContent></Card>
                </div>
                {notice && <Alert variant="info" className="mt-4">{notice}</Alert>}
                <Alert variant="info" className="mt-4">Voice capture is available in the classic dashboard. Browser speech recognition may process audio outside Axersa; always review transcripts before saving.</Alert>
              </TabsContent>

            </Tabs>

            <footer className="mt-8 flex flex-col gap-2 border-t pt-4 text-[10px] text-muted-foreground sm:flex-row sm:items-center sm:justify-between">
              <span className="font-semibold tracking-[0.12em]">AXERSA · SIGNAL INTELLIGENCE</span>
              <span>INFORMATIONAL PROTOTYPE · NOT A MEDICAL DEVICE</span>
            </footer>
            <p className="mt-2 max-w-4xl text-[10px] leading-5 text-muted-foreground">Axersa and Axi do not diagnose, classify measurements as safe or unsafe, recommend treatment, or make medication/insulin decisions. Synthetic demo data and model output are not for medical decisions.</p>
          </main>
        </section>
      </div>
      <Dialog open={loginOpen} onOpenChange={setLoginOpen}>
        <DialogContent>
          <DialogHeader><DialogTitle>Unlock Axersa</DialogTitle><DialogDescription>Sign in to the configured private instance.</DialogDescription></DialogHeader>
          <form onSubmit={(event) => { event.preventDefault(); void login(); }} className="space-y-3">
            <Input type="password" autoComplete="current-password" value={loginPassword} onChange={(event) => setLoginPassword(event.target.value)} placeholder="Admin password" />
            {loginError && <p className="text-xs text-destructive">{loginError}</p>}
            <Button type="submit" disabled={!loginPassword || busy === "login"} className="w-full">{busy === "login" ? "Signing in…" : "Unlock Axersa"}</Button>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
