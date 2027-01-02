import { useCallback, useEffect, useMemo, useState, type FormEvent, type ReactNode } from "react";
import {
  Activity, ArrowUpRight, BrainCircuit, Check, Database, ChevronRight, CircleHelp, FileText, HeartPulse,
  Compass, LayoutDashboard, Link2, LogOut, Moon, ShieldCheck, Sparkles, Target, Waves
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Separator } from "@/components/ui/separator";
import { Textarea } from "@/components/ui/textarea";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Alert } from "@/components/ui/alert";
import { ChartContainer, ChartTooltipContent } from "@/components/ui/chart";
import {
  SidebarProvider, Sidebar, SidebarHeader, SidebarContent, SidebarGroup,
  SidebarGroupLabel, SidebarMenu, SidebarMenuItem, SidebarMenuButton,
  SidebarFooter, SidebarInset, SidebarTrigger
} from "@/components/ui/sidebar";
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
  { value: "axi", label: "Axi companion", icon: Sparkles },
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
function displayState(value?: string) {
  return (value || "AWAITING INPUT").replaceAll("_", " ").toLowerCase().replace(/\b\w/g, (letter: string) => letter.toUpperCase());
}
function cx(...values: (string | undefined | false)[]) {
  return values.filter(Boolean).join(" ");
}

