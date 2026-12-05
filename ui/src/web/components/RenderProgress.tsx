import { AlertDialog } from "@astryxdesign/core/AlertDialog";
import { Badge } from "@astryxdesign/core/Badge";
import { Button } from "@astryxdesign/core/Button";
import { Dialog } from "@astryxdesign/core/Dialog";
import { HStack } from "@astryxdesign/core/HStack";
import { Heading } from "@astryxdesign/core/Heading";
import { IconButton } from "@astryxdesign/core/IconButton";
import { Layout, LayoutContent, LayoutFooter } from "@astryxdesign/core/Layout";
import { Text } from "@astryxdesign/core/Text";
import { VStack } from "@astryxdesign/core/VStack";
import * as stylex from "@stylexjs/stylex";
import { Copy, Play, Square, Terminal, X } from "lucide-react";
import { useState } from "react";
import type { Job, QueuedJob } from "../api";
import { useCancelRender, useRemoveQueued } from "../queries";
import { useNavigate } from "react-router";
import { exportPath } from "../route";
import { toast } from "../toast";

const s = stylex.create({
  bar: {
    position: "sticky",
    top: 0,
    zIndex: 20,
    backgroundColor: "var(--color-background-card, #ffffff)",
    borderWidth: 1,
    borderStyle: "solid",
    borderColor: "var(--color-border)",
    borderRadius: "var(--radius-container)",
    boxShadow: "0 4px 16px rgba(0, 0, 0, 0.08)",
    overflow: "hidden",
  },
  row: {
    paddingBlock: "var(--spacing-2)",
    paddingInline: "var(--spacing-3)",
  },
  track: {
    width: "100%",
    height: 4,
    backgroundColor: "var(--color-background-muted, #e5e7eb)",
    overflow: "hidden",
  },
  fill: {
    height: "100%",
    backgroundImage: "var(--studio-progress-grad)",
    transition: "width 240ms ease-out",
  },
  fillDone: {
    backgroundImage: "none",
    backgroundColor: "var(--studio-emerald, #10b981)",
  },
  fillFailed: {
    backgroundImage: "none",
    backgroundColor: "var(--studio-crimson, #e11d48)",
  },
  queueRow: {
    paddingBlock: "var(--spacing-1)",
    paddingInline: "var(--spacing-3)",
    borderTopWidth: 1,
    borderTopStyle: "solid",
    borderTopColor: "var(--color-border)",
    backgroundColor: "var(--color-background-surface, #f8fafc)",
  },
  logBox: {
    display: "flex",
    flexDirection: "column-reverse",
    maxHeight: "55vh",
    overflowY: "auto",
    padding: "var(--spacing-3)",
    borderRadius: "var(--radius-element)",
    backgroundColor: "var(--color-background-surface, #f8fafc)",
  },
  lines: {
    margin: 0,
    fontFamily: "var(--font-family-code)",
    fontSize: "var(--font-size-xs)",
    lineHeight: 1.5,
    whiteSpace: "pre-wrap",
    wordBreak: "break-word",
  },
  truncate: {
    minWidth: 0,
    overflow: "hidden",
    textOverflow: "ellipsis",
    whiteSpace: "nowrap",
  },
});

const STATE = {
  running: { label: "Running", variant: "info" },
  done: { label: "Ready", variant: "success" },
  failed: { label: "Failed", variant: "error" },
  cancelled: { label: "Stopped", variant: "neutral" },
} as const;

const clock = (seconds: number) => `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, "0")}`;

