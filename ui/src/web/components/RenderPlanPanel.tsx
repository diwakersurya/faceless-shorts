import { Badge } from "@astryxdesign/core/Badge";
import { Button } from "@astryxdesign/core/Button";
import { HStack } from "@astryxdesign/core/HStack";
import { Skeleton } from "@astryxdesign/core/Skeleton";
import { Switch } from "@astryxdesign/core/Switch";
import { Text } from "@astryxdesign/core/Text";
import { VStack } from "@astryxdesign/core/VStack";
import * as stylex from "@stylexjs/stylex";
import { AlertTriangle, CheckCircle2, ChevronDown, ChevronUp, Clock, Film, Mic, RefreshCw } from "lucide-react";
import { useState } from "react";
import type { RenderPlan, RenderPlanAction } from "../api";

const s = stylex.create({
  panel: {
    borderRadius: "var(--radius-element)",
    borderWidth: 1,
    borderStyle: "solid",
    borderColor: "var(--color-border)",
    backgroundColor: "var(--color-background-surface)",
    overflow: "hidden",
  },
  panelWarn: {
    borderColor: "var(--studio-accent)",
  },
  header: {
    paddingBlock: "var(--spacing-2)",
    paddingInline: "var(--spacing-3)",
    display: "flex",
    alignItems: "center",
    justifyContent: "space-between",
    gap: "var(--spacing-2)",
    flexWrap: "wrap",
  },
  paidBanner: {
    borderTopWidth: 1,
    borderTopStyle: "solid",
    borderTopColor: "var(--color-border)",
    paddingBlock: "var(--spacing-2)",
    paddingInline: "var(--spacing-3)",
    backgroundColor: "var(--studio-accent-soft)",
    display: "flex",
    flexDirection: "column",
    gap: "var(--spacing-2)",
  },
  freeBanner: {
    borderTopWidth: 1,
    borderTopStyle: "solid",
    borderTopColor: "var(--color-border)",
    paddingBlock: "var(--spacing-2)",
    paddingInline: "var(--spacing-3)",
    backgroundColor: "var(--color-background-card)",
    display: "flex",
    flexDirection: "column",
    gap: "var(--spacing-2)",
  },
  body: {
    borderTopWidth: 1,
    borderTopStyle: "solid",
    borderTopColor: "var(--color-border)",
    paddingBlock: "var(--spacing-2)",
    paddingInline: "var(--spacing-3)",
    display: "flex",
    flexDirection: "column",
    gap: "var(--spacing-2)",
  },
  row: {
    display: "flex",
    alignItems: "flex-start",
    justifyContent: "space-between",
    gap: "var(--spacing-2)",
    paddingBlock: "var(--spacing-1)",
    paddingInline: "var(--spacing-2)",
    borderRadius: "var(--radius-element)",
    backgroundColor: "var(--color-background-card)",
    borderWidth: 1,
    borderStyle: "solid",
    borderColor: "var(--color-border)",
    textAlign: "left",
    width: "100%",
  },
  rowClickable: {
    cursor: "pointer",
  },
  rowMain: {
    display: "flex",
    alignItems: "flex-start",
    gap: "var(--spacing-2)",
    minWidth: 0,
    flex: 1,
  },
  iconWrap: {
    marginTop: 2,
    flexShrink: 0,
    color: "var(--color-text-secondary)",
  },
  iconReuse: { color: "var(--studio-emerald)" },
  iconLocal: { color: "var(--studio-sky)" },
  iconRegen: { color: "var(--studio-accent)" },
});

const ACTION_META: Record<RenderPlanAction, { label: string; variant: "success" | "info" | "warning" | "error" }> = {
  reuse: { label: "Reuse", variant: "success" },
  retime: { label: "Re-time locally ($0)", variant: "info" },
  reanimate: { label: "Re-animate ($0)", variant: "warning" },
  regenerate: { label: "Regenerate", variant: "error" },
};