function PageTitle({ eyebrow, title, description, action }: { eyebrow: string; title: ReactNode; description: string; action?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
      <div className="min-w-0">
        <p className="mb-2 text-[10px] font-semibold uppercase tracking-[0.16em] text-primary">{eyebrow}</p>
        <h1 className="font-display text-3xl font-semibold tracking-tight text-foreground sm:text-[2.15rem]">{title}</h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-muted-foreground">{description}</p>
      </div>
      {action}
    </div>
  );
}
function MetricCard({ label, value, unit, caption, icon: Icon, accent = "blue" }: {
  label: string; value: string; unit: string; caption: string; icon: typeof Activity; accent?: "blue" | "green" | "amber" | "violet";
}) {
  const tones = {
    blue: "bg-blue-50 text-blue-700 ring-blue-100",
    green: "bg-emerald-50 text-emerald-700 ring-emerald-100",
    amber: "bg-amber-50 text-amber-800 ring-amber-100",
    violet: "bg-violet-50 text-violet-700 ring-violet-100"
  };
  return (
    <Card className="min-w-0">
      <CardContent className="p-4 sm:p-5">
        <div className="flex items-center justify-between gap-3">
          <span className="text-xs font-medium text-muted-foreground">{label}</span>
          <span className={cx("grid size-8 place-items-center rounded-lg ring-1", tones[accent])}><Icon className="size-4" /></span>
        </div>
        <div className="mt-3 flex items-baseline gap-1.5">
          <span className="text-2xl font-semibold tracking-tight tabular-nums text-foreground">{value}</span>
          <span className="text-xs text-muted-foreground">{unit}</span>
        </div>
        <p className="mt-1 truncate text-xs text-muted-foreground">{caption}</p>
      </CardContent>
    </Card>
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
    { role: "assistant", content: "I’m Axi. I can help organize recorded sources, timestamps, and descriptive trends. I don’t diagnose or make treatment decisions." }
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

  const sectionTitles: Record<Section, string> = {
    overview: "Overview", mission: "Our mission", signals: "Signal history",
    axi: "Axi companion", connections: "Connections", journal: "Journal"
  };

  return (
    <div className="min-h-screen bg-background text-foreground">
      <SidebarProvider>
      <div className="flex min-h-screen">
        <Sidebar>
          <SidebarHeader>
            <div className="grid size-9 shrink-0 place-items-center rounded-xl bg-primary text-sm font-bold text-primary-foreground">A</div>
            <div className="min-w-0 group-data-[collapsed=true]/sidebar:hidden">
              <p className="text-sm font-bold tracking-[0.16em]">AXERSA</p>
              <p className="text-[10px] text-muted-foreground">SIGNAL INTELLIGENCE</p>
            </div>
          </SidebarHeader>
          <SidebarContent>
            <SidebarGroup>
              <SidebarGroupLabel>Workspace</SidebarGroupLabel>
              <SidebarMenu>
                {navItems.map(({ value, label, icon: Icon }) => (
                  <SidebarMenuItem key={value}>
                    <SidebarMenuButton
                      isActive={section === value}
                      tooltip={label}
                      onClick={() => setSection(value)}
                    >
                      <Icon className="size-4 shrink-0" />
                      <span className="truncate group-data-[collapsed=true]/sidebar:hidden">{label}</span>
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                ))}
              </SidebarMenu>
            </SidebarGroup>
          </SidebarContent>
          <SidebarFooter>
            <div className="rounded-lg border bg-muted/50 p-3 group-data-[collapsed=true]/sidebar:hidden">
              <div className="flex items-center gap-2 text-xs font-semibold"><ShieldCheck className="size-4 text-primary" /> Private by design</div>
              <p className="mt-2 text-[11px] leading-5 text-muted-foreground">Provider credentials stay server-side. Local inference has no hosted fallback.</p>
            </div>
            {authEnabled && <Button size="sm" variant="ghost" className="mt-3 w-full justify-start" onClick={() => void logout()} disabled={busy !== ""}><LogOut className="size-3.5" /> Sign out</Button>}
            <p className="mt-3 px-2 text-[10px] leading-4 text-muted-foreground group-data-[collapsed=true]/sidebar:hidden">
              More context. Less fragmentation.
            </p>
          </SidebarFooter>
        </Sidebar>

        <SidebarInset>
          <header className="sticky top-0 z-30 flex min-h-[72px] flex-wrap items-center justify-between gap-3 border-b bg-background/95 px-4 backdrop-blur supports-[backdrop-filter]:bg-background/80 sm:px-7">
            <div className="flex min-w-0 items-center gap-3">
              <SidebarTrigger className="hidden md:inline-flex" />
              <div className="grid size-8 shrink-0 place-items-center rounded-lg bg-primary text-xs font-bold text-primary-foreground md:hidden">A</div>
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold">{sectionTitles[section]}</p>
                <p className="hidden text-[11px] text-muted-foreground sm:block">Personal signal workspace</p>
              </div>
            </div>
          </header>

          <main className="mx-auto w-full max-w-[1480px] px-4 py-6 sm:px-7 sm:py-8">
            <Tabs value={section} onValueChange={(value) => setSection(value as Section)} className="w-full">
              <TabsList className="mb-6 grid h-auto w-full grid-cols-3 gap-1 rounded-lg border bg-muted/60 p-1 md:hidden">
                {navItems.map(({ value, label }) => <TabsTrigger key={value} value={value} className="min-h-9 px-2 text-xs">{label}</TabsTrigger>)}
              </TabsList>

              <TabsContent value="overview">
                <section className="overview-hero overview-hero-ai mb-6 overflow-hidden rounded-2xl">
                  <div className="overview-hero-copy">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="hero-kicker"><span className="hero-kicker-dot" /> AI FOR DIABETES DATA · AXERSA</span>
                      <Badge className="border-white/20 bg-white/10 text-white hover:bg-white/10">{snapshot.subjects.length} records</Badge>
                    </div>
                    <h1 className="mt-6 max-w-3xl font-display text-4xl font-semibold leading-[1.04] tracking-tight text-white sm:text-5xl xl:text-[3.55rem]">
                      Diabetes data,<br /><em className="font-normal text-blue-200">made more understandable.</em>
                    </h1>
                    <p className="mt-4 max-w-xl text-sm leading-6 text-slate-300">
                      Axersa connects and organizes authorized glucose, wearable, and personal-context signals. Axi is the AI companion designed to help explore what was recorded, where it came from, and what is missing.
                    </p>
                    <div className="mt-7 flex flex-wrap gap-2">
                      <Button className="bg-white text-slate-950 hover:bg-blue-50" onClick={() => setSection("axi")}>Explore Axi <ArrowUpRight className="size-4" /></Button>
                      <Button variant="outline" className="border-white/25 bg-white/5 text-white hover:bg-white/10 hover:text-white" onClick={() => setSection("connections")}>Connect a data source</Button>
                    </div>
                    <p className="mt-4 max-w-xl text-[10px] leading-5 text-slate-400">AI is an informational layer. Axersa does not diagnose, recommend treatment, or replace a person's care team.</p>
                  </div>
                  <div className="overview-hero-aside overview-hero-ai-aside">
                    <div className="ai-network-visual" aria-hidden="true">
                      <span className="ai-network-orbit ai-network-orbit-a" /><span className="ai-network-orbit ai-network-orbit-b" />
                      <span className="ai-network-node ai-network-node-glucose"><Activity /></span>
                      <span className="ai-network-node ai-network-node-context"><FileText /></span>
                      <span className="ai-network-node ai-network-node-wearable"><HeartPulse /></span>
                      <span className="ai-network-core"><BrainCircuit /></span>
                      <span className="ai-network-label">SIGNALS → CONTEXT → AI</span>
                    </div>
                    <div className="hero-aside-caption"><span className="hero-aside-label">AXI LOCAL MODEL</span><strong>{runtime.connected ? (runtime.model || runtime.runtime || "Connected") : "Not connected"}</strong><span>{runtime.connected ? "Local inference available" : "Designed for private local inference"}</span></div>
                  </div>
                </section>
                <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
                  <div><p className="text-xs font-semibold uppercase tracking-[.16em] text-foreground">Your signal overview</p><p className="mt-1 text-xs text-muted-foreground">Observations are shown with their available source and timestamp.</p></div>
                  <div className="flex items-center gap-2 text-[11px] text-muted-foreground"><span className="size-2 rounded-full bg-emerald-500" /> Local workspace <span className="text-border">/</span> <span>{providers.filter((provider) => provider.connected).length} connected sources</span></div>
                </div>
                {notice && <Alert variant="info" className="mb-5">{notice}</Alert>}
                {!current && (
                  <Alert variant="info" className="mb-5 flex items-start gap-2">
                    <CircleHelp className="mt-0.5 size-4 shrink-0" />
                    <div><p className="font-medium">Your workspace is ready</p><p className="mt-1 text-xs">Connect a supported source or select a subject ID to begin organizing observations.</p></div>
                  </Alert>
                )}
                <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                  <MetricCard label="Latest glucose" value={fmt(glucose.latest_mg_dl)} unit="mg/dL" caption={glucose.source ? `Source · ${glucose.source}` : "Awaiting source data"} icon={Activity} />
                  <MetricCard label="Heart rate variability" value={fmt(wearable.hrv_ms, 1)} unit="ms" caption={wearable.source ? `Source · ${wearable.source}` : "Awaiting source data"} icon={Waves} accent="violet" />
                  <MetricCard label="Heart rate" value={fmt(wearable.heart_rate_bpm)} unit="bpm" caption="Most recent wearable observation" icon={HeartPulse} accent="green" />
                  <MetricCard label="Sleep interval" value={fmt(wearable.sleep_minutes)} unit="min" caption="Provider-reported duration" icon={Moon} accent="amber" />
                </div>
                <div className="mt-4 grid gap-4 xl:grid-cols-[minmax(0,1.6fr)_minmax(300px,0.9fr)]">
                  <Card>
                    <CardHeader className="flex-row items-center justify-between space-y-0">
                      <div><CardTitle>Glucose history</CardTitle><CardDescription className="mt-1">Recorded observations · {timeline.glucose.length} samples</CardDescription></div>
                      <Badge variant="outline">HISTORICAL</Badge>
                    </CardHeader>
                    <CardContent><TrendChart timeline={timeline} /><p className="mt-3 text-[11px] text-muted-foreground">Historical source observations only. This chart is not a forecast or medical interpretation.</p></CardContent>
                  </Card>
                  <div className="grid gap-4">
                    <Card>
                      <CardHeader><CardTitle>Data coverage</CardTitle><CardDescription>Completeness of the selected record</CardDescription></CardHeader>
                      <CardContent>
                        <div className="flex items-end gap-2"><span className="text-4xl font-semibold tracking-tight tabular-nums">{score?.overall_score ?? "—"}</span><span className="pb-1 text-xs text-muted-foreground">/ 100</span></div>
                        <Badge variant="secondary" className="mt-3">{(score?.status_label || "AWAITING DATA").replaceAll("_", " ")}</Badge>
                        <p className="mt-3 text-xs leading-5 text-muted-foreground">Coverage only. It does not score glucose control, health, recovery, or medical readiness.</p>
                      </CardContent>
                    </Card>
                    <Card className="axi-status-card">
                      <CardHeader className="pb-3"><div className="flex items-center justify-between gap-3"><div className="flex items-center gap-2"><BrainCircuit className="size-4 text-primary" /><CardTitle>Axi intelligence</CardTitle></div><Badge variant={runtime.connected ? "success" : "outline"}>{runtime.connected ? "Online" : "Offline"}</Badge></div><CardDescription>AI companion · local model runtime</CardDescription></CardHeader>
                      <CardContent>
                        <p className="text-xs leading-5 text-muted-foreground">{runtime.connected ? (runtime.detail || "A local model is ready to help explore the selected record.") : "Axi's chat activates when a supported local model server is connected. There is no hosted-model fallback."}</p>
                        <div className="mt-3 flex items-center justify-between gap-2"><span className="truncate text-[10px] text-muted-foreground">{runtime.model || "Muse Glimmer 1.5 · compatible target"}</span><Button size="sm" variant="outline" onClick={() => setSection("axi")}>Open Axi <ArrowUpRight className="size-3.5" /></Button></div>
                      </CardContent>
                    </Card>
                  </div>
                </div>
                <div className="mt-4 grid gap-4 lg:grid-cols-2">
                  <Card>
                    <CardHeader><CardTitle>Selected record</CardTitle><CardDescription>Current descriptive signal snapshot</CardDescription></CardHeader>
                    <CardContent className="space-y-3">
                      <div className="flex items-center justify-between text-sm"><span className="text-muted-foreground">Subject ID</span><span className="font-mono text-xs">{current?.subject_id || "—"}</span></div>
                      <Separator />
                      <div className="flex items-center justify-between text-sm"><span className="text-muted-foreground">Observed state label</span><span className="font-medium">{displayState(current?.observed_state)}</span></div>
                      <Separator />
                      <div className="flex items-center justify-between text-sm"><span className="text-muted-foreground">Glucose samples · last 2h</span><span className="tabular-nums">{fmt(glucose.samples_2h)}</span></div>
                      <Separator />
                      <div className="flex items-center justify-between text-sm"><span className="text-muted-foreground">Last updated</span><span className="text-xs">{when(current?.updated_at)}</span></div>
                    </CardContent>
                  </Card>
                  <Card>
                    <CardHeader><CardTitle>Recent context</CardTitle><CardDescription>Latest user-submitted journal entries</CardDescription></CardHeader>
                    <CardContent className="space-y-3">
                      {ambientEvents.slice(0, 3).length ? ambientEvents.slice(0, 3).map((event) => (
                        <div key={event.event_id} className="flex gap-3">
                          <div className="mt-0.5 grid size-7 shrink-0 place-items-center rounded-md bg-muted"><FileText className="size-3.5 text-muted-foreground" /></div>
                          <div className="min-w-0"><p className="text-xs font-medium capitalize">{event.category || "Context"}</p><p className="mt-0.5 line-clamp-2 text-xs text-muted-foreground">{event.summary || event.raw_text}</p><p className="mt-1 text-[10px] text-muted-foreground">{when(event.timestamp)}</p></div>
                        </div>
                      )) : <p className="py-5 text-center text-xs text-muted-foreground">No notes recorded for this subject yet.</p>}
                    </CardContent>
                  </Card>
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
                <PageTitle eyebrow="SIGNAL EXPLORER" title="History & provenance" description="Review recorded glucose and wearable observations alongside the source and timestamp available in Axersa." />
                <div className="grid gap-4 xl:grid-cols-2">
                  <Card><CardHeader><div className="flex items-center justify-between gap-3"><div><CardTitle>Glucose observations</CardTitle><CardDescription>Chronological record · {timeline.glucose.length} observations</CardDescription></div><Badge variant="outline">SOURCE-TAGGED</Badge></div></CardHeader><CardContent><TrendChart timeline={timeline} /><p className="mt-2 text-[11px] text-muted-foreground">Each plotted point retains its source and timestamp in the underlying record.</p></CardContent></Card>
                  <Card><CardHeader><div className="flex items-center justify-between gap-3"><div><CardTitle>HRV observations</CardTitle><CardDescription>Wearable history · {timeline.hrv.length} observations</CardDescription></div><Badge variant="outline">WEARABLE</Badge></div></CardHeader><CardContent><WearableTrendChart timeline={timeline} /><p className="mt-2 text-[11px] text-muted-foreground">Displayed as recorded; no readiness or recovery score is inferred from this chart.</p></CardContent></Card>
                  <Card className="xl:col-span-2"><CardHeader><CardTitle>Record details</CardTitle><CardDescription>Descriptive values and provenance, not clinical assessment</CardDescription></CardHeader><CardContent className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                    <div className="flex justify-between gap-3 text-sm"><span className="text-muted-foreground">Glucose source</span><span>{glucose.source || "—"}</span></div>
                    <Separator />
                    <div className="flex justify-between gap-3 text-sm"><span className="text-muted-foreground">HRV source</span><span>{wearable.source || "—"}</span></div>
                    <Separator />
                    <div className="flex justify-between gap-3 text-sm"><span className="text-muted-foreground">Variability CV</span><span>{glucose.variability_cv_percent == null ? "—" : fmt(glucose.variability_cv_percent, 1) + "%"}</span></div>
                    <Separator />
                    <div className="flex justify-between gap-3 text-sm"><span className="text-muted-foreground">Observed state</span><span>{displayState(current?.observed_state)}</span></div>
                  </CardContent></Card>
                </div>
                <Card className="mt-4"><CardHeader><CardTitle>Why this descriptive label?</CardTitle><CardDescription>Rule inputs returned by the explanation service</CardDescription></CardHeader><CardContent className="space-y-2">
                  {(explanation?.drivers || []).length ? explanation?.drivers?.map((driver, index) => <div key={index} className="flex gap-2 text-sm text-muted-foreground"><Check className="mt-0.5 size-4 shrink-0 text-primary" />{driver}</div>) : <p className="text-sm text-muted-foreground">No explanatory drivers are available for the selected record.</p>}
                  {explanation?.trajectory?.note && <p className="border-t pt-3 text-xs leading-5 text-muted-foreground">{explanation.trajectory.note}</p>}
                </CardContent></Card>
                <Alert variant="info" className="mt-4">Axersa organizes source observations. It does not determine whether a measurement is safe, make a diagnosis, or recommend treatment.</Alert>
              </TabsContent>

              <TabsContent value="axi">
                <section className="axi-hero mb-6 rounded-2xl p-6 sm:p-8"><div className="flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between"><div className="max-w-2xl"><p className="text-[10px] font-semibold uppercase tracking-[.2em] text-blue-200">AXI · THE AI COMPANION FOR AXERSA</p><h1 className="mt-3 font-display text-4xl font-semibold tracking-tight text-white sm:text-5xl">A better way to explore<br /><em className="font-normal text-blue-200">your diabetes data.</em></h1><p className="mt-3 max-w-xl text-sm leading-6 text-slate-300">Axi is designed to help people navigate their own recorded information: what arrived, when it arrived, which source provided it, and where the record has gaps.</p></div><div className="axi-avatar" aria-hidden="true"><BrainCircuit className="size-9" /><span className="axi-avatar-pulse" /></div></div><div className="mt-6 flex flex-wrap gap-2"><Badge className="border-white/20 bg-white/10 text-white">{runtime.connected ? "Local model connected" : "Local model not connected"}</Badge><Badge className="border-white/20 bg-white/10 text-white">Session-only conversation</Badge><Badge className="border-white/20 bg-white/10 text-white">No hosted fallback</Badge></div></section>
                <div className="grid gap-4 xl:grid-cols-[minmax(0,1.5fr)_minmax(260px,0.75fr)]">
                  <Card>
                    <CardHeader className="border-b"><div><CardTitle className="flex items-center gap-2"><Sparkles className="size-4 text-primary" /> Axi conversation</CardTitle><CardDescription className="mt-1">Private to this session · not saved</CardDescription></div></CardHeader>
                    <CardContent className="p-0">
                      <div className="flex min-h-[330px] max-h-[470px] flex-col gap-3 overflow-y-auto bg-muted/30 p-4 sm:p-6" aria-live="polite">
                        {chatMessages.map((item, index) => <div key={index} className={cx("flex max-w-[88%] gap-2.5", item.role === "user" && "ml-auto flex-row-reverse")}>
                          <div className={cx("grid size-8 shrink-0 place-items-center rounded-lg text-xs font-bold", item.role === "assistant" ? "bg-primary text-primary-foreground" : "bg-slate-200 text-slate-700")}>{item.role === "assistant" ? "A" : "Y"}</div>
                          <div className={cx("rounded-xl border px-3.5 py-3 text-sm leading-6 shadow-sm", item.role === "assistant" ? "bg-background" : "border-blue-100 bg-blue-50 text-blue-950")}>{item.content}</div>
                        </div>)}
                        {chatBusy && <div className="text-xs text-muted-foreground">Axi is preparing a response…</div>}
                      </div>
                      <form onSubmit={(event) => void sendMessage(event)} className="flex gap-2 border-t p-3 sm:p-4">
                        <Input value={chatInput} onChange={(event) => setChatInput(event.target.value)} maxLength={2000} placeholder={runtime.connected ? "Ask about your recorded signals…" : "Axi is not available yet"} disabled={!selected || !runtime.connected || chatBusy} />
                        <Button type="submit" disabled={!selected || !runtime.connected || !chatInput.trim() || chatBusy}>Send <ChevronRight className="size-4" /></Button>
                      </form>
                      {!runtime.connected && <p className="px-4 pb-4 text-xs leading-5 text-muted-foreground">Axi becomes available when a local model is connected. No cloud fallback is used.</p>}
                    </CardContent>
                  </Card>
                  <div className="space-y-4">
                    <Card><CardHeader><CardTitle>How Axersa's AI layer is designed</CardTitle><CardDescription>Deterministic foundation · assistive AI on top</CardDescription></CardHeader><CardContent className="space-y-4 text-xs leading-5 text-muted-foreground">
                      <div className="flex gap-3"><span className="grid size-8 shrink-0 place-items-center rounded-lg bg-muted text-foreground"><Activity className="size-4" /></span><div><p className="font-semibold text-foreground">1. Signals stay grounded</p><p>Source adapters and deterministic processing preserve measurements, units, timestamps, and provenance.</p></div></div>
                      <div className="flex gap-3"><span className="grid size-8 shrink-0 place-items-center rounded-lg bg-muted text-foreground"><Database className="size-4" /></span><div><p className="font-semibold text-foreground">2. Axersa organizes the record</p><p>Observations and context are brought into a coherent, inspectable timeline.</p></div></div>
                      <div className="flex gap-3"><span className="grid size-8 shrink-0 place-items-center rounded-lg bg-muted text-foreground"><BrainCircuit className="size-4" /></span><div><p className="font-semibold text-foreground">3. Axi helps navigate it</p><p>Local AI can help explain recorded fields and descriptive summaries without inventing missing data.</p></div></div>
                      <Separator />
                      <p><span className="font-semibold text-foreground">Model direction:</span> Muse Glimmer 1.5 is a local inference target for supported hardware. This environment does not claim that Muse is installed or running.</p>
                    </CardContent></Card>
                    <Alert variant="info">Axi is informational only. It does not diagnose, interpret readings as safe or unsafe, recommend food, exercise, medication or insulin changes, or perform emergency triage.</Alert>
                  </div>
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
        </SidebarInset>
      </div>
      </SidebarProvider>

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
