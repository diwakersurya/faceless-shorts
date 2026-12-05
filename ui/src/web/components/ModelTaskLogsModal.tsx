import { Badge } from "@astryxdesign/core/Badge";
import { Button } from "@astryxdesign/core/Button";
import { Dialog } from "@astryxdesign/core/Dialog";
import { HStack } from "@astryxdesign/core/HStack";
import { Heading } from "@astryxdesign/core/Heading";
import { Text } from "@astryxdesign/core/Text";
import { VStack } from "@astryxdesign/core/VStack";
import { Terminal, Trash2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useClearModelTask, useModelTask } from "../queries";

/**
 * Reusable "View Logs" button placed beside every agy CLI / 3D / Pose action.
 * Opens a dismissible 960px Dialog streaming live WebSocket terminal output.
 */
export function ModelLogsButton({ label = "Logs" }: { label?: string }) {
  const { data: task } = useModelTask();
  const clearTask = useClearModelTask();
  const [open, setOpen] = useState(false);
  const [now, setNow] = useState(() => Date.now());
  const logRef = useRef<HTMLPreElement | null>(null);

  useEffect(() => {
    if (!open || !task || task.state !== "running") return;
    const t = setInterval(() => setNow(Date.now()), 500);
    return () => clearInterval(t);
  }, [open, task?.id, task?.state]);

  const logLen = task?.log?.length ?? 0;
  useEffect(() => {
    if (open && logRef.current) {
      logRef.current.scrollTop = logRef.current.scrollHeight;
    }
  }, [open, logLen]);

  const isRunning = task?.state === "running";
  const endMs = task?.finishedAt ?? now;
  const elapsedSec = task ? Math.max(0, Math.round((endMs - task.startedAt) / 1000)) : 0;
  const badgeVariant = task?.state === "running" ? "info" : task?.state === "done" ? "success" : "error";
  const badgeLabel = !task
    ? "Idle"
    : task.state === "running"
      ? `Running (live WS) • ${elapsedSec}s`
      : task.state === "done"
        ? `Done • ${elapsedSec}s`
        : `Failed • ${elapsedSec}s`;

  return (
    <>
      <Button
        label={isRunning ? `Live Logs (${task.log.length})` : label}
        size="sm"
        variant={isRunning ? "secondary" : "ghost"}
        icon={<Terminal size={13} />}
        onClick={() => setOpen(true)}
      />

      <Dialog isOpen={open} onOpenChange={setOpen} width={960}>
        <VStack gap={3} style={{ padding: "var(--spacing-4)" }}>
          <HStack justify="between" align="center" wrap="wrap" gap={2}>
            <HStack gap={2} align="center" wrap="wrap">
              <Terminal size={16} />
              <Heading level={3}>{task ? task.label : "agy CLI & Model Logs"}</Heading>
              <Badge label={badgeLabel} variant={task ? badgeVariant : "neutral"} />
              {task && <Badge label={`${task.log.length} lines`} variant="neutral" />}
            </HStack>
            <HStack gap={2}>
              {task && task.state !== "running" && (
                <Button
                  label="Clear"
                  size="sm"
                  variant="ghost"
                  icon={<Trash2 size={13} />}
                  onClick={() => clearTask.mutate()}
                />
              )}
              <Button label="Close" size="sm" variant="secondary" onClick={() => setOpen(false)} />
            </HStack>
          </HStack>

          {task?.error && (
            <Text size="sm" style={{ color: "#f85149" }}>
              {task.error}
            </Text>
          )}

          <pre
            ref={logRef}
            style={{
              margin: 0,
              padding: "12px 14px",
              borderRadius: 8,
              backgroundColor: "#0d1117",
              color: "#e6edf3",
              border: "1px solid var(--color-border)",
              fontFamily: "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace",
              fontSize: 12.5,
              lineHeight: 1.55,
              minHeight: 220,
              maxHeight: "65vh",
              overflowY: "auto",
              whiteSpace: "pre-wrap",
              wordBreak: "break-word",
            }}
          >
            {task && task.log.length > 0
              ? task.log.join("\n")
              : "No active agy CLI or 3D model task yet. Start any generation action to stream live logs here over WebSocket."}
          </pre>
        </VStack>
      </Dialog>
    </>
  );
}
