import { useCallback, useEffect, useState, type ReactNode } from "react";
import {
  getPlatformStatus,
  pingComponent,
  setComponentRunning,
  type ComponentGroup,
  type ComponentStatus,
  type PingResult,
  type PlatformStatus,
  type ScenarioSummary,
  type WorkloadUsage,
} from "./apiClient";
import { PlatformCapabilitiesTab } from "./PlatformCapabilities";
import { PlatformGovernanceTab } from "./PlatformGovernance";
import { UsageTiles, WorkloadTable } from "./PlatformMonitor";
import { formatBytes, formatCpu, USAGE_POLL_SECONDS, useResources } from "./platformUsage";
import { DeepLearningAdmin } from "./DeepLearningAdmin";
import { Icon } from "./Icon";

/**
 * Admin-only "Platform" page — everything operational, in tabs, so Settings can stay
 * purely about preferences/configuration (Appearance, LLM provider, Voice):
 *
 * - **Health**: how much the machine has left (host memory, k3s memory, CPU, GPU — PlatformMonitor.tsx's
 *   tiles) above every component's card, so what to stop and the button that stops it are on one page. Each
 *   card shows what its workloads use now, and a Start says what it may add against the memory still free.
 *   A **Basic · Advanced** switch: Basic is the tiles, the cards with their Start/Stop and the per-workload table
 *   (heaviest first, against each pod's limit: what is taking the memory); Advanced adds the trends, each
 *   card's probe and pod details, Ping and the console links.
 *   It answers: is every microservice / infra piece / monitor up and healthy, with
 *   one-click access to the admin consoles (Langfuse for GenAI traces, MLflow for ML
 *   training runs, Keycloak, SeaweedFS). Everything shown comes from data-platform-manager's
 *   admin-gated GET /platform/status (see its core/platform_status.py): that service probes
 *   each component over the cluster network — the browser can't reach internal-only
 *   services like llm-gateway, Postgres or ClickHouse itself — and, on k8s, adds each pod's
 *   ready/restart counts. This component just renders and polls; the target list, grouping
 *   and console links live server-side so adding a component never needs UI code (same
 *   principle as scenario-driven views). Every card can be **pinged** on demand (a few
 *   server-side probes in a row), and the optional components (voice, MLflow, Langfuse,
 *   dl-inference, Kafka — data-platform-manager's core/workloads.py allowlist, enforced
 *   again by its RBAC) get **Start/Stop**: scale to 1 / 0 replicas, data kept. A workload
 *   scaled to 0 shows as "stopped", not "down".
 * - **Capabilities**: what the platform can do today vs. what's planned (data-platform-manager's
 *   roadmap) plus the live operational controls behind it (pipeline jobs, Kafka events, CDC,
 *   Lakehouse, semantic queries, gateway rate limits) — see PlatformCapabilities.tsx.
 *   Governance (switches, declared AI systems, audit-chain state) — see PlatformGovernance.tsx.
 *
 * - **Deep Learning**: GPU availability, the deployed deep_learning models (trained where,
 *   how accurate) and admin-only in-cluster training — see DeepLearningAdmin.tsx.
 *
 * Only the visible tab is mounted, so the health poll stops while the Capabilities tab is
 * open and its many one-shot requests don't fire until it's actually looked at.
 */

const POLL_SECONDS = 15;
// While a Start/Stop is in flight (a pod starting or terminating), poll faster so the
// card follows it — back to POLL_SECONDS once every optional service has settled.
const TRANSITION_POLL_SECONDS = 3;

type PlatformTab = "health" | "capabilities" | "governance" | "deep-learning";

type HealthView = "basic" | "advanced";
const VIEW_KEY = "ai-circus.platform.health-view";
const HEALTH_VIEWS: { id: HealthView; label: string; hint: string }[] = [
  { id: "basic", label: "Basic", hint: "What is up, what it uses, and Start/Stop" },
  { id: "advanced", label: "Advanced", hint: "Also trends, probes, pod details, Ping and every workload against its limit" },
];

function storedView(): HealthView {
  try {
    return localStorage.getItem(VIEW_KEY) === "advanced" ? "advanced" : "basic";
  } catch {
    return "basic";
  }
}