/** Slim top progress bar with granular status and an on-demand modal for full logs. */
export function RenderProgress({ job, queue = [] }: { job: Job; queue?: QueuedJob[] }) {
  const navigate = useNavigate();
  const cancel = useCancelRender();
  const removeQueued = useRemoveQueued();
  const [confirming, setConfirming] = useState(false);
  const [logOpen, setLogOpen] = useState(false);

  const running = job.state === "running";
  const elapsed = Math.max(0, ((job.finishedAt ?? Date.now()) - job.startedAt) / 1000);
  const pct = job.state === "done" ? 100 : Math.max(running ? 2 : 0, Math.min(100, job.progress.percent ?? 0));
  const stagePrefix = job.progress.stage > 0 && job.request.stage !== "voice" && job.request.stage !== "visuals" ? `Step ${job.progress.stage}/5 · ` : "";
  const detailText =
    job.state === "failed"
      ? job.error || "Render failed"
      : job.state === "done"
        ? job.request.stage === "voice"
          ? "Voiceover ready"
          : job.request.stage === "visuals"
            ? "Scene visuals ready"
            : "Reel ready to watch"
        : `${stagePrefix}${job.progress.detail || "Starting…"}`;

  const canWatch = job.state === "done" && job.request.stage !== "voice" && job.request.stage !== "visuals" && Boolean(job.video);

  const copyLog = () => {
    navigator.clipboard.writeText(job.log.join("\n"));
    toast.ok("Log copied to clipboard");
  };

  return (
    <div {...stylex.props(s.bar)}>
      <div {...stylex.props(s.row)}>
        <HStack gap={3} align="center" justify="between" wrap="wrap">
          <HStack gap={2} align="center" style={{ minWidth: 0, flex: "1 1 260px" }}>
            <Badge label={STATE[job.state].label} variant={STATE[job.state].variant} />
            <Text size="sm" weight="medium" style={{ flexShrink: 0 }}>
              {job.title}
            </Text>
            <span {...stylex.props(s.truncate)}>
              <Text size="sm" type="supporting">
                · {detailText}
              </Text>
            </span>
          </HStack>

          <HStack gap={2} align="center">
            <Text size="sm" type="supporting">
              {running ? `${pct}% · ` : ""}
              {clock(elapsed)}
            </Text>
            {canWatch && <Button label="Watch" variant="primary" size="sm" icon={<Play size={13} />} onClick={() => navigate(exportPath(job.video))} />}
            <Button label="Logs" variant="ghost" size="sm" icon={<Terminal size={13} />} onClick={() => setLogOpen(true)} />
            {running && <Button label="Stop" variant="secondary" size="sm" icon={<Square size={13} />} onClick={() => setConfirming(true)} />}
          </HStack>
        </HStack>
      </div>

      <div {...stylex.props(s.track)} role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100} aria-label="Render progress">
        <div
          {...stylex.props(s.fill, job.state === "done" && s.fillDone, job.state === "failed" && s.fillFailed)}
          style={{ width: `${pct}%` }}
        />
      </div>

      {queue.length > 0 && (
        <div {...stylex.props(s.queueRow)}>
          <HStack gap={3} align="center" wrap="wrap">
            <Text size="sm" weight="medium">
              Up next ({queue.length}):
            </Text>
            {queue.map((item, idx) => (
              <HStack key={item.id} gap={1} align="center">
                <Text size="sm" type="supporting">
                  {idx + 1}. {item.title}
                </Text>
                <IconButton label="Remove from queue" icon={<X size={12} />} size="sm" variant="ghost" onClick={() => removeQueued.mutate(item.id)} />
              </HStack>
            ))}
          </HStack>
        </div>
      )}

      {logOpen && (
        <Dialog isOpen={logOpen} onOpenChange={setLogOpen} aria-label="Render logs" width={960} maxHeight="88dvh">
          <Layout
            header={
              <HStack justify="between" align="center" gap={2} style={{ padding: "var(--spacing-4)" }}>
                <VStack gap={0}>
                  <Heading level={3}>Render logs · {job.title}</Heading>
                  <Text size="sm" type="supporting">
                    {STATE[job.state].label} · {pct}% · {clock(elapsed)}
                  </Text>
                </VStack>
                <Button label="Copy" variant="secondary" size="sm" icon={<Copy size={13} />} onClick={copyLog} />
              </HStack>
            }
            content={
              <LayoutContent>
                <div {...stylex.props(s.logBox)}>
                  <pre {...stylex.props(s.lines)}>{job.log.join("\n") || "Waiting for output…"}</pre>
                </div>
              </LayoutContent>
            }
            footer={
              <LayoutFooter hasDivider>
                <HStack justify="end">
                  <Button label="Close" variant="secondary" size="sm" onClick={() => setLogOpen(false)} />
                </HStack>
              </LayoutFooter>
            }
          />
        </Dialog>
      )}

      <AlertDialog
        isOpen={confirming}
        onOpenChange={setConfirming}
        title="Stop making this short?"
        description="Clips made so far are kept and reused if you make the same short again."
        actionLabel="Stop"
        isActionLoading={cancel.isPending}
        onAction={() => cancel.mutate(undefined, { onSettled: () => setConfirming(false) })}
      />
    </div>
  );
}
