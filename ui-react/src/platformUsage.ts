import { useCallback, useEffect, useState } from "react";
import { getPlatformResources, type ResourceReport } from "./apiClient";

/**
 * The Health tab's usage feed (GET /platform/resources): the poll, the few minutes of samples behind the tiles'
 * trends, and the number formats its tiles and cards share. Kept apart from PlatformMonitor.tsx so that file
 * exports components only.
 */

/** Basic view: the tiles' numbers only, refreshed with the cards; Advanced: the trend needs a denser series. */
export const USAGE_POLL_SECONDS = { basic: 15, advanced: 5 } as const;
export const HISTORY_POINTS = 72; // 6 minutes at 5 s
const GIB = 1024 ** 3;
const MIB = 1024 ** 2;

export type Sample = {
  t: number;
  cpu: number | null;
  memory: number | null;
  hostMemory: number | null;
  gpu: number | null;
  gpuMemory: number | null;
};

export function formatBytes(bytes: number): string {
  if (bytes >= GIB) return `${(bytes / GIB).toFixed(1)} GiB`;
  return `${Math.round(bytes / MIB)} MiB`;
}

export function formatCpu(cores: number): string {
  if (cores >= 1) return `${cores.toFixed(2)} cores`;
  return `${Math.round(cores * 1000)}m`;
}

export function pct(used: number | null, total: number | null): number | null {
  if (used === null || total === null || total <= 0) return null;
  return Math.min(100, (used / total) * 100);
}

export function sampleOf(report: ResourceReport): Sample {
  const cpuUsed = report.nodes.reduce((s, n) => s + n.cpu_cores, 0);
  const cpuTotal = report.nodes.reduce((s, n) => s + n.cpu_allocatable_cores, 0);
  const memUsed = report.nodes.reduce((s, n) => s + n.memory_bytes, 0);
  const memTotal = report.nodes.reduce((s, n) => s + n.memory_allocatable_bytes, 0);
  const gpu = report.gpu.devices[0];
  return {
    t: Date.parse(report.checked_at),
    cpu: report.available ? pct(cpuUsed, cpuTotal) : null,
    memory: report.available ? pct(memUsed, memTotal) : null,
    hostMemory: report.host ? pct(report.host.total_bytes - report.host.available_bytes, report.host.total_bytes) : null,
    gpu: gpu?.utilization_pct ?? null,
    gpuMemory: gpu ? pct(gpu.memory_used_bytes, gpu.memory_total_bytes) : null,
  };
}

export type Usage = { report: ResourceReport | null; samples: Sample[]; error: string | null };

/** GET /platform/resources on a steady poll while mounted, keeping the last few minutes as the tiles' trend. */
export function useResources(baseUrl: string, accessToken: string | null, pollSeconds: number): Usage {
  const [report, setReport] = useState<ResourceReport | null>(null);
  const [samples, setSamples] = useState<Sample[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    getPlatformResources(baseUrl, accessToken)
      .then((r) => {
        setReport(r);
        setError(null);
        setSamples((prev) => [...prev, sampleOf(r)].slice(-HISTORY_POINTS));
      })
      .catch((e) => setError((e as Error).message));
  }, [baseUrl, accessToken]);

  useEffect(() => {
    load();
    const id = setInterval(load, pollSeconds * 1000);
    return () => clearInterval(id);
  }, [load, pollSeconds]);

  return { report, samples, error };
}