const GROUP_LABELS: Record<ComponentGroup, { title: string; hint: string }> = {
  services: { title: "Microservices", hint: "The platform's own services — every scenario kind is served by these." },
  infra: { title: "Infrastructure", hint: "Stores and identity every service depends on." },
  observability: {
    title: "Observability",
    hint: "GenAI monitor (Langfuse: every LLM call, per tenant/scenario) and MLOps monitor (MLflow: every training run).",
  },
};
const GROUP_ORDER: ComponentGroup[] = ["services", "infra", "observability"];

// Within each layer the cards are grouped by state, running first, each state with its own colour (the card's
// border, tint and badge), so what is up and what is not reads at a glance.
const STATUS_BUCKETS: { status: ComponentStatus["status"]; label: string; hint?: string }[] = [
  { status: "up", label: "Running" },
  { status: "degraded", label: "Degraded" },
  { status: "down", label: "Down" },
  { status: "stopped", label: "Stopped", hint: "optional, scaled to 0 — Start brings it back with its data" },
  { status: "not_deployed", label: "Not deployed", hint: "optional, not installed on this cluster" },
];

function badgeClass(status: ComponentStatus["status"]): string {
  return `settings-badge platform-badge platform-badge--${status}`;
}

function StatusBadge({ status, children }: { status: ComponentStatus["status"]; children: ReactNode }) {
  return (
    <span className={badgeClass(status)}>
      <span className="platform-dot" aria-hidden="true" />
      {children}
    </span>
  );
}

const TRANSITIONAL = new Set(["starting", "stopping"]);

function badgeLabel(status: ComponentStatus["status"]): string {
  return status === "not_deployed" ? "not deployed" : status;
}

function formatAge(seconds: number | null): string {
  if (seconds === null) return "";
  if (seconds < 90) return `${seconds}s`;
  if (seconds < 5400) return `${Math.round(seconds / 60)}m`;
  if (seconds < 172800) return `${Math.round(seconds / 3600)}h`;
  return `${Math.round(seconds / 86400)}d`;
}

function summarize(components: ComponentStatus[]): {
  up: number;
  degraded: number;
  down: number;
  stopped: number;
  total: number;
} {
  const deployed = components.filter((c) => c.status !== "not_deployed");
  return {
    up: deployed.filter((c) => c.status === "up").length,
    degraded: deployed.filter((c) => c.status === "degraded").length,
    down: deployed.filter((c) => c.status === "down").length,
    stopped: deployed.filter((c) => c.status === "stopped").length,
    total: deployed.length,
  };
}

function pingSummary(results: PingResult[]): string {
  const ok = results.filter((r) => r.ok);
  const times = ok.map((r) => r.latency_ms).filter((ms): ms is number => ms !== null);
  if (ok.length === 0) return `no reply (${results[results.length - 1]?.detail ?? "?"})`;
  return `${ok.length}/${results.length} replies · ${times.join(" / ")} ms`;
}

type CardProps = {
  component: ComponentStatus;
  baseUrl: string;
  accessToken: string | null;
  onChanged: () => void;
  advanced: boolean;
  /** Its workloads' current usage (GET /platform/resources), summed; null before the first read or off-cluster. */
  usage: { cpu: number; memory: number; pods: number } | null;
  /** The host's free memory, what a Start is measured against. */
  hostFree: number | null;
};

function usageOf(component: ComponentStatus, byName: Map<string, WorkloadUsage> | null): CardProps["usage"] {
  const names = component.workloads ?? [];
  if (!byName || names.length === 0) return null;
  const running = names.map((n) => byName.get(n)).filter((w): w is WorkloadUsage => w !== undefined);
  if (running.length === 0) return null;
  return {
    cpu: running.reduce((s, w) => s + w.cpu_cores, 0),
    memory: running.reduce((s, w) => s + w.memory_bytes, 0),
    pods: running.reduce((s, w) => s + w.pods, 0),
  };
}