/** Pre-flight panel showing exactly what will be reused vs regenerated and why before starting a render. */
export function RenderPlanPanel({
  plan,
  isPending,
  error,
  enabled,
  forceReuseVisuals,
  onToggleForceReuse,
  onSelectScene,
  onRegenerateScene,
  busy = false,
}: {
  plan: RenderPlan | null;
  isPending: boolean;
  error: Error | null;
  enabled: boolean;
  forceReuseVisuals: boolean;
  onToggleForceReuse?: (next: boolean) => void;
  onSelectScene?: (index: number) => void;
  onRegenerateScene?: (sceneNumber: number) => void;
  busy?: boolean;
}) {
  const [expanded, setExpanded] = useState(true);

  if (!enabled) return null;
  if (isPending && !plan) {
    return <Skeleton height={72} />;
  }
  if (error) {
    return (
      <div {...stylex.props(s.panel)}>
        <div {...stylex.props(s.header)}>
          <Text size="sm" color="secondary">
            Could not check reuse status: {error.message}
          </Text>
        </div>
      </div>
    );
  }
  if (!plan) return null;

  const { reuse, retime, reanimate, regenerate } = plan.summary;
  const paidRegenerate = plan.summary.paidRegenerate ?? 0;
  const existingClipsReplaced = plan.summary.existingClipsReplaced ?? 0;
  const localAdjust = retime + reanimate;
  const hasAnyExistingClip = plan.scenes.some((sc) => sc.hasExistingClip);
  const showForceToggle = Boolean(onToggleForceReuse) && (existingClipsReplaced > 0 || (forceReuseVisuals && hasAnyExistingClip));

  return (
    <div {...stylex.props(s.panel, paidRegenerate > 0 && s.panelWarn)}>
      <div {...stylex.props(s.header)}>
        <HStack gap={2} align="center" wrap="wrap">
          <Text size="sm" weight="medium">
            Pre-flight check — what will actually run
          </Text>
          {reuse > 0 && <Badge label={`${reuse} reused`} variant="success" />}
          {localAdjust > 0 && <Badge label={`${localAdjust} local ($0)`} variant="info" />}
          {regenerate > 0 && (
            <Badge
              label={paidRegenerate > 0 ? `${regenerate} regenerate (${paidRegenerate} paid AI)` : `${regenerate} will regenerate`}
              variant="error"
            />
          )}
        </HStack>
        <Button
          label={expanded ? "Hide details" : "Show details"}
          size="sm"
          variant="ghost"
          icon={expanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
          onClick={() => setExpanded((v) => !v)}
        />
      </div>

      {paidRegenerate > 0 && (
        <div {...stylex.props(s.paidBanner)}>
          <HStack gap={2} align="start">
            <span {...stylex.props(s.iconWrap, s.iconRegen)}>
              <AlertTriangle size={15} />
            </span>
            <VStack gap={0}>
              <Text size="sm" weight="medium">
                Paid AI generation: {paidRegenerate} scene{paidRegenerate === 1 ? "" : "s"} will call paid video/image AI
                {existingClipsReplaced > 0
                  ? ` and replace ${existingClipsReplaced} existing clip${existingClipsReplaced === 1 ? "" : "s"} on disk.`
                  : "."}
              </Text>
              <Text size="sm" color="secondary">
                {existingClipsReplaced > 0
                  ? "Review the reasons below, or turn on Force Reuse to keep your existing clips at $0."
                  : "No existing clips found for these scenes yet."}
              </Text>
            </VStack>
          </HStack>
          {showForceToggle && onToggleForceReuse && (
            <Switch
              label="Keep existing clips ($0, re-time locally instead of regenerating)"
              value={forceReuseVisuals}
              onChange={onToggleForceReuse}
              labelPosition="start"
              labelSpacing="spread"
              width="100%"
            />
          )}
        </div>
      )}

      {paidRegenerate === 0 && showForceToggle && onToggleForceReuse && (
        <div {...stylex.props(s.freeBanner)}>
          <Switch
            label="Keep existing clips ($0, re-time locally instead of regenerating)"
            value={forceReuseVisuals}
            onChange={onToggleForceReuse}
            labelPosition="start"
            labelSpacing="spread"
            width="100%"
          />
        </div>
      )}

      {expanded && (
        <div {...stylex.props(s.body)}>
          {/* Voiceover status */}
          <div {...stylex.props(s.row)}>
            <div {...stylex.props(s.rowMain)}>
              <span {...stylex.props(s.iconWrap, plan.voice.action === "reuse" ? s.iconReuse : s.iconRegen)}>
                <Mic size={14} />
              </span>
              <VStack gap={0}>
                <Text size="sm" weight="medium">
                  Voiceover
                </Text>
                <Text size="sm" color="secondary">
                  {plan.voice.reason}
                </Text>
              </VStack>
            </div>
            <Badge
              label={plan.voice.action === "reuse" ? "Reuse" : "Regenerate"}
              variant={plan.voice.action === "reuse" ? "success" : "warning"}
            />
          </div>

          {/* Per-scene visual status */}
          {plan.scenes.map((sc) => {
            const meta = ACTION_META[sc.action];
            const Icon = sc.action === "reuse" ? CheckCircle2 : sc.action === "regenerate" ? RefreshCw : Clock;
            const iconStyle = sc.action === "reuse" ? s.iconReuse : sc.action === "regenerate" ? s.iconRegen : s.iconLocal;
            const badgeLabel = sc.action === "regenerate" && sc.paid ? "Regenerate (Paid AI)" : meta.label;
            return (
              <div
                key={sc.index}
                {...stylex.props(s.row, onSelectScene && s.rowClickable)}
                onClick={() => onSelectScene?.(sc.index - 1)}
              >
                <div {...stylex.props(s.rowMain)}>
                  <span {...stylex.props(s.iconWrap, iconStyle)}>
                    <Icon size={14} />
                  </span>
                  <VStack gap={0}>
                    <HStack gap={2} align="center" wrap="wrap">
                      <Text size="sm" weight="medium">
                        Scene {sc.index}
                      </Text>
                      <Text size="sm" color="secondary">
                        <Film size={11} style={{ display: "inline", verticalAlign: "-1px", marginRight: 3 }} />
                        {sc.engine}
                      </Text>
                      {sc.hasExistingClip && sc.action === "regenerate" && (
                        <Text size="sm" color="secondary">
                          • replaces existing clip
                        </Text>
                      )}
                    </HStack>
                    <Text size="sm" color="secondary">
                      {sc.reason}
                    </Text>
                  </VStack>
                </div>
                <HStack gap={2} align="center">
                  <Badge label={badgeLabel} variant={meta.variant} />
                  {onRegenerateScene && sc.engine !== "manual" && (
                    <Button
                      label={sc.hasExistingClip ? "Regenerate" : "Generate"}
                      size="sm"
                      variant="secondary"
                      icon={<RefreshCw size={12} />}
                      isDisabled={busy}
                      onClick={(e) => {
                        e?.stopPropagation?.();
                        onRegenerateScene(sc.index);
                      }}
                    />
                  )}
                </HStack>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
