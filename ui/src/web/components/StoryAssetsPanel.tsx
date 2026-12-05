import { Badge } from "@astryxdesign/core/Badge";
import { Button } from "@astryxdesign/core/Button";
import { Card } from "@astryxdesign/core/Card";
import { HStack } from "@astryxdesign/core/HStack";
import { Text } from "@astryxdesign/core/Text";
import { VStack } from "@astryxdesign/core/VStack";
import { useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, ChevronDown, ChevronUp, Plus, RefreshCw, Sparkles } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { DraftScript } from "../../shared/schema";
import { type ScriptAssetAnalysis, type ScriptAssetCastItem, api } from "../api";
import { toast } from "../toast";
import { ModelLogsButton } from "./ModelTaskLogsModal";

export function StoryAssetsPanel({
  script,
  featuring,
  onAutoFeature,
  onApplyEnrichedSticks,
}: {
  script: DraftScript;
  featuring: string[];
  onAutoFeature: (ids: string[]) => void;
  onApplyEnrichedSticks?: (sticks: Record<string, unknown>[]) => void;
}) {
  const queryClient = useQueryClient();
  const [analysis, setAnalysis] = useState<ScriptAssetAnalysis | null>(null);
  const [showSpecs, setShowSpecs] = useState(false);
  const [creatingModel, setCreatingModel] = useState<string | null>(null);
  const [generatingProps, setGeneratingProps] = useState(false);
  const [generatingBgs, setGeneratingBgs] = useState(false);
  const [reassessing, setReassessing] = useState(false);
  const appliedEnrichRef = useRef<string>("");

  const scriptSig = JSON.stringify({
    cast: script.cast,
    scenes: script.scenes.map((sc) => ({
      speaker: sc.speaker,
      text: sc.text,
      visual_prompt: sc.visual_prompt,
      stick: sc.stick,
    })),
  });

  const hasNewEnrichedFields = (current: Record<string, unknown>[], next: Record<string, unknown>[]) =>
    next.some((ns, i) => {
      const cs = current[i] ?? {};
      const nextBg = String(ns.background ?? "");
      const curBg = String(cs.background ?? "");
      if (nextBg && nextBg !== "none" && (!curBg || curBg === "none")) return true;
      const nextActors = Array.isArray(ns.actors) ? ns.actors.length : 0;
      const curActors = Array.isArray(cs.actors) ? cs.actors.length : 0;
      if (nextActors > curActors) return true;
      const nextObjs = Array.isArray(ns.objects) ? ns.objects.length : 0;
      const curObjs = Array.isArray(cs.objects) ? cs.objects.length : 0;
      if (nextObjs > curObjs) return true;
      return false;
    });

  const refresh = async (explicit = false) => {
    if (explicit) setReassessing(true);
    try {
      const res = await api.analyzeScriptAssets(script);
      setAnalysis(res);
      if (res.autoFeaturing.length > 0) {
        const merged = Array.from(new Set([...featuring, ...res.autoFeaturing]));
        if (merged.length !== featuring.length) {
          onAutoFeature(merged);
        }
      }
      if (onApplyEnrichedSticks && Array.isArray(res.enrichedSticks) && res.enrichedSticks.length === script.scenes.length) {
        const currentSticks = script.scenes.map((sc) => (sc.stick ?? {}) as Record<string, unknown>);
        const enrichKey = JSON.stringify(res.enrichedSticks);
        if (enrichKey !== appliedEnrichRef.current && (explicit || hasNewEnrichedFields(currentSticks, res.enrichedSticks))) {
          appliedEnrichRef.current = enrichKey;
          onApplyEnrichedSticks(res.enrichedSticks);
        }
      }
      if (explicit) {
        void queryClient.invalidateQueries({ queryKey: ["models"] });
        void queryClient.invalidateQueries({ queryKey: ["options"] });
        const miss = res.missingModels.length + res.missingProps.length + (res.missingBackgrounds?.length ?? 0);
        toast.ok(
          miss === 0
            ? `Reassessed & synced scenes: ${res.cast.length} character${res.cast.length === 1 ? "" : "s"}, ${res.props.length} prop${res.props.length === 1 ? "" : "s"} — all ready`
            : `Reassessed & synced scenes: ${miss} missing asset${miss === 1 ? "" : "s"} found`,
        );
      }
    } catch (e) {
      if (explicit) {
        toast.bad(e instanceof Error ? e.message : "Could not reassess story assets");
      }
    } finally {
      if (explicit) setReassessing(false);
    }
  };

  useEffect(() => {
    void refresh();
  }, [scriptSig]);

  if (!analysis || (analysis.cast.length === 0 && analysis.props.length === 0)) {
    return null;
  }

  const backgrounds = analysis.backgrounds ?? [];
  const missingBackgrounds = analysis.missingBackgrounds ?? [];
  const missingCount = analysis.missingModels.length + analysis.missingProps.length + missingBackgrounds.length;

  const handleCreateCustomStickman = async (item: ScriptAssetCastItem) => {
    if (!item.suggestedJson) return;
    setCreatingModel(item.name);
    try {
      const ans = await api.generateCustomStickmanCharacter({
        name: item.suggestedJson.name,
        kind: item.suggestedJson.kind,
        description: item.suggestedPrompt || item.suggestedJson.description,
        personality: item.suggestedJson.personality,
        accessories: item.accessories,
      });
      queryClient.setQueryData(["models"], ans);
      toast.ok(`Generated custom Stickman archetype & model "${item.name}" via agy`);
      await refresh();
    } catch (e) {
      toast.bad(e instanceof Error ? e.message : `Could not generate custom stickman for ${item.name}`);
    } finally {
      setCreatingModel(null);
    }
  };

  const handleGenerateMissingBackgrounds = async () => {
    if (!missingBackgrounds.length) return;
    setGeneratingBgs(true);
    try {
      const res = await api.generateSvgBackgrounds(missingBackgrounds);
      const count = Object.keys(res.saved).length;
      toast.ok(count > 0 ? `Generated ${count} reusable SVG background${count === 1 ? "" : "s"} via agy` : "Backgrounds already ready");
      await refresh();
    } catch (e) {
      toast.bad(e instanceof Error ? e.message : "Could not generate missing background scenes");
    } finally {
      setGeneratingBgs(false);
    }
  };

  const handleCreateStickmanModel = async (item: ScriptAssetCastItem) => {
    if (!item.suggestedJson) return;
    setCreatingModel(item.name);
    try {
      const ans = await api.addStickmanModel(item.suggestedJson);
      queryClient.setQueryData(["models"], ans);
      toast.ok(`Created unified Stickman model "${item.name}"`);
      await refresh();
    } catch (e) {
      toast.bad(e instanceof Error ? e.message : `Could not create ${item.name}`);
    } finally {
      setCreatingModel(null);
    }
  };

  const handleCreateAiModel = async (item: ScriptAssetCastItem) => {
    if (!item.suggestedJson) return;
    setCreatingModel(item.name);
    try {
      const ans = await api.generateModel({
        name: item.suggestedJson.name,
        kind: item.suggestedJson.kind,
        description: item.suggestedPrompt || item.suggestedJson.description,
        style: "",
        personality: item.suggestedJson.personality,
        defaultVoice: "",
      });
      queryClient.setQueryData(["models"], ans);
      toast.ok(`Created AI model "${item.name}" via agy`);
      await refresh();
    } catch (e) {
      toast.bad(e instanceof Error ? e.message : `Could not generate ${item.name}`);
    } finally {
      setCreatingModel(null);
    }
  };

  const handleGenerateMissingProps = async () => {
    if (!analysis.missingProps.length) return;
    setGeneratingProps(true);
    try {
      const res = await api.generateSvgProps(analysis.missingProps);
      const count = Object.keys(res.saved).length;
      toast.ok(count > 0 ? `Generated ${count} reusable SVG prop${count === 1 ? "" : "s"} via agy` : "SVG props already ready");
      await refresh();
    } catch (e) {
      toast.bad(e instanceof Error ? e.message : "Could not generate missing SVG props");
    } finally {
      setGeneratingProps(false);
    }
  };

  return (
    <Card padding={3}>
      <VStack gap={3}>
        <HStack justify="between" align="center" wrap="wrap" gap={2}>
          <HStack gap={2} align="center">
            {missingCount === 0 ? (
              <CheckCircle2 size={15} style={{ color: "var(--color-text-success, #22c55e)" }} />
            ) : (
              <AlertTriangle size={15} style={{ color: "var(--studio-accent)" }} />
            )}
            <Text size="sm" weight="medium">
              Auto-Detected Cast, Props &amp; Accessories (Verify)
            </Text>
          </HStack>
          <HStack gap={2} align="center" wrap="wrap">
            {missingCount === 0 ? (
              <Badge label="All Story Assets Ready" variant="success" />
            ) : (
              <Badge label={`${missingCount} New Asset${missingCount === 1 ? "" : "s"} Needed`} variant="warning" />
            )}
            <Button
              label="Reassess"
              size="sm"
              variant="secondary"
              icon={<RefreshCw size={13} />}
              isLoading={reassessing}
              onClick={() => void refresh(true)}
            />
            {missingCount > 0 && (
              <Button
                label={showSpecs ? "Hide JSON & Prompts" : "View JSON & Prompts"}
                size="sm"
                variant="ghost"
                icon={showSpecs ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
                onClick={() => setShowSpecs((v) => !v)}
              />
            )}
          </HStack>
        </HStack>

        <HStack gap={2} wrap="wrap" align="center">
          {analysis.cast.map((c) => (
            <Badge
              key={`cast-${c.name}`}
              label={
                c.exists
                  ? `✓ ${c.name}${c.accessories.length ? ` (${c.accessories.join(", ")})` : ""}`
                  : `+ New Model: ${c.name}`
              }
              variant={c.exists ? "success" : "warning"}
            />
          ))}
          {analysis.props.map((p) => (
            <Badge
              key={`prop-${p.slug}`}
              label={p.exists ? `✓ ${p.slug}` : `+ New ${p.slot}: ${p.slug}`}
              variant={p.exists ? "info" : "warning"}
            />
          ))}
          {backgrounds.map((b) => (
            <Badge
              key={`bg-${b.slug}`}
              label={b.exists ? `✓ Scene: ${b.slug}` : `+ New Scene: ${b.slug}`}
              variant={b.exists ? "neutral" : "warning"}
            />
          ))}
        </HStack>

        {missingCount > 0 && (
          <VStack gap={2}>
            <HStack gap={2} wrap="wrap" align="center">
              {analysis.missingModels.map((m) => (
                <HStack key={`act-${m.name}`} gap={1} align="center">
                  <Button
                    label={`Custom Stickman "${m.name}" (agy)`}
                    size="sm"
                    variant="primary"
                    icon={<Sparkles size={13} />}
                    isLoading={creatingModel === m.name}
                    onClick={() => handleCreateCustomStickman(m)}
                  />
                  <Button
                    label={`Quick ($0)`}
                    size="sm"
                    variant="secondary"
                    icon={<Plus size={13} />}
                    isLoading={creatingModel === m.name}
                    onClick={() => handleCreateStickmanModel(m)}
                  />
                  <Button
                    label={`AI Portrait`}
                    size="sm"
                    variant="ghost"
                    isLoading={creatingModel === m.name}
                    onClick={() => handleCreateAiModel(m)}
                  />
                </HStack>
              ))}
              {analysis.missingProps.length > 0 && (
                <Button
                  label={`Generate ${analysis.missingProps.length} Missing SVG Prop${analysis.missingProps.length === 1 ? "" : "s"} (1 agy call)`}
                  size="sm"
                  variant="primary"
                  icon={<Sparkles size={13} />}
                  isLoading={generatingProps}
                  onClick={handleGenerateMissingProps}
                />
              )}
              {missingBackgrounds.length > 0 && (
                <Button
                  label={`Generate ${missingBackgrounds.length} Missing Scene${missingBackgrounds.length === 1 ? "" : "s"} (1 agy call)`}
                  size="sm"
                  variant="primary"
                  icon={<Sparkles size={13} />}
                  isLoading={generatingBgs}
                  onClick={handleGenerateMissingBackgrounds}
                />
              )}
              <ModelLogsButton label="View agy Logs" />
            </HStack>

            {showSpecs && (
              <VStack gap={2}>
                {analysis.missingModels.map((m) => (
                  <Card key={`spec-${m.name}`} padding={2}>
                    <VStack gap={1}>
                      <Text size="sm" weight="medium">New Model: {m.name}</Text>
                      <Text size="sm" color="secondary">Prompt: {m.suggestedPrompt}</Text>
                      <pre style={{ margin: 0, fontSize: 11, overflowX: "auto", opacity: 0.85 }}>
                        {JSON.stringify(m.suggestedJson, null, 2)}
                      </pre>
                    </VStack>
                  </Card>
                ))}
                {analysis.missingProps.length > 0 && (
                  <Card padding={2}>
                    <VStack gap={1}>
                      <Text size="sm" weight="medium">
                        New SVG Props / Accessories ({analysis.missingProps.join(", ")})
                      </Text>
                      <Text size="sm" color="secondary">agy Prompt:</Text>
                      <pre style={{ margin: 0, fontSize: 11, whiteSpace: "pre-wrap", opacity: 0.85 }}>
                        {analysis.missingPropsPrompt}
                      </pre>
                      <pre style={{ margin: 0, fontSize: 11, overflowX: "auto", opacity: 0.85 }}>
                        {JSON.stringify(analysis.missingPropsJson, null, 2)}
                      </pre>
                    </VStack>
                  </Card>
                )}
                {missingBackgrounds.length > 0 && (
                  <Card padding={2}>
                    <VStack gap={1}>
                      <Text size="sm" weight="medium">
                        New Background Scenes ({missingBackgrounds.join(", ")})
                      </Text>
                      <Text size="sm" color="secondary">agy Prompt:</Text>
                      <pre style={{ margin: 0, fontSize: 11, whiteSpace: "pre-wrap", opacity: 0.85 }}>
                        {analysis.missingBackgroundsPrompt}
                      </pre>
                      <pre style={{ margin: 0, fontSize: 11, overflowX: "auto", opacity: 0.85 }}>
                        {JSON.stringify(analysis.missingBackgroundsJson, null, 2)}
                      </pre>
                    </VStack>
                  </Card>
                )}
              </VStack>
            )}
          </VStack>
        )}
      </VStack>
    </Card>
  );
}