function ComponentActions({ component, baseUrl, accessToken, onChanged, advanced, hostFree }: CardProps) {
  const [ping, setPing] = useState<{ text: string; ok: boolean } | null>(null);
  const [busy, setBusy] = useState<"ping" | "start" | "stop" | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const control = component.control;

  const doPing = async () => {
    setBusy("ping");
    try {
      const r = await pingComponent(baseUrl, component.name, accessToken);
      setPing({ text: pingSummary(r.results), ok: r.results.some((x) => x.ok) });
    } catch (e) {
      setPing({ text: (e as Error).message, ok: false });
    } finally {
      setBusy(null);
    }
  };

  const doSetRunning = async (running: boolean) => {
    if (!running && control && !window.confirm(`Stop ${component.name}? ${control.stop_effect}\n\nIts data is kept — Start brings it back.`)) {
      return;
    }
    setBusy(running ? "start" : "stop");
    setNotice(null);
    try {
      await setComponentRunning(baseUrl, component.name, running, accessToken);
      setNotice(running ? "Starting — this card follows it." : "Stopping…");
      onChanged();
    } catch (e) {
      setNotice((e as Error).message);
    } finally {
      setBusy(null);
    }
  };

  // "partial": some of its workloads are at 0 and others still run (e.g. Langfuse's web + worker stopped, ClickHouse
  // not) — so it offers both: Start brings every workload up, Stop finishes stopping the rest.
  const canStop = control && ["running", "starting", "partial"].includes(control.state);
  const canStart = control && ["stopped", "stopping", "partial"].includes(control.state);
  // What a Start may add (its workloads' memory limits) against what the host has free: a Start that cannot fit
  // pushes the machine into swap or gets a pod OOM-killed, so say it before the click, not after.
  const needs = canStart ? (control.memory_limit_bytes ?? null) : null;
  const tight = needs !== null && hostFree !== null && needs > hostFree;
  return (
    <>
      <div className="platform-card-actions">
        {advanced && component.status !== "not_deployed" && component.status !== "stopped" && (
          <button className="btn-secondary" onClick={doPing} disabled={busy !== null} title="Probe it 3 times in a row, now">
            {busy === "ping" ? "Pinging…" : "Ping"}
          </button>
        )}
        {canStart && (
          <button
            className="btn-secondary platform-start"
            onClick={() => doSetRunning(true)}
            disabled={busy !== null || control.state === "stopping"}
            title={needs ? `Its memory limits add up to ${formatBytes(needs)}` : undefined}
          >
            {busy === "start" ? "Starting…" : "Start"}
          </button>
        )}
        {canStop && (
          <button className="btn-secondary platform-stop" onClick={() => doSetRunning(false)} disabled={busy !== null}>
            {busy === "stop" ? "Stopping…" : "Stop"}
          </button>
        )}
        {control && TRANSITIONAL.has(control.state) && <span className="settings-badge settings-badge--partial">{control.state}</span>}
        {control?.state === "partial" && (
          <span className="settings-badge settings-badge--partial" title="Some of its workloads are scaled to 0 and others still run">
            partly stopped
          </span>
        )}
      </div>
      {needs !== null && needs > 0 && (
        <p className={`settings-card-model platform-start-need ${tight ? "platform-start-need--tight" : ""}`}>
          Start adds up to {formatBytes(needs)}
          {hostFree !== null && ` · ${formatBytes(hostFree)} free`}
          {tight && " — may not fit, its limits are a worst case"}
        </p>
      )}
      {control?.state === "not_deployed" && (
        <p className="settings-card-model">
          Optional — deploy with <code>{control.deploy_hint}</code>
        </p>
      )}
      {ping && <p className={`settings-card-model platform-ping ${ping.ok ? "" : "platform-ping--fail"}`}>{ping.text}</p>}
      {notice && <p className="settings-card-model">{notice}</p>}
    </>
  );
}

