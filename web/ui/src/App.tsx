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
import { ChartContainer, ChartTooltipContent } from "@/components/ui/chart";
import {
  CartesianGrid, Line, LineChart, Tooltip as RechartsTooltip, XAxis, YAxis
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
    time: when(point.timestamp),
    glucose: Number(point.value),
    source: point.source || "unknown"
  })).filter((point) => Number.isFinite(point.glucose)), [timeline.glucose]);

  return (
    <div className="mt-4">
      {chartData.length ? (
        <ChartContainer
          id="glucose-history"
          config={{ glucose: { label: "Glucose", color: "hsl(var(--chart-1))" } }}
          className="h-52 w-full !aspect-auto"
        >
          <LineChart data={chartData} margin={{ top: 8, right: 8, left: -18, bottom: 0 }} accessibilityLayer>
            <CartesianGrid vertical={false} strokeDasharray="3 5" />
            <XAxis dataKey="time" tickLine={false} axisLine={false} tickMargin={9} minTickGap={28} />
            <YAxis tickLine={false} axisLine={false} tickMargin={8} width={42} />
            <RechartsTooltip cursor={{ stroke: "hsl(var(--border))", strokeDasharray: "4 4" }} content={<ChartTooltipContent />} />
            <Line dataKey="glucose" type="monotone" stroke="var(--color-glucose)" strokeWidth={2.25} dot={false} activeDot={{ r: 4, strokeWidth: 2, stroke: "hsl(var(--background))" }} />
          </LineChart>
        </ChartContainer>
      ) : (
        <div className="flex h-52 flex-col items-center justify-center gap-2 rounded-lg border border-dashed bg-muted/30 text-center">
          <Activity className="size-5 text-muted-foreground/60" />
          <p className="text-sm font-medium text-foreground">No historical samples yet</p>
          <p className="max-w-xs text-xs text-muted-foreground">Connect an authorized source or start the labeled demo stream to populate this chart.</p>
        </div>
      )}
    </div>
  );
}

function WearableTrendChart({ timeline }: { timeline: Timeline }) {
  const chartData = useMemo(() => (timeline.hrv || []).map((point) => ({
    time: when(point.timestamp), hrv: Number(point.value), source: point.source || "unknown"
  })).filter((point) => Number.isFinite(point.hrv)), [timeline.hrv]);
  return chartData.length ? (
    <ChartContainer id="hrv-history" config={{ hrv: { label: "HRV", color: "hsl(var(--chart-4))" } }} className="h-48 w-full !aspect-auto">
      <LineChart data={chartData} margin={{ top: 8, right: 8, left: -18, bottom: 0 }} accessibilityLayer>
        <CartesianGrid vertical={false} strokeDasharray="3 5" />
        <XAxis dataKey="time" tickLine={false} axisLine={false} tickMargin={9} minTickGap={28} />
        <YAxis tickLine={false} axisLine={false} tickMargin={8} width={42} />
        <RechartsTooltip cursor={{ stroke: "hsl(var(--border))", strokeDasharray: "4 4" }} content={<ChartTooltipContent />} />
        <Line dataKey="hrv" type="monotone" stroke="var(--color-hrv)" strokeWidth={2.25} dot={false} activeDot={{ r: 4, strokeWidth: 2, stroke: "hsl(var(--background))" }} />
      </LineChart>
    </ChartContainer>
  ) : (
    <div className="flex h-48 flex-col items-center justify-center gap-2 rounded-lg border border-dashed bg-muted/30 text-center">
      <Waves className="size-5 text-muted-foreground/60" />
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
            <span className="ax-brand-copy"><strong>AXERSA</strong><small>PERSONAL SIGNAL INTELLIGENCE</small></span>
          </button>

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
                  <span>{value === "mission" ? "Product thesis" : value === "signals" ? "Signal history" : value === "connections" ? "Data sources" : value === "journal" ? "Personal context" : label}</span>
                  {section === value && <span className="ax-nav-indicator" aria-hidden="true" />}
                </button>
              ))}
            </nav>
          </div>

          <div className="ax-sidebar-spacer" />
          <div className="ax-runtime-panel">
            <div className="ax-runtime-panel-top">
              <span className={cx("ax-runtime-dot", runtime.connected && "is-online")} />
              <span>{runtime.connected ? "LOCAL MODEL CONNECTED" : "LOCAL MODEL OFFLINE"}</span>
            </div>
            <p>{runtime.connected ? "Axi is using the detected loopback runtime." : "Axi waits for a supported local runtime. No hosted fallback."}</p>
          </div>
          {authEnabled && <Button size="sm" variant="ghost" className="ax-signout" onClick={() => void logout()} disabled={busy !== ""}><LogOut className="size-3.5" /> Sign out</Button>}
          <div className="ax-sidebar-footnote">
            <span>AXERSA / 01</span>
            <span>INFORMATIONAL PROTOTYPE</span>
          </div>
        </aside>

        <div className="ax-workspace">
          <header className="ax-topbar">
            <div className="ax-topbar-leading">
              <span className="ax-topbar-kicker">PERSONAL SIGNAL WORKSPACE</span>
              <span className="ax-topbar-current">{navItems.find((item) => item.value === section)?.label || "Overview"}</span>
            </div>
            <div className="ax-topbar-actions">
              <div className="ax-topbar-pill">
                <span className={cx("ax-runtime-dot", runtime.connected && "is-online")} />
                <span>{runtime.connected ? "AXI ONLINE" : "AXI OFFLINE"}</span>
              </div>
              <div className="ax-topbar-pill">
                <Link2 aria-hidden="true" />
                <span>{providers.filter((provider) => provider.connected).length} SOURCES CONNECTED</span>
              </div>
            </div>
          </header>
          
        </div>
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