function ComponentCard(props: CardProps) {
  const { component, advanced, usage } = props;
  const { pod } = component;
  return (
    <div className={`panel-card settings-card platform-card platform-card--${component.status}`}>
      <div className="settings-card-header">
        <h3>{component.name}</h3>
        <StatusBadge status={component.status}>{badgeLabel(component.status)}</StatusBadge>
      </div>
      <p className="settings-card-model">{component.description}</p>
      {usage && (
        <div className="platform-card-usage" title="What its workloads use right now">
          <strong>{formatBytes(usage.memory)}</strong> memory · {formatCpu(usage.cpu)} CPU
          {usage.pods > 1 && ` · ${usage.pods} pods`}
        </div>
      )}
      {advanced && (
        <div className="platform-card-meta">
          <span title="Probe result">{component.detail}</span>
          {component.latency_ms !== null && <span title="Probe latency">{component.latency_ms} ms</span>}
          {pod && (
            <span title={`Pod phase: ${pod.phase}`}>
              {pod.ready ? "ready" : "not ready"}
              {pod.restarts > 0 && ` · ${pod.restarts} restart${pod.restarts === 1 ? "" : "s"}`}
              {pod.age_seconds !== null && ` · up ${formatAge(pod.age_seconds)}`}
            </span>
          )}
        </div>
      )}
      {advanced && component.console_url && component.status !== "stopped" && component.status !== "not_deployed" && (
        <a className="btn-secondary platform-card-link" href={component.console_url} target="_blank" rel="noreferrer">
          Open console <Icon name="external" size={12} />
        </a>
      )}
      <ComponentActions {...props} />
    </div>
  );
}

export function PlatformStatusView({
  baseUrl,
  accessToken,
  scenarios,
}: {
  baseUrl: string;
  accessToken: string | null;
  scenarios: ScenarioSummary[];
}) {
  const [tab, setTab] = useState<PlatformTab>("health");

  return (
    <div className="settings-page platform-page">
      <h2>
        <Icon name="pulse" size={20} /> Platform
      </h2>
      <div className="workspace-tabs" role="tablist">
        <button role="tab" aria-selected={tab === "health"} className={tab === "health" ? "active" : ""} onClick={() => setTab("health")}>
          <Icon name="pulse" size={14} /> Health
        </button>
        <button
          role="tab"
          aria-selected={tab === "capabilities"}
          className={tab === "capabilities" ? "active" : ""}
          onClick={() => setTab("capabilities")}
        >
          <Icon name="data" size={14} /> Capabilities
        </button>
        <button
          role="tab"
          aria-selected={tab === "governance"}
          className={tab === "governance" ? "active" : ""}
          onClick={() => setTab("governance")}
        >
          <Icon name="shield" size={14} /> Governance
        </button>
        <button
          role="tab"
          aria-selected={tab === "deep-learning"}
          className={tab === "deep-learning" ? "active" : ""}
          onClick={() => setTab("deep-learning")}
        >
          <Icon name="sparkle" size={14} /> Deep Learning
        </button>
      </div>
      {tab === "health" && <HealthTab baseUrl={baseUrl} accessToken={accessToken} />}
      {tab === "capabilities" && <PlatformCapabilitiesTab baseUrl={baseUrl} accessToken={accessToken} />}
      {tab === "governance" && <PlatformGovernanceTab accessToken={accessToken} />}
      {tab === "deep-learning" && <DeepLearningAdmin baseUrl={baseUrl} accessToken={accessToken} scenarios={scenarios} />}
    </div>
  );
}

function HealthTab({ baseUrl, accessToken }: { baseUrl: string; accessToken: string | null }) {
  const [view, setView] = useState<HealthView>(storedView);
  const advanced = view === "advanced";
  const usage = useResources(baseUrl, accessToken, USAGE_POLL_SECONDS[view]);
  const [status, setStatus] = useState<PlatformStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(() => {
    setRefreshing(true);
    getPlatformStatus(baseUrl, accessToken)
      .then((s) => {
        setStatus(s);
        setError(null);
      })
      .catch((e) => setError((e as Error).message))
      .finally(() => setRefreshing(false));
  }, [baseUrl, accessToken]);

  // A steady poll while the page is open (same inline-setInterval shape as LivePlantView's
  // tick) — cleared on unmount so nothing keeps probing — faster while a Start/Stop settles.
  const transitioning = status?.components.some((c) => c.control && TRANSITIONAL.has(c.control.state)) ?? false;
  useEffect(() => {
    load();
  }, [load]);
  useEffect(() => {
    const id = setInterval(load, (transitioning ? TRANSITION_POLL_SECONDS : POLL_SECONDS) * 1000);
    return () => clearInterval(id);
  }, [load, transitioning]);

  const totals = status ? summarize(status.components) : null;
  // No button for a tool that is stopped or not deployed (e.g. Grafana without the observability bundle) —
  // the same rule as each card's own "Open console" link.
  const consoles = status?.components.filter((c) => c.console_url && c.status !== "not_deployed" && c.status !== "stopped") ?? [];
  const report = usage.report;
  const byName = report?.available ? new Map(report.workloads.map((w) => [w.name, w])) : null;
  const hostFree = report?.host?.available_bytes ?? null;
  const chooseView = (next: HealthView) => {
    setView(next);
    try {
      localStorage.setItem(VIEW_KEY, next);
    } catch {
      // private mode: the choice just doesn't outlive the page
    }
  };

  return (
    <>
      <div className="settings-card-header">
        <p className="panel-hint">
          What the machine has left, then every microservice, store and monitor with what it uses — re-checked every{" "}
          {POLL_SECONDS}s
          {status?.in_cluster
            ? ". Optional ones can be stopped to free memory and started again (their data is kept); Host memory is the real headroom."
            : "."}
          {status && ` Last check: ${new Date(status.checked_at).toLocaleTimeString()}.`}
        </p>
        <div className="platform-health-controls">
          <div className="platform-view-switch" role="radiogroup" aria-label="Detail">
            {HEALTH_VIEWS.map((v) => (
              <button
                key={v.id}
                role="radio"
                aria-checked={view === v.id}
                className={view === v.id ? "active" : ""}
                title={v.hint}
                onClick={() => chooseView(v.id)}
              >
                {v.label}
              </button>
            ))}
          </div>
          <button className="btn-secondary" onClick={load} disabled={refreshing}>
            {refreshing ? "Checking…" : "↻ Refresh"}
          </button>
        </div>
      </div>

      {status?.in_cluster !== false && <UsageTiles usage={usage} advanced={advanced} />}

      {error && <p className="error">{error}</p>}
      {!status && !error && <div className="app-loading">Checking the platform…</div>}

      {status && totals && (
        <>
          <div className="platform-summary">
            <StatusBadge status="up">{totals.up} up</StatusBadge>
            {totals.degraded > 0 && <StatusBadge status="degraded">{totals.degraded} degraded</StatusBadge>}
            {totals.down > 0 && <StatusBadge status="down">{totals.down} down</StatusBadge>}
            {totals.stopped > 0 && <StatusBadge status="stopped">{totals.stopped} stopped</StatusBadge>}
            <span className="settings-card-model">
              {totals.total} components deployed
              {status.components.length > totals.total && ` (${status.components.length - totals.total} optional, off)`}
            </span>
          </div>

          {consoles.length > 0 && (
            <div className="platform-consoles">
              {consoles.map((c) => (
                <a
                  key={c.name}
                  className="btn-secondary"
                  href={c.console_url ?? undefined}
                  target="_blank"
                  rel="noreferrer"
                  title={c.description}
                >
                  {c.name === "langfuse" && "GenAI monitor · "}
                  {c.name === "mlflow" && "MLOps monitor · "}
                  {c.name === "grafana" && "Dashboards · "}
                  {c.name} <Icon name="external" size={12} />
                </a>
              ))}
            </div>
          )}

          {GROUP_ORDER.map((group) => {
            const items = status.components.filter((c) => c.group === group);
            if (items.length === 0) return null;
            return (
              <section key={group} className="platform-group">
                <h3>{GROUP_LABELS[group].title}</h3>
                <p className="panel-hint">{GROUP_LABELS[group].hint}</p>
                {STATUS_BUCKETS.map((bucket) => {
                  const cards = items.filter((c) => c.status === bucket.status);
                  if (cards.length === 0) return null;
                  return (
                    <div key={bucket.status} className={`platform-bucket platform-bucket--${bucket.status}`}>
                      <h4>
                        <span className="platform-dot" aria-hidden="true" />
                        {bucket.label} · {cards.length}
                        {bucket.hint && <span className="platform-bucket-hint">{bucket.hint}</span>}
                      </h4>
                      <div className="settings-grid">
                        {cards.map((c) => (
                          <ComponentCard
                            key={c.name}
                            component={c}
                            baseUrl={baseUrl}
                            accessToken={accessToken}
                            onChanged={load}
                            advanced={advanced}
                            usage={usageOf(c, byName)}
                            hostFree={hostFree}
                          />
                        ))}
                      </div>
                    </div>
                  );
                })}
              </section>
            );
          })}

          {report && <WorkloadTable report={report} />}
        </>
      )}
    </>
  );
}
